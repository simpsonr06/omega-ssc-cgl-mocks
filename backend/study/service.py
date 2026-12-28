"""Read-only bank query, verified study-package assembly, and versioned persistence."""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.core.models import AttemptResult, ExamAttempt, StudyPackage, User
from backend.core.security import log_audit
from backend.study.pdf_publisher import publish_study_package_pdf
from engine.validation.validator import validate_question


def _open_ro_db(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def fetch_verified_explained_questions(
    topic: str,
    section_id: str | None = None,
    subtopic: str | None = None,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """Query Tier-I & Tier-II read-only banks; strictly reject missing/short/unverified explanations."""
    t1_path = settings.engine_root / "data" / "question_bank.db"
    conn = _open_ro_db(t1_path)
    try:
        sql = """
            SELECT q.*, s.reliability_level, s.examination_year
            FROM questions q
            JOIN sources s ON q.source_id = s.source_id
            WHERE q.verification_status = 'verified'
              AND q.detailed_explanation IS NOT NULL
              AND length(trim(q.detailed_explanation)) >= 30
              AND COALESCE(q.source_type, '') != 'reference_mock'
              AND q.passage_group_id IS NULL
              AND q.group_id IS NULL
              AND lower(q.topic) = lower(?)
        """
        params: list[Any] = [topic]
        if section_id:
            sql += " AND lower(q.section) = lower(?)"
            params.append(section_id)
        if subtopic:
            sql += " AND lower(COALESCE(q.subtopic, '')) = lower(?)"
            params.append(subtopic)
        sql += """
            ORDER BY CASE
                WHEN q.source_type = 'official_pyq' THEN 0
                WHEN q.source_type = 'reference_pyq' THEN 1
                WHEN q.source_type = 'authored' THEN 2
                ELSE 3
            END, s.examination_year DESC
            LIMIT ?
        """
        params.append(limit * 3)
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()

    verified: list[dict[str, Any]] = []
    for r in rows:
        for col in ("table_json", "diagram_spec", "metadata_json"):
            if r.get(col) and isinstance(r[col], str):
                try:
                    r[col] = json.loads(r[col])
                except Exception:
                    r[col] = None
        ok, _ = validate_question(r)
        if not ok:
            continue
        verified.append(r)
        if len(verified) >= limit:
            break
    return verified


def _provenance_label(q: dict[str, Any]) -> str:
    st = (q.get("source_type") or "").lower()
    yr = q.get("source_year") or q.get("examination_year") or ""
    sname = q.get("source_name") or q.get("source_id") or "Verified Bank"
    if st in ("official_pyq", "reference_pyq", "official_mains_pyq"):
        return f"Verified PYQ ({sname} {yr})".strip()
    return f"Verified Practice Material ({sname})"


def generate_study_package_for_topic(
    db: Session,
    user: User,
    topic: str,
    section_id: str,
    subtopic: str | None = None,
    source_attempt_id: str | None = None,
    diagnosis_label: str = "Targeted Revision",
    diagnosis_confidence: str = "medium",
    diagnosis_evidence: str = "",
) -> StudyPackage:
    pool = fetch_verified_explained_questions(topic=topic, section_id=section_id, subtopic=subtopic, limit=24)
    if not pool and subtopic:
        pool = fetch_verified_explained_questions(topic=topic, section_id=section_id, subtopic=None, limit=24)
    if not pool:
        pool = fetch_verified_explained_questions(topic=topic, section_id=None, subtopic=None, limit=24)
    if len(pool) < 3:
        raise HTTPException(
            status_code=422,
            detail=f"Insufficient verified explained questions in bank for topic '{topic}' (found {len(pool)}).",
        )

    # Partition verified items into solved examples + Easy/Moderate/Difficult practice
    solved_examples = []
    easy_qs, mod_qs, hard_qs = [], [], []
    shortcuts: list[str] = []
    mistakes: list[str] = []
    subtopics_seen: list[str] = []

    for q in pool:
        st_name = q.get("subtopic") or "General"
        if st_name not in subtopics_seen:
            subtopics_seen.append(st_name)
        if q.get("shortcut_method") and len(q["shortcut_method"].strip()) >= 8:
            sc = q["shortcut_method"].strip()
            if sc not in shortcuts:
                shortcuts.append(sc)
        if q.get("common_mistake") and len(q["common_mistake"].strip()) >= 8:
            cm = q["common_mistake"].strip()
            if cm not in mistakes:
                mistakes.append(cm)

        item = {
            "question_id": q["question_id"],
            "provenance": _provenance_label(q),
            "difficulty": q.get("difficulty") or "moderate",
            "subtopic": st_name,
            "question_text": q["question_text"],
            "options": {"A": q["option_a"], "B": q["option_b"], "C": q["option_c"], "D": q["option_d"]},
            "correct_answer": q["correct_answer"],
            "detailed_explanation": q["detailed_explanation"],
        }
        if len(solved_examples) < 3:
            solved_examples.append(item)
        else:
            d = item["difficulty"].lower()
            if d == "easy" and len(easy_qs) < 3:
                easy_qs.append(item)
            elif d in ("difficult", "hard") and len(hard_qs) < 3:
                hard_qs.append(item)
            elif len(mod_qs) < 4:
                mod_qs.append(item)
            elif len(easy_qs) < 3:
                easy_qs.append(item)

    practice_all = easy_qs + mod_qs + hard_qs
    for idx, pq in enumerate(practice_all, 1):
        pq["pno"] = idx

    prev_ver = (
        db.query(StudyPackage)
        .filter(StudyPackage.user_id == user.id, StudyPackage.tenant_id == user.tenant_id, StudyPackage.topic == topic)
        .count()
    )
    version = prev_ver + 1
    pkg_id = uuid.uuid4().hex[:16]

    pkg_data: dict[str, Any] = {
        "package_id": pkg_id,
        "version": version,
        "topic": topic,
        "subtopic": subtopic,
        "section_id": section_id,
        "diagnosis_label": diagnosis_label,
        "diagnosis_confidence": diagnosis_confidence,
        "diagnosis_evidence": diagnosis_evidence or "Selected from verified question-bank records.",
        "topic_overview": (
            f"Focused SSC CGL revision package for {topic} ({section_id}). "
            f"Covers {len(subtopics_seen)} verified subtopics: {', '.join(subtopics_seen[:5])}."
        ),
        "important_concepts": [
            f"Subtopic focus: {st} — review core definitions and standard SSC CGL framing."
            for st in subtopics_seen[:5]
        ],
        "shortcuts": shortcuts[:5] if shortcuts else ["Verify units, constraints, and option elimination before full expansion."],
        "common_mistakes": mistakes[:5] if mistakes else ["Avoid rushing sign flips, percentage base swaps, or misreading negative qualifiers."],
        "solved_examples": solved_examples,
        "practice_questions": {
            "easy": easy_qs,
            "moderate": mod_qs,
            "difficult": hard_qs,
        },
        "answer_key": [{"pno": pq["pno"], "correct_answer": pq["correct_answer"], "difficulty": pq["difficulty"]} for pq in practice_all],
        "revision_checklist": [
            f"Review all {len(solved_examples)} verified solved examples and their provenance.",
            f"Complete {len(practice_all)} tiered practice items without looking at the answer key.",
            "Re-attempt a targeted adaptive practice set to verify accuracy >= 75%.",
        ],
    }

    out_dir = settings.engine_root / "output" / "v3_study_packages" / f"tenant_{user.tenant_id}"
    pdf_path = out_dir / f"OMEGA_STUDY_{pkg_id}_v{version}.pdf"
    publish_study_package_pdf(pkg_data, pdf_path)

    rec = StudyPackage(
        id=pkg_id,
        tenant_id=user.tenant_id,
        user_id=user.id,
        source_attempt_id=source_attempt_id,
        section_id=section_id,
        topic=topic,
        subtopic=subtopic,
        version=version,
        diagnosis_label=diagnosis_label,
        diagnosis_confidence=diagnosis_confidence,
        package_json=json.dumps(pkg_data, ensure_ascii=False),
        pdf_path=str(pdf_path.relative_to(settings.engine_root)),
        is_completed=False,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    log_audit(db, user.tenant_id, user.id, "study_package_generated", "study_package", rec.id, {"topic": topic, "version": version})
    return rec


def generate_packages_from_attempt(db: Session, attempt_id: str, user: User, max_topics: int = 3) -> list[StudyPackage]:
    attempt = db.get(ExamAttempt, attempt_id)
    if not attempt or attempt.user_id != user.id or attempt.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Attempt not found")
    res = db.query(AttemptResult).filter(AttemptResult.attempt_id == attempt_id).first()
    if not res:
        raise HTTPException(status_code=400, detail="Submit the exam before generating study packages")

    diagnoses = [
        d for d in json.loads(res.weakness_diagnosis_json)
        if d.get("section_id") != "all" and d.get("confidence") in ("high", "medium", "low")
    ]
    if not diagnoses:
        # Fallback to lowest-accuracy topic with >= 2 questions from topic_breakdown
        topics = [t for t in json.loads(res.topic_breakdown_json) if t.get("total", 0) >= 2]
        topics.sort(key=lambda x: x.get("accuracy_pct", 0.0))
        diagnoses = [
            {
                "topic": t["topic"],
                "section_id": t["section_id"],
                "label": "Lowest Accuracy Topic",
                "confidence": "medium",
                "evidence": f"{t['correct']}/{t['total']} correct ({t['accuracy_pct']}%).",
            }
            for t in topics[:max_topics]
        ]

    created: list[StudyPackage] = []
    for d in diagnoses[:max_topics]:
        try:
            pkg = generate_study_package_for_topic(
                db=db,
                user=user,
                topic=d["topic"],
                section_id=d["section_id"],
                source_attempt_id=attempt_id,
                diagnosis_label=d.get("label", "Weakness Diagnosis"),
                diagnosis_confidence=d.get("confidence", "medium"),
                diagnosis_evidence=d.get("evidence", ""),
            )
            created.append(pkg)
        except HTTPException:
            continue
    if not created:
        raise HTTPException(status_code=422, detail="No diagnosed weak topics had sufficient verified explained bank items.")
    return created


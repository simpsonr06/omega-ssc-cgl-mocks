"""Intelligent Performance Engine: question-level tracking, taxonomy, mastery, and recommendations."""
from __future__ import annotations

import json
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.analytics.lessons_catalog import CURATED_LESSONS, TOPIC_ALIASES, canonical_topic
from backend.core.config import settings
from backend.core.models import (
    AttemptResponse,
    AttemptResult,
    ExamAttempt,
    ExamPaper,
    ExamPaperQuestion,
    LearningResource,
    PracticeSession,
    QuestionClassificationOverride,
    QuestionPerformanceRecord,
    ResourceTopicMapping,
    StudentTopicMastery,
    StudyPackage,
    StudyRecommendation,
    TopicTaxonomy,
    User,
    WeaknessRecord,
)

SECTION_SUBJECT_MAP: dict[str, str] = {
    "reasoning": "Reasoning",
    "reasoning_general_intelligence": "Reasoning",
    "general_awareness": "General Awareness",
    "quantitative_aptitude": "Quantitative Aptitude",
    "mathematical_abilities": "Quantitative Aptitude",
    "english": "English",
    "english_comprehension": "English",
    "computer_knowledge": "Computer Knowledge",
}

WEAK_MIN_QUESTIONS = 2
PROFICIENT_MIN_QUESTIONS = 4
PROFICIENT_MIN_ACCURACY = 70.0
MASTERED_MIN_QUESTIONS = 6
MASTERED_MIN_ATTEMPTS = 2
MASTERED_MIN_ACCURACY = 85.0


def section_to_subject(section_id: str) -> str:
    return SECTION_SUBJECT_MAP.get((section_id or "").lower(), (section_id or "General").replace("_", " ").title())


def sync_topic_taxonomy(db: Session) -> int:
    """Idempotently seed TopicTaxonomy from data/topic_taxonomy.json + Tier-II sections."""
    tax_path = settings.engine_root / "data" / "topic_taxonomy.json"
    added = 0
    if tax_path.exists():
        raw = json.loads(tax_path.read_text(encoding="utf-8"))
        for sec_id, sec_obj in raw.items():
            subj = section_to_subject(sec_id)
            for topic, subtopics in (sec_obj.get("topics") or {}).items():
                for sub in subtopics or ["General"]:
                    exists = (
                        db.query(TopicTaxonomy)
                        .filter(
                            TopicTaxonomy.section_id == sec_id,
                            TopicTaxonomy.topic == topic,
                            TopicTaxonomy.subtopic == sub,
                        )
                        .first()
                    )
                    if not exists:
                        db.add(TopicTaxonomy(subject=subj, section_id=sec_id, topic=topic, subtopic=sub))
                        added += 1

    # Ensure Tier-II Computer Knowledge taxonomy exists
    comp_topics = {
        "Computer Basics": ["CPU & Memory Hierarchy", "Input/Output Devices"],
        "Operating Systems": ["Windows Shortcuts & File System", "Process & Memory Basics"],
        "MS Office": ["MS Word Shortcuts", "MS Excel Formulas & Functions", "MS PowerPoint"],
        "Networking & Internet": ["OSI Layers & Protocols", "Email & Web Browsers"],
        "Cybersecurity": ["Malware & Threats", "Encryption & Firewalls"],
    }
    for topic, subs in comp_topics.items():
        for sub in subs:
            exists = (
                db.query(TopicTaxonomy)
                .filter(
                    TopicTaxonomy.section_id == "computer_knowledge",
                    TopicTaxonomy.topic == topic,
                    TopicTaxonomy.subtopic == sub,
                )
                .first()
            )
            if not exists:
                db.add(
                    TopicTaxonomy(
                        subject="Computer Knowledge",
                        section_id="computer_knowledge",
                        topic=topic,
                        subtopic=sub,
                    )
                )
                added += 1
    if added:
        db.commit()
    return added


def sync_learning_resources(db: Session) -> int:
    """Idempotently seed/refresh curated lessons and safely deduplicate legacy resource IDs."""
    changed = 0
    catalog_ids = {item["id"] for item in CURATED_LESSONS}
    by_canon_topic = {canonical_topic(item["topic"]).lower(): item["id"] for item in CURATED_LESSONS}

    for item in CURATED_LESSONS:
        res = db.get(LearningResource, item["id"])
        if not res:
            res = LearningResource(
                id=item["id"],
                subject=item["subject"],
                section_id=item["section_id"],
                topic=item["topic"],
                subtopic=item["subtopic"],
                title=item["title"],
                resource_type="lesson",
                concept_explanation=item["concept_explanation"],
                formulas_json=json.dumps(item["formulas"]),
                worked_examples_json=json.dumps(item["worked_examples"]),
                common_mistakes_json=json.dumps(item["common_mistakes"]),
                shortcuts_json=json.dumps(item["shortcuts"]),
                pdf_path=None,
                is_verified=True,
                source_ref="OMEGA SRI Verified Curriculum",
            )
            db.add(res)
            changed += 1
        elif res.topic != item["topic"] or res.title != item["title"]:
            res.subject = item["subject"]
            res.section_id = item["section_id"]
            res.topic = item["topic"]
            res.subtopic = item["subtopic"]
            res.title = item["title"]
            res.concept_explanation = item["concept_explanation"]
            res.formulas_json = json.dumps(item["formulas"])
            res.worked_examples_json = json.dumps(item["worked_examples"])
            res.common_mistakes_json = json.dumps(item["common_mistakes"])
            res.shortcuts_json = json.dumps(item["shortcuts"])
            changed += 1
        mapping = (
            db.query(ResourceTopicMapping)
            .filter(
                ResourceTopicMapping.resource_id == item["id"],
                ResourceTopicMapping.section_id == item["section_id"],
                ResourceTopicMapping.topic == item["topic"],
                ResourceTopicMapping.subtopic == item["subtopic"],
            )
            .first()
        )
        if not mapping:
            db.add(
                ResourceTopicMapping(
                    resource_id=item["id"],
                    section_id=item["section_id"],
                    topic=item["topic"],
                    subtopic=item["subtopic"],
                    priority=1,
                )
            )
            changed += 1

    db.flush()

    # Safe, reference-preserving cleanup of legacy duplicate resource rows (e.g. res_computer_basics -> res_comp_network)
    all_res = db.query(LearningResource).all()
    for r in all_res:
        if r.id in catalog_ids:
            continue
        target_id = by_canon_topic.get(canonical_topic(r.topic).lower())
        if target_id and db.get(LearningResource, target_id):
            db.query(StudyRecommendation).filter(StudyRecommendation.resource_id == r.id).update(
                {"resource_id": target_id}, synchronize_session=False
            )
            db.query(ResourceTopicMapping).filter(ResourceTopicMapping.resource_id == r.id).delete(
                synchronize_session=False
            )
            db.delete(r)
            changed += 1

    if changed:
        db.commit()
    return changed


def record_attempt_question_performance(
    db: Session,
    attempt: ExamAttempt,
    questions: list[ExamPaperQuestion],
    responses_by_qno: dict[int, AttemptResponse],
    cfg: dict[str, Any],
) -> int:
    """Persist per-question performance records idempotently for a submitted attempt."""
    sec_cfg_map = {s["id"]: s for s in cfg["sections"]}
    overrides = {
        ov.qno: ov
        for ov in db.query(QuestionClassificationOverride)
        .filter(QuestionClassificationOverride.paper_id == attempt.paper_id)
        .all()
    }
    existing_qnos = {
        r[0]
        for r in db.query(QuestionPerformanceRecord.qno)
        .filter(QuestionPerformanceRecord.attempt_id == attempt.id)
        .all()
    }
    inserted = 0
    for q in questions:
        if q.qno in existing_qnos:
            continue
        sc = sec_cfg_map.get(q.section_id) or cfg["sections"][0]
        pos_m = float(sc["marks_per_correct"])
        neg_m = float(sc["negative_marks"])
        resp = responses_by_qno.get(q.qno)
        sel = resp.selected_option if resp else None
        t_spent = float(resp.time_spent_sec) if resp else 0.0

        ov = overrides.get(q.qno)
        subj = ov.subject if ov else section_to_subject(q.section_id)
        topic = ov.topic if ov else (q.topic or "General")
        subtopic = ov.subtopic if ov else (q.subtopic or "General")
        diff = ov.difficulty if ov else (q.difficulty or "moderate")

        if sel is None:
            status_val = "unattempted"
            marks = 0.0
            neg = 0.0
        elif sel == q.correct_answer:
            status_val = "correct"
            marks = pos_m
            neg = 0.0
        else:
            status_val = "incorrect"
            marks = -neg_m
            neg = neg_m

        expl_ref = (q.detailed_explanation or "")[:240]
        db.add(
            QuestionPerformanceRecord(
                tenant_id=attempt.tenant_id,
                user_id=attempt.user_id,
                paper_id=attempt.paper_id,
                attempt_id=attempt.id,
                qno=q.qno,
                section_id=q.section_id,
                subject=subj,
                topic=topic,
                subtopic=subtopic,
                difficulty=diff,
                selected_answer=sel,
                correct_answer=q.correct_answer,
                status=status_val,
                marks_awarded=round(marks, 2),
                negative_marks=round(neg, 2),
                time_spent_sec=round(t_spent, 2),
                explanation_ref=expl_ref,
            )
        )
        inserted += 1
    if inserted:
        db.commit()
    return inserted


def _classify_mastery_with_reason(
    total_q: int,
    total_att: int,
    accuracy_pct: float,
    trend_delta_pct: float,
    practice_cnt: int = 0,
    practice_acc: float | None = None,
    retest_cnt: int = 0,
    retest_acc: float | None = None,
) -> tuple[str, str]:
    if total_q == 0:
        return "not_assessed", "No CBT questions assessed yet."
    if total_q >= MASTERED_MIN_QUESTIONS and total_att >= MASTERED_MIN_ATTEMPTS and accuracy_pct >= MASTERED_MIN_ACCURACY:
        return (
            "mastered",
            f"CBT accuracy {accuracy_pct}% across {total_q} questions and {total_att} attempts meets mastery (>=85%, >=6 Qs, >=2 attempts).",
        )
    if total_q >= PROFICIENT_MIN_QUESTIONS and accuracy_pct >= PROFICIENT_MIN_ACCURACY:
        return (
            "proficient",
            f"CBT accuracy {accuracy_pct}% across {total_q} questions meets proficiency (>=70%, >=4 Qs).",
        )
    if trend_delta_pct >= 10.0 and accuracy_pct >= 30.0:
        return (
            "improving",
            f"CBT trend improved by +{trend_delta_pct}% (current CBT {accuracy_pct}% across {total_q} Qs).",
        )
    if retest_cnt >= 1 and retest_acc is not None and retest_acc >= 75.0:
        return (
            "improving",
            f"Retest accuracy {retest_acc}% across {retest_cnt} retest(s) shows improvement from CBT baseline {accuracy_pct}% ({total_q} Qs).",
        )
    if practice_cnt >= 2 and practice_acc is not None and practice_acc >= 80.0:
        return (
            "improving",
            f"Targeted practice accuracy {practice_acc}% across {practice_cnt} session(s) shows improvement over CBT baseline {accuracy_pct}%.",
        )
    if total_q >= WEAK_MIN_QUESTIONS and accuracy_pct < 50.0:
        return (
            "weak",
            f"CBT accuracy {accuracy_pct}% across {total_q} questions is below 50% threshold with insufficient practice/retest recovery.",
        )
    return (
        "needs_more_practice",
        f"CBT accuracy {accuracy_pct}% across {total_q} questions requires more assessed samples (>=4 Qs for proficient).",
    )


def _classify_mastery_status(
    total_q: int,
    total_att: int,
    accuracy_pct: float,
    trend_delta_pct: float,
    practice_cnt: int = 0,
    practice_acc: float | None = None,
    retest_cnt: int = 0,
    retest_acc: float | None = None,
) -> str:
    return _classify_mastery_with_reason(
        total_q, total_att, accuracy_pct, trend_delta_pct, practice_cnt, practice_acc, retest_cnt, retest_acc
    )[0]


def recompute_student_mastery(
    db: Session,
    user_id: int,
    tenant_id: int,
    latest_attempt_id: str | None = None,
) -> list[StudentTopicMastery]:
    """Recompute longitudinal topic mastery & weakness status from stored performance + practice."""
    q_rows = (
        db.query(QuestionPerformanceRecord)
        .filter(
            QuestionPerformanceRecord.user_id == user_id,
            QuestionPerformanceRecord.tenant_id == tenant_id,
        )
        .order_by(QuestionPerformanceRecord.recorded_at.asc())
        .all()
    )
    p_rows = (
        db.query(PracticeSession)
        .filter(
            PracticeSession.user_id == user_id,
            PracticeSession.tenant_id == tenant_id,
            PracticeSession.status == "submitted",
        )
        .all()
    )

    by_topic: dict[tuple[str, str], list[QuestionPerformanceRecord]] = defaultdict(list)
    for r in q_rows:
        by_topic[(r.section_id, r.topic)].append(r)

    practice_counts: dict[str, int] = defaultdict(int)
    practice_accs: dict[str, list[float]] = defaultdict(list)
    retest_counts: dict[str, int] = defaultdict(int)
    retest_accs: dict[str, list[float]] = defaultdict(list)
    retest_deltas: dict[str, list[float]] = defaultdict(list)
    for p in p_rows:
        if p.topic_filter:
            key = canonical_topic(p.topic_filter).lower()
            practice_counts[key] += 1
            practice_accs[key].append(float(p.accuracy_pct))
            if p.mode == "retest":
                retest_counts[key] += 1
                retest_accs[key].append(float(p.accuracy_pct))
                if p.improvement_delta_pct is not None:
                    retest_deltas[key].append(float(p.improvement_delta_pct))

    updated_rows: list[StudentTopicMastery] = []
    now = datetime.now(timezone.utc)

    for (sec_id, topic), items in by_topic.items():
        subj = items[-1].subject
        attempt_ids = list(dict.fromkeys(i.attempt_id for i in items))
        total_q = len(items)
        correct = sum(1 for i in items if i.status == "correct")
        wrong = sum(1 for i in items if i.status == "incorrect")
        unatt = sum(1 for i in items if i.status == "unattempted")
        attempted = correct + wrong
        acc = round((correct / attempted) * 100.0, 1) if attempted > 0 else 0.0
        timed = [i.time_spent_sec for i in items if i.time_spent_sec > 0]
        avg_t = round(sum(timed) / len(timed), 2) if timed else 0.0
        marks = round(sum(i.marks_awarded for i in items), 2)

        t_key = canonical_topic(topic).lower()
        p_cnt = practice_counts.get(t_key, 0)
        p_acc = round(sum(practice_accs[t_key]) / len(practice_accs[t_key]), 1) if practice_accs.get(t_key) else None
        r_cnt = retest_counts.get(t_key, 0)
        r_acc = round(sum(retest_accs[t_key]) / len(retest_accs[t_key]), 1) if retest_accs.get(t_key) else None

        trend_delta = 0.0
        if len(attempt_ids) >= 2:
            first_items = [i for i in items if i.attempt_id == attempt_ids[0]]
            last_items = [i for i in items if i.attempt_id == attempt_ids[-1]]
            f_att = sum(1 for i in first_items if i.status in ("correct", "incorrect"))
            l_att = sum(1 for i in last_items if i.status in ("correct", "incorrect"))
            f_acc = (sum(1 for i in first_items if i.status == "correct") / f_att * 100.0) if f_att else 0.0
            l_acc = (sum(1 for i in last_items if i.status == "correct") / l_att * 100.0) if l_att else 0.0
            trend_delta = round(l_acc - f_acc, 1)
        elif retest_deltas.get(t_key):
            trend_delta = round(retest_deltas[t_key][-1], 1)

        m_status = _classify_mastery_status(total_q, len(attempt_ids), acc, trend_delta, p_cnt, p_acc, r_cnt, r_acc)

        row = (
            db.query(StudentTopicMastery)
            .filter(
                StudentTopicMastery.user_id == user_id,
                StudentTopicMastery.section_id == sec_id,
                StudentTopicMastery.topic == topic,
                StudentTopicMastery.subtopic == "__all__",
            )
            .first()
        )
        if not row:
            row = StudentTopicMastery(
                tenant_id=tenant_id,
                user_id=user_id,
                section_id=sec_id,
                subject=subj,
                topic=topic,
                subtopic="__all__",
            )
            db.add(row)
        row.total_attempts = len(attempt_ids)
        row.total_questions = total_q
        row.correct_count = correct
        row.wrong_count = wrong
        row.unattempted_count = unatt
        row.accuracy_pct = acc
        row.avg_time_sec = avg_t
        row.marks_obtained = marks
        row.mastery_status = m_status
        row.trend_delta_pct = trend_delta
        row.practice_sessions_count = p_cnt
        row.retest_count = r_cnt
        row.last_assessed_at = items[-1].recorded_at
        row.updated_at = now
        updated_rows.append(row)

    # Persist weakness records for the latest attempt & update resolution status
    if latest_attempt_id:
        res = (
            db.query(AttemptResult)
            .filter(AttemptResult.attempt_id == latest_attempt_id, AttemptResult.user_id == user_id)
            .first()
        )
        if res:
            for diag in json.loads(res.weakness_diagnosis_json or "[]"):
                if diag.get("section_id") == "all":
                    continue
                sec_id = diag["section_id"]
                topic = diag["topic"]
                existing_w = (
                    db.query(WeaknessRecord)
                    .filter(
                        WeaknessRecord.attempt_id == latest_attempt_id,
                        WeaknessRecord.section_id == sec_id,
                        WeaknessRecord.topic == topic,
                        WeaknessRecord.subtopic == "__all__",
                    )
                    .first()
                )
                t_items = by_topic.get((sec_id, topic), [])
                t_att = sum(1 for i in t_items if i.status in ("correct", "incorrect"))
                t_acc = round((sum(1 for i in t_items if i.status == "correct") / t_att) * 100.0, 1) if t_att else 0.0
                if not existing_w:
                    db.add(
                        WeaknessRecord(
                            tenant_id=tenant_id,
                            user_id=user_id,
                            attempt_id=latest_attempt_id,
                            section_id=sec_id,
                            subject=section_to_subject(sec_id),
                            topic=topic,
                            subtopic="__all__",
                            error_pattern=diag.get("classification", "C_conceptual_misunderstanding"),
                            confidence=diag.get("confidence", "medium"),
                            evidence=diag.get("evidence", ""),
                            sample_size=len(t_items),
                            accuracy_pct=t_acc,
                            status="active",
                        )
                    )

    # Update active weakness statuses based on latest mastery
    mastery_map = {(m.section_id, m.topic): m.mastery_status for m in updated_rows}
    active_ws = (
        db.query(WeaknessRecord)
        .filter(WeaknessRecord.user_id == user_id, WeaknessRecord.tenant_id == tenant_id, WeaknessRecord.status != "resolved")
        .all()
    )
    for w in active_ws:
        ms = mastery_map.get((w.section_id, w.topic))
        if ms in ("proficient", "mastered"):
            w.status = "resolved"
            w.updated_at = now
        elif ms == "improving":
            w.status = "improving"
            w.updated_at = now

    db.commit()
    return updated_rows


def generate_recommendations_for_attempt(
    db: Session,
    user: User,
    attempt_id: str,
) -> list[StudyRecommendation]:
    """Automatically map detected weaknesses from an attempt to verified LearningResources / StudyPackages."""
    sync_learning_resources(db)
    weaknesses = (
        db.query(WeaknessRecord)
        .filter(
            WeaknessRecord.attempt_id == attempt_id,
            WeaknessRecord.user_id == user.id,
            WeaknessRecord.tenant_id == user.tenant_id,
        )
        .all()
    )
    recs: list[StudyRecommendation] = []
    for w in weaknesses:
        existing = (
            db.query(StudyRecommendation)
            .filter(
                StudyRecommendation.user_id == user.id,
                StudyRecommendation.attempt_id == attempt_id,
                StudyRecommendation.section_id == w.section_id,
                StudyRecommendation.topic == w.topic,
            )
            .first()
        )
        if existing:
            recs.append(existing)
            continue

        # Match a verified LearningResource by canonical topic (with alias support) or section
        canon = canonical_topic(w.topic)
        res = (
            db.query(LearningResource)
            .filter(LearningResource.is_verified.is_(True), LearningResource.topic == canon)
            .first()
        )
        if not res:
            res = (
                db.query(LearningResource)
                .filter(LearningResource.is_verified.is_(True), LearningResource.topic == w.topic)
                .first()
            )
        if not res:
            subj = section_to_subject(w.section_id)
            res = (
                db.query(LearningResource)
                .filter(LearningResource.is_verified.is_(True), LearningResource.subject == subj)
                .first()
            )
        pkg = (
            db.query(StudyPackage)
            .filter(
                StudyPackage.user_id == user.id,
                StudyPackage.tenant_id == user.tenant_id,
                StudyPackage.topic.in_([w.topic, canon]),
            )
            .order_by(StudyPackage.created_at.desc())
            .first()
        )
        rec = StudyRecommendation(
            id=uuid.uuid4().hex[:16],
            tenant_id=user.tenant_id,
            user_id=user.id,
            attempt_id=attempt_id,
            weakness_id=w.id,
            resource_id=res.id if res else None,
            study_package_id=pkg.id if pkg else None,
            section_id=w.section_id,
            topic=w.topic,
            subtopic=w.subtopic,
            reason=f"{w.error_pattern.replace('_', ' ')}: {w.evidence}",
            status="recommended",
        )
        db.add(rec)
        recs.append(rec)
    if recs:
        db.commit()
    return recs


def get_student_analytics_overview(
    db: Session,
    user: User,
    exam_id: str | None = None,
    subject: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    attempt_id: str | None = None,
) -> dict[str, Any]:
    """Build real-data student analytics & charts payload with filters and clean empty state."""
    sync_topic_taxonomy(db)
    sync_learning_resources(db)

    all_results = (
        db.query(AttemptResult)
        .filter(AttemptResult.user_id == user.id, AttemptResult.tenant_id == user.tenant_id)
        .order_by(AttemptResult.created_at.asc())
        .all()
    )
    papers_map = {p.id: p.title for p in db.query(ExamPaper).all()}

    # Filter AttemptResults
    filtered_results: list[AttemptResult] = []
    dt_from = datetime.fromisoformat(date_from).replace(tzinfo=timezone.utc) if date_from else None
    dt_to = datetime.fromisoformat(date_to).replace(tzinfo=timezone.utc) if date_to else None
    for r in all_results:
        if exam_id and r.paper_id != exam_id:
            continue
        if attempt_id and r.attempt_id != attempt_id:
            continue
        if dt_from and r.created_at < dt_from:
            continue
        if dt_to and r.created_at > dt_to:
            continue
        filtered_results.append(r)

    target_attempt_ids = {r.attempt_id for r in filtered_results}
    q_query = db.query(QuestionPerformanceRecord).filter(
        QuestionPerformanceRecord.user_id == user.id,
        QuestionPerformanceRecord.tenant_id == user.tenant_id,
    )
    if target_attempt_ids:
        q_query = q_query.filter(QuestionPerformanceRecord.attempt_id.in_(target_attempt_ids))
    elif exam_id or attempt_id or dt_from or dt_to:
        q_query = q_query.filter(QuestionPerformanceRecord.attempt_id == "__none__")
    if subject:
        q_query = q_query.filter(QuestionPerformanceRecord.subject == subject)
    q_rows = q_query.order_by(QuestionPerformanceRecord.recorded_at.asc()).all()

    mastery_rows = (
        db.query(StudentTopicMastery)
        .filter(
            StudentTopicMastery.user_id == user.id,
            StudentTopicMastery.tenant_id == user.tenant_id,
            StudentTopicMastery.subtopic == "__all__",
        )
        .all()
    )
    if subject:
        mastery_rows = [m for m in mastery_rows if m.subject == subject]

    practice_rows = (
        db.query(PracticeSession)
        .filter(
            PracticeSession.user_id == user.id,
            PracticeSession.tenant_id == user.tenant_id,
            PracticeSession.status == "submitted",
        )
        .order_by(PracticeSession.created_at.asc())
        .all()
    )
    pkg_rows = (
        db.query(StudyPackage)
        .filter(StudyPackage.user_id == user.id, StudyPackage.tenant_id == user.tenant_id)
        .order_by(StudyPackage.created_at.desc())
        .all()
    )
    rec_rows = (
        db.query(StudyRecommendation)
        .filter(StudyRecommendation.user_id == user.id, StudyRecommendation.tenant_id == user.tenant_id)
        .order_by(StudyRecommendation.created_at.desc())
        .all()
    )
    weak_rows = (
        db.query(WeaknessRecord)
        .filter(WeaknessRecord.user_id == user.id, WeaknessRecord.tenant_id == user.tenant_id)
        .order_by(WeaknessRecord.accuracy_pct.asc())
        .all()
    )

    if not filtered_results and not q_rows:
        return {
            "has_data": False,
            "summary": {
                "total_attempts": 0,
                "overall_accuracy_pct": 0.0,
                "avg_score": 0.0,
                "best_score": 0.0,
                "total_correct": 0,
                "total_wrong": 0,
                "total_unattempted": 0,
                "avg_response_time_sec": 0.0,
                "practice_sessions": len(practice_rows),
                "retests_completed": sum(1 for p in practice_rows if p.mode == "retest"),
                "study_packages": len(pkg_rows),
            },
            "subject_performance": [],
            "topic_accuracy": [],
            "weakest_topics": [],
            "attempt_trends": [],
            "time_vs_accuracy": [],
            "practice_improvement": [],
            "mastery_distribution": {},
            "recommendations": [],
            "available_filters": {
                "exams": [{"paper_id": p.id, "title": p.title} for p in db.query(ExamPaper).all()],
                "subjects": sorted(set(SECTION_SUBJECT_MAP.values())),
                "attempts": [],
            },
        }

    # Aggregate subject & topic stats from QuestionPerformanceRecord (or fallback to AttemptResult if older attempt)
    subj_agg: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"subject": "", "total": 0, "correct": 0, "wrong": 0, "unattempted": 0, "marks": 0.0, "time_sec": 0.0}
    )
    topic_agg: dict[tuple[str, str], dict[str, Any]] = defaultdict(
        lambda: {"subject": "", "section_id": "", "topic": "", "total": 0, "correct": 0, "wrong": 0, "unattempted": 0, "marks": 0.0, "time_sec": 0.0}
    )
    overall_agg: dict[tuple[str, str], dict[str, Any]] = defaultdict(
        lambda: {
            "subject": "", "topic": "", "tiers": set(), "attempt_ids": [], "attempt_stats": defaultdict(lambda: [0, 0]),
            "total": 0, "correct": 0, "wrong": 0, "unattempted": 0, "marks": 0.0, "time_sec": 0.0,
        }
    )

    if q_rows:
        for r in q_rows:
            sa = subj_agg[r.subject]
            sa["subject"] = r.subject
            sa["total"] += 1
            sa["marks"] = round(sa["marks"] + r.marks_awarded, 2)
            sa["time_sec"] = round(sa["time_sec"] + r.time_spent_sec, 2)
            ta = topic_agg[(r.section_id, r.topic)]
            ta["subject"] = r.subject
            ta["section_id"] = r.section_id
            ta["topic"] = r.topic
            ta["total"] += 1
            ta["marks"] = round(ta["marks"] + r.marks_awarded, 2)
            ta["time_sec"] = round(ta["time_sec"] + r.time_spent_sec, 2)

            canon = canonical_topic(r.topic)
            oa = overall_agg[(r.subject, canon)]
            oa["subject"] = r.subject
            oa["topic"] = canon
            oa["tiers"].add(r.section_id)
            if r.attempt_id not in oa["attempt_stats"]:
                oa["attempt_ids"].append(r.attempt_id)
            oa["total"] += 1
            oa["marks"] = round(oa["marks"] + r.marks_awarded, 2)
            oa["time_sec"] = round(oa["time_sec"] + r.time_spent_sec, 2)

            if r.status == "correct":
                sa["correct"] += 1
                ta["correct"] += 1
                oa["correct"] += 1
                oa["attempt_stats"][r.attempt_id][0] += 1
            elif r.status == "incorrect":
                sa["wrong"] += 1
                ta["wrong"] += 1
                oa["wrong"] += 1
                oa["attempt_stats"][r.attempt_id][1] += 1
            else:
                sa["unattempted"] += 1
                ta["unattempted"] += 1
                oa["unattempted"] += 1
    else:
        for res in filtered_results:
            for sb in json.loads(res.section_breakdown_json or "[]"):
                s_name = section_to_subject(sb["section_id"])
                if subject and s_name != subject:
                    continue
                sa = subj_agg[s_name]
                sa["subject"] = s_name
                sa["total"] += sb.get("total", 0)
                sa["correct"] += sb.get("correct", 0)
                sa["wrong"] += sb.get("wrong", 0)
                sa["unattempted"] += sb.get("unattempted", 0)
                sa["marks"] = round(sa["marks"] + sb.get("score", 0.0), 2)
                sa["time_sec"] = round(sa["time_sec"] + sb.get("time_spent_sec", 0.0), 2)
            for tb in json.loads(res.topic_breakdown_json or "[]"):
                s_name = section_to_subject(tb["section_id"])
                if subject and s_name != subject:
                    continue
                ta = topic_agg[(tb["section_id"], tb["topic"])]
                ta["subject"] = s_name
                ta["section_id"] = tb["section_id"]
                ta["topic"] = tb["topic"]
                ta["total"] += tb.get("total", 0)
                ta["correct"] += tb.get("correct", 0)
                ta["wrong"] += tb.get("wrong", 0)
                ta["unattempted"] += tb.get("unattempted", 0)
                ta["time_sec"] = round(ta["time_sec"] + tb.get("time_spent_sec", 0.0), 2)

    mastery_lookup = {(m.section_id, m.topic): m for m in mastery_rows}
    subject_perf = []
    for sa in subj_agg.values():
        att = sa["correct"] + sa["wrong"]
        sa["accuracy_pct"] = round((sa["correct"] / att) * 100.0, 1) if att else 0.0
        subject_perf.append(sa)

    p_by_topic: dict[str, list[PracticeSession]] = defaultdict(list)
    for pr in practice_rows:
        if pr.topic_filter:
            p_by_topic[canonical_topic(pr.topic_filter).lower()].append(pr)

    topic_accuracy = []
    time_vs_accuracy = []
    for (sec_id, topic), ta in topic_agg.items():
        att = ta["correct"] + ta["wrong"]
        acc = round((ta["correct"] / att) * 100.0, 1) if att else 0.0
        avg_t = round(ta["time_sec"] / ta["total"], 1) if ta["total"] else 0.0
        m = mastery_lookup.get((sec_id, topic))
        t_key = canonical_topic(topic).lower()
        t_pracs = p_by_topic.get(t_key, [])
        t_rets = [pr for pr in t_pracs if pr.mode == "retest"]
        p_acc = round(sum(pr.accuracy_pct for pr in t_pracs) / len(t_pracs), 1) if t_pracs else None
        r_acc = round(sum(pr.accuracy_pct for pr in t_rets) / len(t_rets), 1) if t_rets else None
        t_delta = m.trend_delta_pct if m else 0.0
        att_cnt = m.total_attempts if m else 1
        m_status, m_reason = _classify_mastery_with_reason(
            ta["total"], att_cnt, acc, t_delta, len(t_pracs), p_acc, len(t_rets), r_acc
        )
        row_obj = {
            "subject": ta["subject"],
            "section_id": sec_id,
            "topic": topic,
            "total": ta["total"],
            "correct": ta["correct"],
            "wrong": ta["wrong"],
            "unattempted": ta["unattempted"],
            "accuracy_pct": acc,
            "avg_time_sec": avg_t,
            "marks_obtained": ta["marks"],
            "mastery_status": m_status,
            "classification_reason": m_reason,
            "trend_delta_pct": t_delta,
            "practice_accuracy_pct": p_acc,
            "retest_accuracy_pct": r_acc,
        }
        topic_accuracy.append(row_obj)
        time_vs_accuracy.append({
            "topic": topic,
            "subject": ta["subject"],
            "avg_time_sec": avg_t,
            "accuracy_pct": acc,
            "total_questions": ta["total"],
        })
    topic_accuracy.sort(key=lambda x: (x["accuracy_pct"], -x["wrong"]))

    total_c = sum(s["correct"] for s in subject_perf)
    total_w = sum(s["wrong"] for s in subject_perf)
    total_u = sum(s["unattempted"] for s in subject_perf)
    total_att = total_c + total_w
    overall_acc = round((total_c / total_att) * 100.0, 1) if total_att else 0.0

    attempt_trends = []
    for res in filtered_results:
        att_c = res.correct_count + res.wrong_count
        acc = round((res.correct_count / att_c) * 100.0, 1) if att_c else 0.0
        attempt_trends.append({
            "attempt_id": res.attempt_id,
            "paper_id": res.paper_id,
            "paper_title": papers_map.get(res.paper_id, res.paper_id),
            "total_score": res.total_score,
            "max_score": res.max_score,
            "accuracy_pct": acc,
            "avg_time_sec": res.avg_response_time_sec,
            "created_at": res.created_at.isoformat(),
        })

    mastery_dist: dict[str, int] = defaultdict(int)
    for t in topic_accuracy:
        mastery_dist[t["mastery_status"]] += 1

    res_lookup = {r.id: r for r in db.query(LearningResource).all()}
    filtered_recs = [
        rc for rc in rec_rows
        if (not subject or section_to_subject(rc.section_id) == subject)
        and (not attempt_id or rc.attempt_id == attempt_id)
    ]
    filtered_recs.sort(
        key=lambda rc: (
            1 if (rc.reason or "").startswith("A knowledge gap") else 0,
            0 if rc.resource_id else 1,
            -rc.created_at.timestamp(),
        )
    )
    recs_out = []
    for rc in filtered_recs[:16]:
        lr = res_lookup.get(rc.resource_id) if rc.resource_id else None
        recs_out.append({
            "id": rc.id,
            "attempt_id": rc.attempt_id,
            "section_id": rc.section_id,
            "topic": rc.topic,
            "reason": rc.reason,
            "status": rc.status,
            "study_package_id": rc.study_package_id,
            "resource": {
                "id": lr.id,
                "title": lr.title,
                "concept_explanation": lr.concept_explanation,
                "formulas": json.loads(lr.formulas_json),
                "worked_examples": json.loads(lr.worked_examples_json),
                "common_mistakes": json.loads(lr.common_mistakes_json),
                "shortcuts": json.loads(lr.shortcuts_json),
            } if lr else None,
        })

    weakest_topics = []
    for t in [x for x in topic_accuracy if x["mastery_status"] in ("weak", "needs_more_practice")][:8]:
        w_rec = next((w for w in weak_rows if w.topic == t["topic"] and w.section_id == t["section_id"]), None)
        weakest_topics.append({
            **t,
            "error_pattern": w_rec.error_pattern if w_rec else "C_conceptual_misunderstanding",
            "confidence": w_rec.confidence if w_rec else "medium",
            "evidence": w_rec.evidence if w_rec else f"{t['correct']}/{t['correct']+t['wrong']} correct ({t['accuracy_pct']}%)",
        })

    practice_improvement = [
        {
            "session_id": p.id,
            "mode": p.mode,
            "topic": p.topic_filter or "Mixed",
            "accuracy_pct": p.accuracy_pct,
            "baseline_accuracy_pct": p.baseline_accuracy_pct,
            "improvement_delta_pct": p.improvement_delta_pct,
            "avg_time_sec": p.avg_time_sec,
            "submitted_at": p.submitted_at.isoformat() if p.submitted_at else p.created_at.isoformat(),
        }
        for p in practice_rows
    ]

    return {
        "has_data": True,
        "summary": {
            "total_attempts": len(filtered_results),
            "overall_accuracy_pct": overall_acc,
            "avg_score": round(sum(r.total_score for r in filtered_results) / len(filtered_results), 2) if filtered_results else 0.0,
            "best_score": round(max((r.total_score for r in filtered_results), default=0.0), 2),
            "total_correct": total_c,
            "total_wrong": total_w,
            "total_unattempted": total_u,
            "avg_response_time_sec": round(sum(r.avg_response_time_sec for r in filtered_results) / len(filtered_results), 2) if filtered_results else 0.0,
            "practice_sessions": len(practice_rows),
            "retests_completed": sum(1 for p in practice_rows if p.mode == "retest"),
            "study_packages": len(pkg_rows),
        },
        "subject_performance": subject_perf,
        "topic_accuracy": topic_accuracy,
        "overall_topic_mastery": sorted(
            [
                (lambda att_c, att_ids, t_pracs, t_rets: (
                    lambda acc, p_acc, r_acc, t_delta: (
                        lambda m_st, m_rsn: {
                            "subject": oa["subject"],
                            "topic": oa["topic"],
                            "tiers_assessed": sorted(oa["tiers"]),
                            "total_attempts": len(att_ids),
                            "total": oa["total"],
                            "correct": oa["correct"],
                            "wrong": oa["wrong"],
                            "unattempted": oa["unattempted"],
                            "accuracy_pct": acc,
                            "avg_time_sec": round(oa["time_sec"] / oa["total"], 1) if oa["total"] else 0.0,
                            "marks_obtained": oa["marks"],
                            "practice_accuracy_pct": p_acc,
                            "retest_accuracy_pct": r_acc,
                            "trend_delta_pct": t_delta,
                            "mastery_status": m_st,
                            "classification_reason": m_rsn,
                        }
                    )(*_classify_mastery_with_reason(oa["total"], len(att_ids), acc, t_delta, len(t_pracs), p_acc, len(t_rets), r_acc))
                )(
                    round((oa["correct"] / att_c) * 100.0, 1) if att_c else 0.0,
                    round(sum(pr.accuracy_pct for pr in t_pracs) / len(t_pracs), 1) if t_pracs else None,
                    round(sum(pr.accuracy_pct for pr in t_rets) / len(t_rets), 1) if t_rets else None,
                    round(
                        (
                            (oa["attempt_stats"][att_ids[-1]][0] / max(1, sum(oa["attempt_stats"][att_ids[-1]])) * 100.0)
                            - (oa["attempt_stats"][att_ids[0]][0] / max(1, sum(oa["attempt_stats"][att_ids[0]])) * 100.0)
                        ),
                        1,
                    )
                    if len(att_ids) >= 2
                    else (
                        round(float(t_rets[-1].improvement_delta_pct), 1)
                        if t_rets and t_rets[-1].improvement_delta_pct is not None
                        else 0.0
                    ),
                ))(
                    oa["correct"] + oa["wrong"],
                    oa["attempt_ids"],
                    p_by_topic.get(oa["topic"].lower(), []),
                    [pr for pr in p_by_topic.get(oa["topic"].lower(), []) if pr.mode == "retest"],
                )
                for oa in overall_agg.values()
            ],
            key=lambda x: (x["accuracy_pct"], -x["wrong"]),
        ),
        "weakest_topics": weakest_topics,
        "attempt_trends": attempt_trends,
        "time_vs_accuracy": time_vs_accuracy,
        "practice_improvement": practice_improvement,
        "mastery_distribution": dict(mastery_dist),
        "recommendations": recs_out,
        "available_filters": {
            "exams": [{"paper_id": p.id, "title": p.title} for p in db.query(ExamPaper).all()],
            "subjects": sorted(set(SECTION_SUBJECT_MAP.values())),
            "attempts": [
                {"attempt_id": r.attempt_id, "label": f"{papers_map.get(r.paper_id, r.paper_id)} ({r.total_score}/{r.max_score})"}
                for r in reversed(all_results)
            ],
        },
    }


def get_teaching_coverage_report(db: Session) -> dict[str, Any]:
    """Summarize direct, alias, and uncovered exam topics plus resource/mapping integrity."""
    sync_topic_taxonomy(db)
    sync_learning_resources(db)

    all_epq_topics = sorted({r[0] for r in db.query(ExamPaperQuestion.topic).distinct().all() if r[0]})
    excluded_placeholders = [t for t in all_epq_topics if t.lower() == "general"]
    valid_epq_topics = [t for t in all_epq_topics if t.lower() != "general"]

    all_res = db.query(LearningResource).filter(LearningResource.is_verified.is_(True)).all()
    res_by_exact = {r.topic.lower(): r for r in all_res}
    res_by_canon = {canonical_topic(r.topic).lower(): r for r in all_res}
    pkg_topics = {canonical_topic(r[0]).lower() for r in db.query(StudyPackage.topic).distinct().all()}

    direct_topics: list[str] = []
    alias_topics: list[dict[str, str]] = []
    uncovered_topics: list[str] = []
    items: list[dict[str, Any]] = []

    for t in valid_epq_topics:
        t_low = t.lower()
        canon = canonical_topic(t)
        c_low = canon.lower()
        direct_res = res_by_exact.get(t_low)
        alias_res = None if direct_res else res_by_canon.get(c_low)

        if direct_res:
            cov_type = "direct"
            direct_topics.append(t)
            matched_id = direct_res.id
        elif alias_res:
            cov_type = "alias"
            alias_topics.append({"topic": t, "canonical_topic": canon, "resource_id": alias_res.id})
            matched_id = alias_res.id
        else:
            cov_type = "uncovered"
            uncovered_topics.append(t)
            matched_id = None

        items.append({
            "topic": t,
            "canonical_topic": canon,
            "coverage_type": cov_type,
            "has_curated_lesson": cov_type in ("direct", "alias"),
            "resource_id": matched_id,
            "has_generated_pdf": c_low in pkg_topics or t_low in pkg_topics,
            "fallback_mode": "curated_lesson" if cov_type in ("direct", "alias") else "question_bank_only",
        })

    # Audit duplicate resource identifiers & invalid/missing mappings
    topic_res_ids: dict[str, list[str]] = defaultdict(list)
    for r in all_res:
        topic_res_ids[canonical_topic(r.topic)].append(r.id)
    duplicate_resource_ids = [
        {"topic": t, "resource_ids": rids}
        for t, rids in topic_res_ids.items()
        if len(rids) > 1
    ]

    valid_res_ids = {r.id for r in all_res}
    all_mappings = db.query(ResourceTopicMapping).all()
    mapped_res_ids = {m.resource_id for m in all_mappings}
    invalid_or_missing_mappings = [
        {"issue": "missing_mapping_for_resource", "resource_id": r.id}
        for r in all_res
        if r.id not in mapped_res_ids
    ] + [
        {"issue": "orphan_mapping_resource", "mapping_id": m.id, "resource_id": m.resource_id}
        for m in all_mappings
        if m.resource_id not in valid_res_ids
    ]

    covered_cnt = len(direct_topics) + len(alias_topics)
    return {
        "total_distinct_exam_topics": len(all_epq_topics),
        "excluded_placeholder_topics": excluded_placeholders,
        "valid_exam_topics_count": len(valid_epq_topics),
        "curated_lessons_total": len(CURATED_LESSONS),
        "topics_with_direct_lesson_count": len(direct_topics),
        "topics_with_direct_lesson": direct_topics,
        "topics_covered_via_alias_count": len(alias_topics),
        "topics_covered_via_alias": alias_topics,
        "uncovered_topics_count": len(uncovered_topics),
        "uncovered_topics": uncovered_topics,
        "exam_topics_with_curated_lesson": covered_cnt,
        "coverage_pct": round((covered_cnt / len(valid_epq_topics)) * 100.0, 1) if valid_epq_topics else 0.0,
        "duplicate_resource_ids": duplicate_resource_ids,
        "invalid_or_missing_mappings": invalid_or_missing_mappings,
        "topics": items,
    }

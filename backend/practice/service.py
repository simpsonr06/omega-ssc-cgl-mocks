"""Adaptive difficulty selection, missed-item reintroduction, and retest improvement tracking."""
from __future__ import annotations

import json
import random
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.analytics.engine import recompute_student_mastery
from backend.core.models import (
    AttemptResponse,
    AttemptResult,
    ExamPaperQuestion,
    PracticeSession,
    PracticeSessionQuestion,
    User,
)
from backend.core.security import log_audit
from backend.study.service import fetch_verified_explained_questions
from engine.validation.validator import validate_question


def _choose_difficulty_profile(baseline_acc: float | None) -> tuple[str, dict[str, float]]:
    if baseline_acc is None or baseline_acc < 40.0:
        return "easy_heavy", {"easy": 0.6, "moderate": 0.3, "difficult": 0.1}
    if baseline_acc <= 70.0:
        return "balanced", {"easy": 0.3, "moderate": 0.5, "difficult": 0.2}
    return "hard_heavy", {"easy": 0.15, "moderate": 0.45, "difficult": 0.4}


def _baseline_accuracy_for_topic(db: Session, attempt_id: str | None, user: User, topic: str | None) -> float | None:
    if not attempt_id or not topic:
        return None
    res = (
        db.query(AttemptResult)
        .filter(AttemptResult.attempt_id == attempt_id, AttemptResult.user_id == user.id, AttemptResult.tenant_id == user.tenant_id)
        .first()
    )
    if not res:
        return None
    for tb in json.loads(res.topic_breakdown_json):
        if tb["topic"].lower() == topic.lower():
            return float(tb["accuracy_pct"])
    return None


def create_practice_session(
    db: Session,
    user: User,
    mode: str = "topic",
    topic: str | None = None,
    subtopic: str | None = None,
    source_attempt_id: str | None = None,
    study_package_id: str | None = None,
    count: int = 10,
) -> PracticeSession:
    baseline_acc = _baseline_accuracy_for_topic(db, source_attempt_id, user, topic)
    diff_label, weights = _choose_difficulty_profile(baseline_acc)

    candidates: list[dict[str, Any]] = []
    seen_texts: set[str] = set()
    recent_q_rows = (
        db.query(PracticeSessionQuestion.question_text)
        .join(PracticeSession, PracticeSession.id == PracticeSessionQuestion.session_id)
        .filter(PracticeSession.user_id == user.id, PracticeSession.tenant_id == user.tenant_id)
        .order_by(PracticeSession.created_at.desc())
        .limit(80)
        .all()
    )
    recently_seen_texts = {r[0][:120] for r in recent_q_rows}

    # 1. Reintroduce previously missed questions from source_attempt_id if available
    if source_attempt_id:
        res = (
            db.query(AttemptResult)
            .filter(AttemptResult.attempt_id == source_attempt_id, AttemptResult.user_id == user.id, AttemptResult.tenant_id == user.tenant_id)
            .first()
        )
        if res:
            resps = {r.qno: r for r in db.query(AttemptResponse).filter(AttemptResponse.attempt_id == source_attempt_id).all()}
            pqs = db.query(ExamPaperQuestion).filter(ExamPaperQuestion.paper_id == res.paper_id).all()
            for pq in pqs:
                r = resps.get(pq.qno)
                if not r or not r.selected_option or r.selected_option == pq.correct_answer:
                    continue
                if topic and pq.topic.lower() != topic.lower():
                    continue
                if len((pq.detailed_explanation or "").strip()) < 20:
                    continue
                seen_texts.add(pq.question_text[:120])
                candidates.append({
                    "question_id": f"missed_{pq.paper_id}_{pq.qno}",
                    "source_type": "cbt_missed_review",
                    "source_name": f"CBT Attempt {source_attempt_id[:8]}",
                    "section": pq.section_id,
                    "topic": pq.topic,
                    "subtopic": pq.subtopic,
                    "difficulty": pq.difficulty,
                    "question_text": pq.question_text,
                    "option_a": pq.option_a,
                    "option_b": pq.option_b,
                    "option_c": pq.option_c,
                    "option_d": pq.option_d,
                    "correct_answer": pq.correct_answer,
                    "detailed_explanation": pq.detailed_explanation,
                })

    # 2. Pull fresh verified, explained questions from read-only bank
    topics_to_fetch: list[str] = []
    if topic:
        topics_to_fetch = [topic]
    elif source_attempt_id:
        res = db.query(AttemptResult).filter(AttemptResult.attempt_id == source_attempt_id, AttemptResult.user_id == user.id).first()
        if res:
            tlist = sorted(json.loads(res.topic_breakdown_json), key=lambda x: x.get("accuracy_pct", 0.0))
            topics_to_fetch = [t["topic"] for t in tlist[:3]]
    if not topics_to_fetch:
        topics_to_fetch = ["Percentage", "Ratio & Proportion", "Algebra"]

    for t in topics_to_fetch:
        fetched = fetch_verified_explained_questions(topic=t, subtopic=subtopic, limit=count * 2)
        for q in fetched:
            key = q["question_text"][:120]
            if key in seen_texts or key in recently_seen_texts:
                continue
            seen_texts.add(key)
            candidates.append(q)
    if len(candidates) < 3:
        for t in topics_to_fetch:
            for q in fetch_verified_explained_questions(topic=t, subtopic=subtopic, limit=count * 2):
                key = q["question_text"][:120]
                if key in seen_texts:
                    continue
                seen_texts.add(key)
                candidates.append(q)
    if len(candidates) < 3:
        for t in topics_to_fetch:
            epqs = (
                db.query(ExamPaperQuestion)
                .filter(
                    ExamPaperQuestion.topic == t,
                    ExamPaperQuestion.group_id.is_(None),
                )
                .limit(count * 3)
                .all()
            )
            for pq in epqs:
                if len((pq.detailed_explanation or "").strip()) < 30:
                    continue
                key = pq.question_text[:120]
                if key in seen_texts:
                    continue
                seen_texts.add(key)
                cand = {
                    "question_id": f"epq_{pq.paper_id}_{pq.qno}",
                    "source_type": "verified_exam_paper",
                    "source_name": pq.paper_id,
                    "section": pq.section_id,
                    "topic": pq.topic,
                    "subtopic": pq.subtopic,
                    "difficulty": pq.difficulty,
                    "question_text": pq.question_text,
                    "option_a": pq.option_a,
                    "option_b": pq.option_b,
                    "option_c": pq.option_c,
                    "option_d": pq.option_d,
                    "correct_answer": pq.correct_answer,
                    "detailed_explanation": pq.detailed_explanation,
                }
                ok_q, _ = validate_question(cand)
                if not ok_q:
                    continue
                candidates.append(cand)

    if len(candidates) < 3:
        raise HTTPException(status_code=422, detail=f"Insufficient verified questions for practice (found {len(candidates)}).")

    # Adaptive difficulty selection
    rng = random.Random()
    by_diff: dict[str, list[dict[str, Any]]] = {"easy": [], "moderate": [], "difficult": []}
    for c in candidates:
        d = (c.get("difficulty") or "moderate").lower()
        key = "difficult" if d in ("difficult", "hard") else ("easy" if d == "easy" else "moderate")
        by_diff[key].append(c)
    for lst in by_diff.values():
        rng.shuffle(lst)

    picked: list[dict[str, Any]] = []
    target_n = min(count, len(candidates))
    for dkey, w in weights.items():
        want = int(round(target_n * w))
        while want > 0 and by_diff[dkey] and len(picked) < target_n:
            picked.append(by_diff[dkey].pop())
            want -= 1
    leftover = by_diff["easy"] + by_diff["moderate"] + by_diff["difficult"]
    rng.shuffle(leftover)
    while len(picked) < target_n and leftover:
        picked.append(leftover.pop())

    # Order progressively from foundational (easy) -> moderate -> difficult
    diff_order = {"easy": 0, "moderate": 1, "difficult": 2, "hard": 2}
    picked.sort(key=lambda q: diff_order.get((q.get("difficulty") or "moderate").lower(), 1))

    sess_id = uuid.uuid4().hex[:16]
    sess = PracticeSession(
        id=sess_id,
        tenant_id=user.tenant_id,
        user_id=user.id,
        source_attempt_id=source_attempt_id,
        study_package_id=study_package_id,
        mode=mode,
        topic_filter=topic,
        subtopic_filter=subtopic,
        target_difficulty=diff_label,
        status="in_progress",
        total_questions=len(picked),
        baseline_accuracy_pct=baseline_acc,
    )
    db.add(sess)
    for idx, q in enumerate(picked, 1):
        db.add(
            PracticeSessionQuestion(
                session_id=sess_id,
                qno=idx,
                source_question_id=str(q.get("question_id", idx)),
                source_type=q.get("source_type") or "verified_bank",
                source_name=q.get("source_name") or q.get("source_id") or "Verified Bank",
                section_id=q.get("section") or q.get("section_id") or "general",
                topic=q.get("topic") or topic or "General",
                subtopic=q.get("subtopic") or "General",
                difficulty=q.get("difficulty") or "moderate",
                question_text=q["question_text"],
                option_a=q["option_a"],
                option_b=q["option_b"],
                option_c=q["option_c"],
                option_d=q["option_d"],
                correct_answer=q["correct_answer"],
                detailed_explanation=q["detailed_explanation"],
            )
        )
    db.commit()
    db.refresh(sess)
    log_audit(db, user.tenant_id, user.id, "practice_session_started", "practice_session", sess.id, {"mode": mode, "topic": topic})
    return sess


def serialize_practice_session(db: Session, sess: PracticeSession) -> dict[str, Any]:
    qs = (
        db.query(PracticeSessionQuestion)
        .filter(PracticeSessionQuestion.session_id == sess.id)
        .order_by(PracticeSessionQuestion.qno)
        .all()
    )
    is_done = sess.status == "submitted"
    q_list = []
    for q in qs:
        item: dict[str, Any] = {
            "qno": q.qno,
            "topic": q.topic,
            "subtopic": q.subtopic,
            "difficulty": q.difficulty,
            "source_type": q.source_type,
            "question_text": q.question_text,
            "options": {"A": q.option_a, "B": q.option_b, "C": q.option_c, "D": q.option_d},
            "selected_option": q.selected_option,
            "time_spent_sec": q.time_spent_sec,
        }
        if is_done:
            item["correct_answer"] = q.correct_answer
            item["is_correct"] = q.selected_option == q.correct_answer if q.selected_option else False
            item["detailed_explanation"] = q.detailed_explanation
        q_list.append(item)

    return {
        "session_id": sess.id,
        "mode": sess.mode,
        "topic_filter": sess.topic_filter,
        "subtopic_filter": sess.subtopic_filter,
        "target_difficulty": sess.target_difficulty,
        "status": sess.status,
        "total_questions": sess.total_questions,
        "correct_count": sess.correct_count,
        "wrong_count": sess.wrong_count,
        "accuracy_pct": sess.accuracy_pct,
        "avg_time_sec": sess.avg_time_sec,
        "baseline_accuracy_pct": sess.baseline_accuracy_pct,
        "improvement_delta_pct": sess.improvement_delta_pct,
        "questions": q_list,
    }


def submit_practice_session(
    db: Session,
    sess: PracticeSession,
    user: User,
    answers: dict[int, dict[str, Any]],
) -> PracticeSession:
    if sess.status == "submitted":
        raise HTTPException(status_code=409, detail="Practice session already submitted")

    qs = (
        db.query(PracticeSessionQuestion)
        .filter(PracticeSessionQuestion.session_id == sess.id)
        .order_by(PracticeSessionQuestion.qno)
        .all()
    )
    correct = 0
    wrong = 0
    tot_time = 0.0
    for q in qs:
        ans_obj = answers.get(q.qno) or {}
        sel = ans_obj.get("selected_option")
        t_sec = float(ans_obj.get("time_spent_sec") or 0.0)
        q.selected_option = sel
        q.time_spent_sec = t_sec
        tot_time += t_sec
        if sel == q.correct_answer:
            correct += 1
        elif sel is not None:
            wrong += 1

    acc = round((correct / len(qs)) * 100, 1) if qs else 0.0
    sess.status = "submitted"
    sess.correct_count = correct
    sess.wrong_count = wrong
    sess.accuracy_pct = acc
    sess.avg_time_sec = round(tot_time / len(qs), 2) if qs else 0.0
    if sess.baseline_accuracy_pct is not None:
        sess.improvement_delta_pct = round(acc - sess.baseline_accuracy_pct, 1)
    sess.submitted_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(sess)
    recompute_student_mastery(db, user.id, user.tenant_id)
    log_audit(db, user.tenant_id, user.id, "practice_session_submitted", "practice_session", sess.id, {"accuracy_pct": acc})
    return sess


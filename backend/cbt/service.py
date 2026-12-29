"""Server-authoritative CBT attempt lifecycle, section locking, and submission."""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.analytics.engine import (
    generate_recommendations_for_attempt,
    record_attempt_question_performance,
    recompute_student_mastery,
)
from backend.analytics.service import compute_attempt_analytics
from backend.core.models import (
    AttemptResponse,
    AttemptResult,
    ExamAttempt,
    ExamConfigVersion,
    ExamPaper,
    ExamPaperQuestion,
    User,
)
from backend.core.security import log_audit
from backend.exams.diagram_svg import render_diagram_svg


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def load_paper_and_config(db: Session, paper_id: str, user: User) -> tuple[ExamPaper, dict[str, Any]]:
    paper = db.get(ExamPaper, paper_id)
    if not paper or (paper.tenant_id is not None and paper.tenant_id != user.tenant_id):
        raise HTTPException(status_code=404, detail="Exam paper not found")
    cfg_row = db.get(ExamConfigVersion, paper.config_id)
    if not cfg_row:
        raise HTTPException(status_code=500, detail="Exam configuration missing")
    return paper, json.loads(cfg_row.config_json)


def start_or_resume_attempt(db: Session, paper_id: str, user: User) -> tuple[ExamAttempt, dict[str, Any]]:
    paper, cfg = load_paper_and_config(db, paper_id, user)
    existing = (
        db.query(ExamAttempt)
        .filter(
            ExamAttempt.user_id == user.id,
            ExamAttempt.paper_id == paper_id,
            ExamAttempt.status == "in_progress",
        )
        .first()
    )
    if existing:
        sync_attempt_timers(db, existing, cfg)
        if existing.status == "in_progress":
            return existing, cfg

    now = datetime.now(timezone.utc)
    first_sec = cfg["sections"][0]
    total_exp = now + timedelta(minutes=int(cfg["duration_minutes"]))
    sec_exp = min(total_exp, now + timedelta(minutes=int(first_sec["duration_minutes"])))
    attempt = ExamAttempt(
        id=uuid.uuid4().hex,
        tenant_id=user.tenant_id,
        user_id=user.id,
        paper_id=paper.id,
        config_id=cfg["config_id"],
        status="in_progress",
        started_at=now,
        expires_at=total_exp,
        current_section_idx=0,
        section_started_at=now,
        section_expires_at=sec_exp,
        locked_sections_json="[]",
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    log_audit(db, user.tenant_id, user.id, "attempt_started", "exam_attempt", attempt.id, {"paper_id": paper.id})
    return attempt, cfg


def sync_attempt_timers(db: Session, attempt: ExamAttempt, cfg: dict[str, Any], now: datetime | None = None) -> None:
    """Server-authoritative timer progression: locks expired sections and auto-submits expired exams."""
    if attempt.status != "in_progress":
        return
    cur_now = now or datetime.now(timezone.utc)
    sections = cfg["sections"]
    locked: list[str] = json.loads(attempt.locked_sections_json or "[]")
    changed = False

    if cfg.get("sectional_timer_enforced", True):
        while attempt.status == "in_progress" and cur_now >= _utc(attempt.section_expires_at):
            cur_sec = sections[attempt.current_section_idx]
            if cur_sec["id"] not in locked:
                locked.append(cur_sec["id"])
            changed = True
            if attempt.current_section_idx + 1 < len(sections):
                attempt.current_section_idx += 1
                next_sec = sections[attempt.current_section_idx]
                attempt.section_started_at = _utc(attempt.section_expires_at)
                attempt.section_expires_at = min(
                    _utc(attempt.expires_at),
                    _utc(attempt.section_started_at) + timedelta(minutes=int(next_sec["duration_minutes"])),
                )
            else:
                finalize_attempt(db, attempt, cfg, auto=True, locked_override=locked, now=cur_now)
                return

    if attempt.status == "in_progress" and cur_now >= _utc(attempt.expires_at):
        for s in sections:
            if s["id"] not in locked:
                locked.append(s["id"])
        finalize_attempt(db, attempt, cfg, auto=True, locked_override=locked, now=cur_now)
        return

    if changed:
        attempt.locked_sections_json = json.dumps(locked)
        db.commit()
        db.refresh(attempt)


_SUBMIT_LOCK = threading.Lock()


def finalize_attempt(
    db: Session,
    attempt: ExamAttempt,
    cfg: dict[str, Any],
    auto: bool = False,
    locked_override: list[str] | None = None,
    now: datetime | None = None,
) -> AttemptResult:
    existing_res = db.query(AttemptResult).filter(AttemptResult.attempt_id == attempt.id).first()
    if existing_res:
        if not auto:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Attempt already submitted")
        return existing_res

    cur_now = now or datetime.now(timezone.utc)
    locked = locked_override if locked_override is not None else [s["id"] for s in cfg["sections"]]
    new_status = "auto_submitted" if auto else "submitted"
    with _SUBMIT_LOCK:
        updated = (
            db.query(ExamAttempt)
            .filter(ExamAttempt.id == attempt.id, ExamAttempt.status == "in_progress")
            .update(
                {
                    "status": new_status,
                    "submitted_at": cur_now,
                    "locked_sections_json": json.dumps(locked),
                },
                synchronize_session=False,
            )
        )
        db.commit()
    if updated == 0:
        if not auto:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Attempt already submitted")
        existing_res = db.query(AttemptResult).filter(AttemptResult.attempt_id == attempt.id).first()
        if existing_res:
            return existing_res
    db.refresh(attempt)

    questions = (
        db.query(ExamPaperQuestion)
        .filter(ExamPaperQuestion.paper_id == attempt.paper_id)
        .order_by(ExamPaperQuestion.qno)
        .all()
    )
    resps = db.query(AttemptResponse).filter(AttemptResponse.attempt_id == attempt.id).all()
    resp_map = {r.qno: r for r in resps}
    analytics = compute_attempt_analytics(questions, resp_map, cfg)

    res = AttemptResult(
        attempt_id=attempt.id,
        tenant_id=attempt.tenant_id,
        user_id=attempt.user_id,
        paper_id=attempt.paper_id,
        total_score=analytics["total_score"],
        merit_score=analytics["merit_score"],
        qualifying_score=analytics["qualifying_score"],
        max_score=analytics["max_score"],
        correct_count=analytics["correct_count"],
        wrong_count=analytics["wrong_count"],
        unattempted_count=analytics["unattempted_count"],
        negative_marks=analytics["negative_marks"],
        avg_response_time_sec=analytics["avg_response_time_sec"],
        section_breakdown_json=json.dumps(analytics["section_breakdown"]),
        topic_breakdown_json=json.dumps(analytics["topic_breakdown"]),
        subtopic_breakdown_json=json.dumps(analytics["subtopic_breakdown"]),
        weakness_diagnosis_json=json.dumps(analytics["weakness_diagnosis"]),
    )
    db.add(res)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing_res = db.query(AttemptResult).filter(AttemptResult.attempt_id == attempt.id).first()
        if existing_res:
            return existing_res
        raise
    db.refresh(res)
    record_attempt_question_performance(db, attempt, questions, resp_map, cfg)
    recompute_student_mastery(db, attempt.user_id, attempt.tenant_id, latest_attempt_id=attempt.id)
    attempt_user = db.get(User, attempt.user_id)
    if attempt_user:
        generate_recommendations_for_attempt(db, attempt_user, attempt.id)
    log_audit(
        db,
        attempt.tenant_id,
        attempt.user_id,
        "attempt_auto_submitted" if auto else "attempt_submitted",
        "exam_attempt",
        attempt.id,
        {"total_score": res.total_score},
    )
    return res


def serialize_attempt_state(db: Session, attempt: ExamAttempt, cfg: dict[str, Any]) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    sync_attempt_timers(db, attempt, cfg, now=now)
    locked = json.loads(attempt.locked_sections_json or "[]")
    sections = cfg["sections"]
    active_sec = sections[attempt.current_section_idx]

    questions = (
        db.query(ExamPaperQuestion)
        .filter(ExamPaperQuestion.paper_id == attempt.paper_id)
        .order_by(ExamPaperQuestion.qno)
        .all()
    )
    resps = db.query(AttemptResponse).filter(AttemptResponse.attempt_id == attempt.id).all()
    resp_map = {
        r.qno: {
            "selected_option": r.selected_option,
            "is_marked_for_review": r.is_marked_for_review,
            "time_spent_sec": r.time_spent_sec,
        }
        for r in resps
    }

    # STRICT: never return correct_answer or detailed_explanation in CBT delivery
    q_payload = []
    for q in questions:
        diag = json.loads(q.diagram_spec_json) if q.diagram_spec_json else None
        tbl = json.loads(q.table_json) if q.table_json else None
        q_payload.append({
            "qno": q.qno,
            "section_id": q.section_id,
            "topic": q.topic,
            "question_type": q.question_type,
            "group_id": q.group_id,
            "group_type": q.group_type,
            "passage_text": q.passage_text,
            "question_text": q.question_text,
            "options": {"A": q.option_a, "B": q.option_b, "C": q.option_c, "D": q.option_d},
            "table_data": tbl,
            "diagram_svg": render_diagram_svg(diag),
        })

    rem_exam = max(0, int((_utc(attempt.expires_at) - now).total_seconds()))
    rem_sec = max(0, int((_utc(attempt.section_expires_at) - now).total_seconds()))
    return {
        "attempt_id": attempt.id,
        "paper_id": attempt.paper_id,
        "status": attempt.status,
        "server_now": now.isoformat(),
        "started_at": _utc(attempt.started_at).isoformat(),
        "expires_at": _utc(attempt.expires_at).isoformat(),
        "remaining_exam_sec": rem_exam if attempt.status == "in_progress" else 0,
        "current_section_idx": attempt.current_section_idx,
        "active_section_id": active_sec["id"],
        "section_expires_at": _utc(attempt.section_expires_at).isoformat(),
        "remaining_section_sec": rem_sec if attempt.status == "in_progress" else 0,
        "sectional_timer_enforced": bool(cfg.get("sectional_timer_enforced", True)),
        "locked_sections": locked,
        "sections": sections,
        "responses": resp_map,
        "questions": q_payload,
    }

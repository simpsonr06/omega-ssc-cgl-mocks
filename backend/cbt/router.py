"""FastAPI routes for Server-Authoritative CBT Execution, Persistence & Results."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.cbt.service import (
    finalize_attempt,
    load_paper_and_config,
    serialize_attempt_state,
    start_or_resume_attempt,
    sync_attempt_timers,
)
from backend.core.database import get_db
from backend.core.models import (
    AttemptResponse,
    AttemptResult,
    ExamAttempt,
    ExamConfigVersion,
    ExamPaperQuestion,
    User,
)
from backend.core.security import get_current_user

router = APIRouter(prefix="/api/v1/cbt", tags=["cbt"])


class StartAttemptReq(BaseModel):
    paper_id: str


class SaveResponseReq(BaseModel):
    selected_option: Literal["A", "B", "C", "D"] | None = None
    is_marked_for_review: bool = False
    time_spent_delta_sec: float = Field(default=0.0, ge=0.0, le=3600.0)


def _get_owned_attempt(db: Session, attempt_id: str, user: User) -> tuple[ExamAttempt, dict[str, Any]]:
    attempt = db.get(ExamAttempt, attempt_id)
    if not attempt or attempt.user_id != user.id or attempt.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Attempt not found")
    cfg_row = db.get(ExamConfigVersion, attempt.config_id)
    return attempt, json.loads(cfg_row.config_json)


@router.post("/attempts/start")
def start_attempt(
    req: StartAttemptReq,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    attempt, cfg = start_or_resume_attempt(db, req.paper_id, user)
    return serialize_attempt_state(db, attempt, cfg)


@router.get("/attempts/history")
def attempt_history(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    rows = (
        db.query(ExamAttempt)
        .filter(ExamAttempt.user_id == user.id, ExamAttempt.tenant_id == user.tenant_id)
        .order_by(ExamAttempt.started_at.desc())
        .all()
    )
    out = []
    for a in rows:
        res = db.query(AttemptResult).filter(AttemptResult.attempt_id == a.id).first()
        out.append({
            "attempt_id": a.id,
            "paper_id": a.paper_id,
            "status": a.status,
            "started_at": a.started_at.isoformat(),
            "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            "total_score": res.total_score if res else None,
            "max_score": res.max_score if res else None,
        })
    return out


@router.get("/attempts/{attempt_id}/state")
def get_attempt_state(
    attempt_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    attempt, cfg = _get_owned_attempt(db, attempt_id, user)
    return serialize_attempt_state(db, attempt, cfg)


@router.put("/attempts/{attempt_id}/responses/{qno}")
def save_response(
    attempt_id: str,
    qno: int,
    req: SaveResponseReq,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    attempt, cfg = _get_owned_attempt(db, attempt_id, user)
    sync_attempt_timers(db, attempt, cfg)
    if attempt.status != "in_progress":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Attempt already submitted")

    q = (
        db.query(ExamPaperQuestion)
        .filter(ExamPaperQuestion.paper_id == attempt.paper_id, ExamPaperQuestion.qno == qno)
        .first()
    )
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")

    locked = json.loads(attempt.locked_sections_json or "[]")
    active_sec = cfg["sections"][attempt.current_section_idx]
    if cfg.get("sectional_timer_enforced", True):
        if q.section_id in locked or q.section_id != active_sec["id"]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Section '{q.section_id}' is locked")

    resp = (
        db.query(AttemptResponse)
        .filter(AttemptResponse.attempt_id == attempt.id, AttemptResponse.qno == qno)
        .first()
    )
    now = datetime.now(timezone.utc)
    if not resp:
        resp = AttemptResponse(
            attempt_id=attempt.id,
            qno=qno,
            section_id=q.section_id,
            selected_option=req.selected_option,
            is_marked_for_review=req.is_marked_for_review,
            time_spent_sec=req.time_spent_delta_sec,
            updated_at=now,
        )
        db.add(resp)
    else:
        resp.selected_option = req.selected_option
        resp.is_marked_for_review = req.is_marked_for_review
        resp.time_spent_sec = round(resp.time_spent_sec + req.time_spent_delta_sec, 2)
        resp.updated_at = now
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Concurrent response conflict; retry")
    return {
        "qno": qno,
        "selected_option": resp.selected_option,
        "is_marked_for_review": resp.is_marked_for_review,
        "time_spent_sec": resp.time_spent_sec,
    }


@router.post("/attempts/{attempt_id}/next-section")
def advance_section(
    attempt_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    attempt, cfg = _get_owned_attempt(db, attempt_id, user)
    sync_attempt_timers(db, attempt, cfg)
    if attempt.status != "in_progress":
        raise HTTPException(status_code=409, detail="Attempt already submitted")

    sections = cfg["sections"]
    if attempt.current_section_idx + 1 >= len(sections):
        raise HTTPException(status_code=400, detail="Already on final section; submit exam instead")

    locked = json.loads(attempt.locked_sections_json or "[]")
    cur_sec = sections[attempt.current_section_idx]
    if cur_sec["id"] not in locked:
        locked.append(cur_sec["id"])
    attempt.locked_sections_json = json.dumps(locked)
    attempt.current_section_idx += 1
    now = datetime.now(timezone.utc)
    next_sec = sections[attempt.current_section_idx]
    attempt.section_started_at = now
    exp = attempt.expires_at.replace(tzinfo=timezone.utc) if attempt.expires_at.tzinfo is None else attempt.expires_at
    attempt.section_expires_at = min(exp, now + timedelta(minutes=int(next_sec["duration_minutes"])))
    db.commit()
    db.refresh(attempt)
    return serialize_attempt_state(db, attempt, cfg)


@router.post("/attempts/{attempt_id}/submit")
def submit_attempt(
    attempt_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    attempt, cfg = _get_owned_attempt(db, attempt_id, user)
    sync_attempt_timers(db, attempt, cfg)
    if attempt.status != "in_progress":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Attempt already submitted")

    res = finalize_attempt(db, attempt, cfg, auto=False)
    return {"attempt_id": attempt.id, "status": attempt.status, "total_score": res.total_score, "max_score": res.max_score}


@router.get("/attempts/{attempt_id}/result")
def get_attempt_result(
    attempt_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    attempt, cfg = _get_owned_attempt(db, attempt_id, user)
    sync_attempt_timers(db, attempt, cfg)
    if attempt.status == "in_progress":
        raise HTTPException(status_code=403, detail="Result unavailable until exam is submitted")

    res = db.query(AttemptResult).filter(AttemptResult.attempt_id == attempt.id).first()
    if not res:
        res = finalize_attempt(db, attempt, cfg, auto=True)

    questions = (
        db.query(ExamPaperQuestion)
        .filter(ExamPaperQuestion.paper_id == attempt.paper_id)
        .order_by(ExamPaperQuestion.qno)
        .all()
    )
    resps = {r.qno: r for r in db.query(AttemptResponse).filter(AttemptResponse.attempt_id == attempt.id).all()}

    review = []
    for q in questions:
        r = resps.get(q.qno)
        sel = r.selected_option if r else None
        review.append({
            "qno": q.qno,
            "section_id": q.section_id,
            "topic": q.topic,
            "subtopic": q.subtopic,
            "question_text": q.question_text,
            "options": {"A": q.option_a, "B": q.option_b, "C": q.option_c, "D": q.option_d},
            "selected_option": sel,
            "correct_answer": q.correct_answer,
            "is_correct": sel == q.correct_answer if sel else None,
            "time_spent_sec": r.time_spent_sec if r else 0.0,
            "detailed_explanation": q.detailed_explanation,
        })

    return {
        "attempt_id": attempt.id,
        "paper_id": attempt.paper_id,
        "status": attempt.status,
        "submitted_at": attempt.submitted_at.isoformat() if attempt.submitted_at else None,
        "summary": {
            "total_score": res.total_score,
            "merit_score": res.merit_score,
            "qualifying_score": res.qualifying_score,
            "max_score": res.max_score,
            "correct_count": res.correct_count,
            "wrong_count": res.wrong_count,
            "unattempted_count": res.unattempted_count,
            "negative_marks": res.negative_marks,
            "avg_response_time_sec": res.avg_response_time_sec,
        },
        "section_breakdown": json.loads(res.section_breakdown_json),
        "topic_breakdown": json.loads(res.topic_breakdown_json),
        "subtopic_breakdown": json.loads(res.subtopic_breakdown_json),
        "weakness_diagnosis": json.loads(res.weakness_diagnosis_json),
        "question_review": review,
    }

"""FastAPI routes for Targeted Adaptive Practice & Student Learning Dashboard."""
from __future__ import annotations

import json
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.models import AttemptResult, PracticeSession, StudyPackage, User
from backend.core.security import get_current_user
from backend.practice.service import create_practice_session, serialize_practice_session, submit_practice_session

router = APIRouter(prefix="/api/v1/practice", tags=["practice"])


class StartPracticeReq(BaseModel):
    mode: Literal["topic", "subtopic", "mixed", "retest"] = "topic"
    topic: str | None = None
    subtopic: str | None = None
    source_attempt_id: str | None = None
    study_package_id: str | None = None
    count: int = Field(default=8, ge=3, le=25)


class PracticeAnswerItem(BaseModel):
    qno: int
    selected_option: Literal["A", "B", "C", "D"] | None = None
    time_spent_sec: float = Field(default=0.0, ge=0.0, le=3600.0)


class SubmitPracticeReq(BaseModel):
    answers: list[PracticeAnswerItem]


@router.post("/sessions/start")
def start_practice(
    req: StartPracticeReq,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    sess = create_practice_session(
        db=db,
        user=user,
        mode=req.mode,
        topic=req.topic,
        subtopic=req.subtopic,
        source_attempt_id=req.source_attempt_id,
        study_package_id=req.study_package_id,
        count=req.count,
    )
    return serialize_practice_session(db, sess)


@router.get("/sessions")
def list_practice_sessions(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    rows = (
        db.query(PracticeSession)
        .filter(PracticeSession.user_id == user.id, PracticeSession.tenant_id == user.tenant_id)
        .order_by(PracticeSession.created_at.desc())
        .all()
    )
    return [
        {
            "session_id": s.id,
            "mode": s.mode,
            "topic_filter": s.topic_filter,
            "target_difficulty": s.target_difficulty,
            "status": s.status,
            "total_questions": s.total_questions,
            "correct_count": s.correct_count,
            "accuracy_pct": s.accuracy_pct,
            "baseline_accuracy_pct": s.baseline_accuracy_pct,
            "improvement_delta_pct": s.improvement_delta_pct,
            "created_at": s.created_at.isoformat(),
        }
        for s in rows
    ]


@router.get("/sessions/{session_id}")
def get_practice_session(
    session_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    sess = db.get(PracticeSession, session_id)
    if not sess or sess.user_id != user.id or sess.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Practice session not found")
    return serialize_practice_session(db, sess)


@router.post("/sessions/{session_id}/submit")
def submit_practice(
    session_id: str,
    req: SubmitPracticeReq,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    sess = db.get(PracticeSession, session_id)
    if not sess or sess.user_id != user.id or sess.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Practice session not found")
    ans_map = {a.qno: {"selected_option": a.selected_option, "time_spent_sec": a.time_spent_sec} for a in req.answers}
    sess = submit_practice_session(db, sess, user, ans_map)
    return serialize_practice_session(db, sess)


@router.get("/dashboard")
def learning_dashboard(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    latest_res = (
        db.query(AttemptResult)
        .filter(AttemptResult.user_id == user.id, AttemptResult.tenant_id == user.tenant_id)
        .order_by(AttemptResult.created_at.desc())
        .first()
    )
    weak_topics = json.loads(latest_res.weakness_diagnosis_json) if latest_res else []
    packages = (
        db.query(StudyPackage)
        .filter(StudyPackage.user_id == user.id, StudyPackage.tenant_id == user.tenant_id)
        .order_by(StudyPackage.created_at.desc())
        .all()
    )
    sessions = (
        db.query(PracticeSession)
        .filter(PracticeSession.user_id == user.id, PracticeSession.tenant_id == user.tenant_id)
        .order_by(PracticeSession.created_at.desc())
        .all()
    )
    return {
        "latest_attempt_id": latest_res.attempt_id if latest_res else None,
        "weak_topics": weak_topics,
        "study_packages": [
            {"id": p.id, "topic": p.topic, "version": p.version, "is_completed": p.is_completed, "diagnosis_label": p.diagnosis_label}
            for p in packages
        ],
        "practice_sessions": [
            {
                "session_id": s.id,
                "mode": s.mode,
                "topic_filter": s.topic_filter,
                "status": s.status,
                "accuracy_pct": s.accuracy_pct,
                "baseline_accuracy_pct": s.baseline_accuracy_pct,
                "improvement_delta_pct": s.improvement_delta_pct,
            }
            for s in sessions
        ],
    }


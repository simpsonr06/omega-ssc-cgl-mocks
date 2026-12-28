"""FastAPI routes for versioned exam configs and tenant-scoped exam catalog."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.models import ExamConfigVersion, ExamPaper, User
from backend.core.security import get_current_user

router = APIRouter(prefix="/api/v1/exams", tags=["exams"])


@router.get("/configs")
def list_exam_configs(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    rows = db.query(ExamConfigVersion).filter(ExamConfigVersion.is_active.is_(True)).all()
    return [json.loads(r.config_json) for r in rows]


@router.get("/papers")
def list_exam_papers(
    tier: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    q = db.query(ExamPaper).filter(or_(ExamPaper.tenant_id.is_(None), ExamPaper.tenant_id == user.tenant_id))
    if tier:
        q = q.filter(ExamPaper.tier == tier)
    papers = q.order_by(ExamPaper.tier, ExamPaper.mock_number).all()
    return [
        {
            "id": p.id,
            "config_id": p.config_id,
            "tier": p.tier,
            "paper_code": p.paper_code,
            "mock_number": p.mock_number,
            "title": p.title,
            "total_questions": p.total_questions,
            "total_marks": p.total_marks,
        }
        for p in papers
    ]


@router.get("/papers/{paper_id}/instructions")
def get_paper_instructions(
    paper_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    paper = db.get(ExamPaper, paper_id)
    if not paper or (paper.tenant_id is not None and paper.tenant_id != user.tenant_id):
        raise HTTPException(status_code=404, detail="Exam paper not found")
    cfg_row = db.get(ExamConfigVersion, paper.config_id)
    cfg = json.loads(cfg_row.config_json)
    return {
        "paper": {
            "id": paper.id,
            "title": paper.title,
            "tier": paper.tier,
            "paper_code": paper.paper_code,
            "total_questions": paper.total_questions,
            "total_marks": paper.total_marks,
        },
        "config": cfg,
    }

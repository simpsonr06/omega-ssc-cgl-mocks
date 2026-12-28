"""FastAPI routes for Personalized Study Materials."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.core.database import get_db
from backend.core.models import StudyPackage, User
from backend.core.security import get_current_user, log_audit
from backend.study.service import generate_packages_from_attempt, generate_study_package_for_topic

router = APIRouter(prefix="/api/v1/study", tags=["study"])


class GenerateTopicReq(BaseModel):
    topic: str
    section_id: str = "quantitative_aptitude"
    subtopic: str | None = None


@router.post("/generate-from-attempt/{attempt_id}")
def generate_from_attempt(
    attempt_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    pkgs = generate_packages_from_attempt(db, attempt_id, user)
    return [
        {
            "id": p.id,
            "topic": p.topic,
            "section_id": p.section_id,
            "version": p.version,
            "diagnosis_label": p.diagnosis_label,
            "diagnosis_confidence": p.diagnosis_confidence,
            "is_completed": p.is_completed,
            "created_at": p.created_at.isoformat(),
        }
        for p in pkgs
    ]


@router.post("/generate-topic")
def generate_for_topic(
    req: GenerateTopicReq,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    p = generate_study_package_for_topic(db, user, topic=req.topic, section_id=req.section_id, subtopic=req.subtopic)
    return {"id": p.id, "topic": p.topic, "version": p.version, "pdf_path": p.pdf_path}


@router.get("/packages")
def list_packages(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    rows = (
        db.query(StudyPackage)
        .filter(StudyPackage.user_id == user.id, StudyPackage.tenant_id == user.tenant_id)
        .order_by(StudyPackage.created_at.desc())
        .all()
    )
    return [
        {
            "id": p.id,
            "topic": p.topic,
            "subtopic": p.subtopic,
            "section_id": p.section_id,
            "version": p.version,
            "diagnosis_label": p.diagnosis_label,
            "diagnosis_confidence": p.diagnosis_confidence,
            "is_completed": p.is_completed,
            "created_at": p.created_at.isoformat(),
        }
        for p in rows
    ]


@router.get("/packages/{package_id}")
def get_package(
    package_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    p = db.get(StudyPackage, package_id)
    if not p or p.user_id != user.id or p.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Study package not found")
    return {
        "id": p.id,
        "version": p.version,
        "is_completed": p.is_completed,
        "content": json.loads(p.package_json),
    }


@router.get("/packages/{package_id}/pdf")
def download_package_pdf(
    package_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    p = db.get(StudyPackage, package_id)
    if not p or p.user_id != user.id or p.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Study package not found")
    full_path = settings.engine_root / p.pdf_path
    if not full_path.exists():
        raise HTTPException(status_code=404, detail="PDF file missing")
    return FileResponse(path=str(full_path), media_type="application/pdf", filename=full_path.name)


@router.post("/packages/{package_id}/complete")
def mark_package_complete(
    package_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    p = db.get(StudyPackage, package_id)
    if not p or p.user_id != user.id or p.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Study package not found")
    p.is_completed = True
    p.completed_at = datetime.now(timezone.utc)
    db.commit()
    log_audit(db, user.tenant_id, user.id, "study_package_completed", "study_package", p.id)
    return {"id": p.id, "is_completed": True}


"""FastAPI routes for Intelligent Performance Analytics, Taxonomy & Classification."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.analytics.engine import (
    generate_recommendations_for_attempt,
    get_student_analytics_overview,
    get_teaching_coverage_report,
    section_to_subject,
    sync_learning_resources,
    sync_topic_taxonomy,
)
from backend.core.database import get_db
from backend.core.models import (
    ExamPaperQuestion,
    LearningResource,
    QuestionClassificationOverride,
    StudyRecommendation,
    TopicTaxonomy,
    User,
)
from backend.core.security import get_current_user, log_audit, require_roles

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


class ClassifyQuestionReq(BaseModel):
    paper_id: str
    qno: int = Field(ge=1)
    section_id: str
    subject: str
    topic: str = Field(min_length=2, max_length=120)
    subtopic: str = Field(min_length=2, max_length=120)
    difficulty: str = "moderate"


@router.get("/overview")
def student_analytics_overview(
    exam_id: str | None = Query(default=None),
    subject: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    attempt_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return get_student_analytics_overview(
        db=db,
        user=user,
        exam_id=exam_id or None,
        subject=subject or None,
        date_from=date_from or None,
        date_to=date_to or None,
        attempt_id=attempt_id or None,
    )


@router.get("/taxonomy")
def get_taxonomy(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    sync_topic_taxonomy(db)
    rows = db.query(TopicTaxonomy).filter(TopicTaxonomy.is_active.is_(True)).order_by(TopicTaxonomy.subject, TopicTaxonomy.topic).all()
    return [
        {"id": r.id, "subject": r.subject, "section_id": r.section_id, "topic": r.topic, "subtopic": r.subtopic}
        for r in rows
    ]


@router.get("/resources")
def list_learning_resources(
    topic: str | None = Query(default=None),
    section_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    sync_learning_resources(db)
    q = db.query(LearningResource).filter(LearningResource.is_verified.is_(True))
    if topic:
        q = q.filter(LearningResource.topic.ilike(f"%{topic}%"))
    if section_id:
        q = q.filter(LearningResource.section_id == section_id)
    rows = q.all()
    return [
        {
            "id": r.id,
            "subject": r.subject,
            "section_id": r.section_id,
            "topic": r.topic,
            "subtopic": r.subtopic,
            "title": r.title,
            "resource_type": r.resource_type,
            "concept_explanation": r.concept_explanation,
            "formulas": json.loads(r.formulas_json),
            "worked_examples": json.loads(r.worked_examples_json),
            "common_mistakes": json.loads(r.common_mistakes_json),
            "shortcuts": json.loads(r.shortcuts_json),
            "pdf_path": r.pdf_path,
            "source_ref": r.source_ref,
        }
        for r in rows
    ]


@router.post("/recommendations/{rec_id}/status")
def update_recommendation_status(
    rec_id: str,
    status_val: str = Query(alias="status", pattern="^(recommended|viewed|completed)$"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    rec = db.get(StudyRecommendation, rec_id)
    if not rec or rec.user_id != user.id or rec.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    rec.status = status_val
    db.commit()
    return {"id": rec.id, "status": rec.status}


@router.get("/coverage-report")
def teaching_coverage_report(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    return get_teaching_coverage_report(db)


@router.get("/unclassified")
def list_unclassified_questions(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("institute_admin", "super_admin")),
) -> dict[str, Any]:
    overrides = {
        (ov.paper_id, ov.qno)
        for ov in db.query(QuestionClassificationOverride).all()
    }
    rows = (
        db.query(ExamPaperQuestion)
        .filter((ExamPaperQuestion.topic == "General") | (ExamPaperQuestion.subtopic == "General"))
        .limit(limit * 3)
        .all()
    )
    unclassified_topic_count = db.query(ExamPaperQuestion).filter(ExamPaperQuestion.topic == "General").count()
    unclassified_subtopic_count = db.query(ExamPaperQuestion).filter(ExamPaperQuestion.subtopic == "General").count()
    out = []
    for q in rows:
        if (q.paper_id, q.qno) in overrides:
            continue
        out.append({
            "paper_id": q.paper_id,
            "qno": q.qno,
            "section_id": q.section_id,
            "subject": section_to_subject(q.section_id),
            "topic": q.topic,
            "subtopic": q.subtopic,
            "difficulty": q.difficulty,
            "question_text": q.question_text[:200],
        })
        if len(out) >= limit:
            break
    return {
        "summary": {
            "unclassified_topic_count": unclassified_topic_count,
            "unclassified_subtopic_count": unclassified_subtopic_count,
            "overridden_count": len(overrides),
        },
        "items": out,
    }


@router.post("/classify-question")
def classify_question(
    req: ClassifyQuestionReq,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("institute_admin", "super_admin")),
) -> dict[str, Any]:
    pq = (
        db.query(ExamPaperQuestion)
        .filter(ExamPaperQuestion.paper_id == req.paper_id, ExamPaperQuestion.qno == req.qno)
        .first()
    )
    if not pq:
        raise HTTPException(status_code=404, detail="Question not found")
    ov = (
        db.query(QuestionClassificationOverride)
        .filter(QuestionClassificationOverride.paper_id == req.paper_id, QuestionClassificationOverride.qno == req.qno)
        .first()
    )
    if not ov:
        ov = QuestionClassificationOverride(
            paper_id=req.paper_id,
            qno=req.qno,
            section_id=req.section_id,
            subject=req.subject,
            topic=req.topic,
            subtopic=req.subtopic,
            difficulty=req.difficulty,
            classified_by_user_id=user.id,
        )
        db.add(ov)
    else:
        ov.subject = req.subject
        ov.topic = req.topic
        ov.subtopic = req.subtopic
        ov.difficulty = req.difficulty
        ov.classified_by_user_id = user.id
    db.commit()
    log_audit(db, user.tenant_id, user.id, "question_classified", "exam_question", f"{req.paper_id}:{req.qno}", {"topic": req.topic, "subtopic": req.subtopic})
    return {"paper_id": req.paper_id, "qno": req.qno, "topic": req.topic, "subtopic": req.subtopic, "status": "classified"}


"""Idempotent background tasks for Batch Report PDFs with retry & failure tracking."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.core.database import SessionLocal
from backend.core.models import (
    AttemptResult,
    BackgroundJob,
    Batch,
    BatchMembership,
    PracticeSession,
    StudentTopicMastery,
    StudyPackage,
    User,
    WeaknessRecord,
)
from backend.worker.celery_app import celery_app
from engine.publishing.omega_publisher import OMEGA_THEMES, _fmt, _register_fonts


def compute_batch_performance(db: Session, batch: Batch) -> dict[str, Any]:
    members = db.query(BatchMembership).filter(BatchMembership.batch_id == batch.id, BatchMembership.tenant_id == batch.tenant_id).all()
    student_ids = [m.user_id for m in members]
    students = {u.id: u for u in db.query(User).filter(User.id.in_(student_ids)).all()} if student_ids else {}
    results = (
        db.query(AttemptResult)
        .filter(AttemptResult.user_id.in_(student_ids), AttemptResult.tenant_id == batch.tenant_id)
        .order_by(AttemptResult.created_at.desc())
        .all()
    ) if student_ids else []

    student_rows = []
    topic_agg: dict[str, list[float]] = {}
    mastery_all = (
        db.query(StudentTopicMastery)
        .filter(
            StudentTopicMastery.user_id.in_(student_ids),
            StudentTopicMastery.tenant_id == batch.tenant_id,
            StudentTopicMastery.subtopic == "__all__",
        )
        .all()
    ) if student_ids else []
    pkgs_all = (
        db.query(StudyPackage)
        .filter(StudyPackage.user_id.in_(student_ids), StudyPackage.tenant_id == batch.tenant_id)
        .all()
    ) if student_ids else []
    prac_all = (
        db.query(PracticeSession)
        .filter(
            PracticeSession.user_id.in_(student_ids),
            PracticeSession.tenant_id == batch.tenant_id,
            PracticeSession.status == "submitted",
        )
        .all()
    ) if student_ids else []
    weak_all = (
        db.query(WeaknessRecord)
        .filter(
            WeaknessRecord.user_id.in_(student_ids),
            WeaknessRecord.tenant_id == batch.tenant_id,
            WeaknessRecord.status == "active",
        )
        .all()
    ) if student_ids else []

    for uid in student_ids:
        u = students.get(uid)
        u_res = [r for r in results if r.user_id == uid]
        latest = u_res[0] if u_res else None
        prev = u_res[1] if len(u_res) >= 2 else None
        score_delta = round(latest.total_score - prev.total_score, 2) if (latest and prev) else None
        u_mast = [m for m in mastery_all if m.user_id == uid]
        u_pkgs = [p for p in pkgs_all if p.user_id == uid]
        u_prac = [p for p in prac_all if p.user_id == uid]
        student_rows.append({
            "user_id": uid,
            "full_name": u.full_name if u else f"User {uid}",
            "attempts_count": len(u_res),
            "latest_score": latest.total_score if latest else None,
            "latest_max": latest.max_score if latest else None,
            "score_delta": score_delta,
            "study_packages_total": len(u_pkgs),
            "study_packages_completed": sum(1 for p in u_pkgs if p.is_completed),
            "practice_sessions_count": len(u_prac),
            "mastered_topics": sum(1 for m in u_mast if m.mastery_status in ("proficient", "mastered")),
            "weak_topics": sum(1 for m in u_mast if m.mastery_status == "weak"),
        })
        if latest:
            for tb in json.loads(latest.topic_breakdown_json):
                topic_agg.setdefault(tb["topic"], []).append(float(tb["accuracy_pct"]))

    weak_freq: dict[str, set[int]] = {}
    for w in weak_all:
        weak_freq.setdefault(w.topic, set()).add(w.user_id)
    common_weak = sorted(
        [{"topic": t, "affected_students": len(uids)} for t, uids in weak_freq.items()],
        key=lambda x: -x["affected_students"],
    )

    weak_summary = sorted(
        [{"topic": t, "avg_accuracy_pct": round(sum(v) / len(v), 1), "samples": len(v)} for t, v in topic_agg.items()],
        key=lambda x: x["avg_accuracy_pct"],
    )
    return {
        "batch_id": batch.id,
        "batch_name": batch.name,
        "enrolled_students": len(student_ids),
        "total_completed_attempts": len(results),
        "students": student_rows,
        "topic_summary": weak_summary[:10],
        "common_weak_topics": common_weak[:10],
    }


def render_batch_report_pdf(perf: dict[str, Any], out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    f_reg, f_bold = _register_fonts()
    pal = OMEGA_THEMES["omega_navy_bronze"]
    st_h1 = ParagraphStyle("br_h1", fontName=f_bold, fontSize=15, textColor=pal["primary"], spaceAfter=8)
    st_b = ParagraphStyle("br_b", fontName=f_reg, fontSize=9.2, textColor=pal["ink"], spaceAfter=4)

    doc = SimpleDocTemplate(str(out_path), pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    story: list[Any] = [
        Paragraph(f"OMEGA SRI V3 · INSTITUTE BATCH PERFORMANCE REPORT", st_h1),
        Paragraph(f"Batch: <b>{_fmt(perf['batch_name'])}</b> | Enrolled: {perf['enrolled_students']} | Completed Attempts: {perf['total_completed_attempts']}", st_b),
        Spacer(1, 8),
    ]
    rows = [["Student", "Attempts", "Latest Score"]]
    for s in perf["students"]:
        sc = f"{s['latest_score']} / {s['latest_max']}" if s["latest_score"] is not None else "Not Attempted"
        rows.append([s["full_name"], str(s["attempts_count"]), sc])
    tbl = Table(rows, colWidths=[90 * mm, 35 * mm, 50 * mm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), pal["primary"]),
        ("TEXTCOLOR", (0, 0), (-1, 0), "#FFFFFF"),
        ("FONTNAME", (0, 0), (-1, 0), f_bold),
        ("FONTNAME", (0, 1), (-1, -1), f_reg),
        ("GRID", (0, 0), (-1, -1), 0.5, pal["border"]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(tbl)
    doc.build(story)
    return out_path


@celery_app.task(bind=True, max_retries=3)
def generate_batch_report_task(self, job_id: str) -> str:
    db = SessionLocal()
    try:
        job = db.get(BackgroundJob, job_id)
        if not job:
            return "missing"
        if job.status == "completed" and job.artifact_path:
            return job.artifact_path
        job.status = "running"
        job.updated_at = datetime.now(timezone.utc)
        db.commit()

        batch_id = job.job_key.split("::")[-1]
        batch = db.get(Batch, batch_id)
        if not batch or batch.tenant_id != job.tenant_id:
            raise ValueError("Batch not found for tenant")

        perf = compute_batch_performance(db, batch)
        out_path = settings.engine_root / "output" / "v3_batch_reports" / f"tenant_{job.tenant_id}" / f"BATCH_REPORT_{batch.id}.pdf"
        render_batch_report_pdf(perf, out_path)

        job.status = "completed"
        job.artifact_path = str(out_path.relative_to(settings.engine_root))
        job.updated_at = datetime.now(timezone.utc)
        db.commit()
        return job.artifact_path
    except Exception as exc:
        job = db.get(BackgroundJob, job_id)
        if job:
            job.retries += 1
            job.status = "failed"
            job.error_message = str(exc)[:300]
            job.updated_at = datetime.now(timezone.utc)
            db.commit()
        raise
    finally:
        db.close()


def enqueue_batch_report_job(db: Session, tenant_id: int, user_id: int, batch_id: str) -> BackgroundJob:
    job_key = f"batch_report::{tenant_id}::{batch_id}"
    existing = db.query(BackgroundJob).filter(BackgroundJob.job_key == job_key).first()
    if existing and existing.status in ("pending", "running", "completed"):
        return existing

    if existing:
        existing.status = "pending"
        existing.error_message = None
        existing.updated_at = datetime.now(timezone.utc)
        db.commit()
        job = existing
    else:
        job = BackgroundJob(
            id=uuid.uuid4().hex[:16],
            job_key=job_key,
            tenant_id=tenant_id,
            user_id=user_id,
            task_name="generate_batch_report_task",
            status="pending",
        )
        db.add(job)
        db.commit()
        db.refresh(job)

    generate_batch_report_task.delay(job.id)
    db.refresh(job)
    return job

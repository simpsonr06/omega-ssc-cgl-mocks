"""Multi-tenant Institute, Faculty, Batch, Assignment & Reporting API routes."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.core.database import get_db
from backend.core.models import (
    AttemptResult,
    BackgroundJob,
    Batch,
    BatchAssignment,
    BatchMembership,
    Tenant,
    TenantSubscription,
    User,
)
from backend.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    log_audit,
    require_roles,
)
from backend.worker.tasks import compute_batch_performance, enqueue_batch_report_job, render_batch_report_pdf

router = APIRouter(prefix="/api/v1/portal", tags=["portal"])


class OnboardInstituteReq(BaseModel):
    institute_name: str = Field(min_length=2, max_length=160)
    slug: str = Field(min_length=3, max_length=80)
    admin_email: str
    admin_name: str
    admin_password: str = Field(min_length=6)


class CreatePortalUserReq(BaseModel):
    email: str
    full_name: str
    password: str = Field(min_length=6)
    role: Literal["faculty", "student"]


class CreateBatchReq(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    code: str = Field(min_length=2, max_length=48)
    faculty_user_id: int | None = None


class UpdateBatchReq(BaseModel):
    name: str | None = None
    is_archived: bool | None = None


class EnrollStudentsReq(BaseModel):
    student_ids: list[int]


class CreateAssignmentReq(BaseModel):
    assignment_type: Literal["exam", "study_topic"] = "exam"
    paper_id: str | None = None
    study_topic: str | None = None
    due_at: datetime | None = None


@router.post("/institutes/onboard", status_code=status.HTTP_201_CREATED)
def onboard_institute(req: OnboardInstituteReq, db: Session = Depends(get_db)) -> dict[str, Any]:
    slug = req.slug.lower().strip()
    if db.query(Tenant).filter(Tenant.slug == slug).first():
        raise HTTPException(status_code=409, detail="Institute slug already exists")
    if db.query(User).filter(User.email == req.admin_email.lower().strip()).first():
        raise HTTPException(status_code=409, detail="Email already registered")

    tenant = Tenant(name=req.institute_name.strip(), slug=slug, plan="institute_pro", is_active=True)
    db.add(tenant)
    db.commit()
    db.refresh(tenant)

    sub = TenantSubscription(tenant_id=tenant.id, plan_name="institute_pro", max_students=500, max_batches=25, is_active=True)
    db.add(sub)
    admin = User(
        tenant_id=tenant.id,
        email=req.admin_email.lower().strip(),
        full_name=req.admin_name.strip(),
        password_hash=hash_password(req.admin_password),
        role="institute_admin",
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    log_audit(db, tenant.id, admin.id, "institute_onboarded", "tenant", str(tenant.id), {"slug": slug})
    return {
        "access_token": create_access_token(admin),
        "tenant": {"id": tenant.id, "name": tenant.name, "slug": tenant.slug},
        "user": {"id": admin.id, "email": admin.email, "full_name": admin.full_name, "role": admin.role, "tenant_id": tenant.id},
    }


@router.get("/dashboard")
def institute_dashboard(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("institute_admin", "faculty")),
) -> dict[str, Any]:
    tid = user.tenant_id
    students_cnt = db.query(User).filter(User.tenant_id == tid, User.role == "student").count()
    faculty_cnt = db.query(User).filter(User.tenant_id == tid, User.role == "faculty").count()
    batches_cnt = db.query(Batch).filter(Batch.tenant_id == tid, Batch.is_archived.is_(False)).count()
    attempts_cnt = db.query(AttemptResult).filter(AttemptResult.tenant_id == tid).count()
    return {
        "tenant_id": tid,
        "students_count": students_cnt,
        "faculty_count": faculty_cnt,
        "active_batches_count": batches_cnt,
        "completed_attempts_count": attempts_cnt,
    }


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_portal_user(
    req: CreatePortalUserReq,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("institute_admin")),
) -> dict[str, Any]:
    if db.query(User).filter(User.email == req.email.lower().strip()).first():
        raise HTTPException(status_code=409, detail="Email already exists")
    if req.role == "student":
        sub = db.query(TenantSubscription).filter(TenantSubscription.tenant_id == admin.tenant_id).first()
        cur_cnt = db.query(User).filter(User.tenant_id == admin.tenant_id, User.role == "student").count()
        if sub and cur_cnt >= sub.max_students:
            raise HTTPException(status_code=403, detail="Student seat limit reached for subscription")

    u = User(
        tenant_id=admin.tenant_id,
        email=req.email.lower().strip(),
        full_name=req.full_name.strip(),
        password_hash=hash_password(req.password),
        role=req.role,
        is_active=True,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    log_audit(db, admin.tenant_id, admin.id, "portal_user_created", "user", str(u.id), {"role": u.role})
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "tenant_id": u.tenant_id}


@router.get("/users")
def list_portal_users(
    role: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("institute_admin", "faculty")),
) -> list[dict[str, Any]]:
    q = db.query(User).filter(User.tenant_id == user.tenant_id)
    if role:
        q = q.filter(User.role == role)
    return [{"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "is_active": u.is_active} for u in q.all()]


@router.post("/batches", status_code=status.HTTP_201_CREATED)
def create_batch(
    req: CreateBatchReq,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("institute_admin", "faculty")),
) -> dict[str, Any]:
    sub = db.query(TenantSubscription).filter(TenantSubscription.tenant_id == user.tenant_id).first()
    cur_cnt = db.query(Batch).filter(Batch.tenant_id == user.tenant_id, Batch.is_archived.is_(False)).count()
    if sub and cur_cnt >= sub.max_batches:
        raise HTTPException(status_code=403, detail="Batch limit reached for subscription")

    if req.faculty_user_id is not None:
        fac = db.get(User, req.faculty_user_id)
        if not fac or fac.tenant_id != user.tenant_id or fac.role not in ("faculty", "institute_admin"):
            raise HTTPException(status_code=400, detail="Invalid faculty user for this institute")

    b = Batch(
        id=uuid.uuid4().hex[:16],
        tenant_id=user.tenant_id,
        name=req.name.strip(),
        code=req.code.strip().upper(),
        faculty_user_id=req.faculty_user_id or (user.id if user.role == "faculty" else None),
    )
    db.add(b)
    db.commit()
    db.refresh(b)
    log_audit(db, user.tenant_id, user.id, "batch_created", "batch", b.id, {"code": b.code})
    return {"id": b.id, "name": b.name, "code": b.code, "is_archived": b.is_archived}


@router.get("/batches")
def list_batches(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("institute_admin", "faculty")),
) -> list[dict[str, Any]]:
    rows = db.query(Batch).filter(Batch.tenant_id == user.tenant_id).order_by(Batch.created_at.desc()).all()
    return [{"id": b.id, "name": b.name, "code": b.code, "is_archived": b.is_archived, "faculty_user_id": b.faculty_user_id} for b in rows]


@router.patch("/batches/{batch_id}")
def update_batch(
    batch_id: str,
    req: UpdateBatchReq,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("institute_admin", "faculty")),
) -> dict[str, Any]:
    b = db.get(Batch, batch_id)
    if not b or b.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Batch not found")
    if req.name is not None:
        b.name = req.name.strip()
    if req.is_archived is not None:
        b.is_archived = req.is_archived
    db.commit()
    return {"id": b.id, "name": b.name, "is_archived": b.is_archived}


@router.post("/batches/{batch_id}/enroll")
def enroll_students(
    batch_id: str,
    req: EnrollStudentsReq,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("institute_admin", "faculty")),
) -> dict[str, Any]:
    b = db.get(Batch, batch_id)
    if not b or b.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Batch not found")

    enrolled = 0
    already = 0
    for sid in req.student_ids:
        stud = db.get(User, sid)
        if not stud or stud.tenant_id != user.tenant_id or stud.role != "student":
            raise HTTPException(status_code=400, detail=f"Student {sid} does not belong to this institute")
        db.add(BatchMembership(tenant_id=user.tenant_id, batch_id=batch_id, user_id=sid))
        try:
            db.commit()
            enrolled += 1
        except IntegrityError:
            db.rollback()
            already += 1
    log_audit(db, user.tenant_id, user.id, "batch_students_enrolled", "batch", batch_id, {"enrolled": enrolled, "already": already})
    return {"batch_id": batch_id, "enrolled": enrolled, "already_enrolled": already}


@router.post("/batches/{batch_id}/assignments", status_code=status.HTTP_201_CREATED)
def create_assignment(
    batch_id: str,
    req: CreateAssignmentReq,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("institute_admin", "faculty")),
) -> dict[str, Any]:
    b = db.get(Batch, batch_id)
    if not b or b.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Batch not found")
    a = BatchAssignment(
        id=uuid.uuid4().hex[:16],
        tenant_id=user.tenant_id,
        batch_id=batch_id,
        assigned_by_user_id=user.id,
        assignment_type=req.assignment_type,
        paper_id=req.paper_id,
        study_topic=req.study_topic,
        due_at=req.due_at,
    )
    db.add(a)
    db.commit()
    db.refresh(a)
    log_audit(db, user.tenant_id, user.id, "batch_assignment_created", "batch_assignment", a.id, {"paper_id": req.paper_id})
    return {"id": a.id, "batch_id": a.batch_id, "assignment_type": a.assignment_type, "paper_id": a.paper_id, "study_topic": a.study_topic}


@router.get("/student/assignments")
def student_assignments(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    mems = db.query(BatchMembership).filter(BatchMembership.user_id == user.id, BatchMembership.tenant_id == user.tenant_id).all()
    batch_ids = [m.batch_id for m in mems]
    if not batch_ids:
        return []
    rows = db.query(BatchAssignment).filter(BatchAssignment.batch_id.in_(batch_ids), BatchAssignment.tenant_id == user.tenant_id).all()
    return [
        {
            "id": a.id,
            "batch_id": a.batch_id,
            "assignment_type": a.assignment_type,
            "paper_id": a.paper_id,
            "study_topic": a.study_topic,
            "due_at": a.due_at.isoformat() if a.due_at else None,
        }
        for a in rows
    ]


@router.get("/batches/{batch_id}/performance")
def batch_performance(
    batch_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("institute_admin", "faculty")),
) -> dict[str, Any]:
    b = db.get(Batch, batch_id)
    if not b or b.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Batch not found")
    return compute_batch_performance(db, b)


@router.get("/batches/{batch_id}/report.pdf")
def batch_report_pdf(
    batch_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("institute_admin", "faculty")),
):
    b = db.get(Batch, batch_id)
    if not b or b.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Batch not found")
    perf = compute_batch_performance(db, b)
    out_path = settings.engine_root / "output" / "v3_batch_reports" / f"tenant_{user.tenant_id}" / f"BATCH_REPORT_{b.id}.pdf"
    render_batch_report_pdf(perf, out_path)
    return FileResponse(path=str(out_path), media_type="application/pdf", filename=out_path.name)


@router.post("/batches/{batch_id}/report-async")
def trigger_batch_report_async(
    batch_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("institute_admin", "faculty")),
) -> dict[str, Any]:
    b = db.get(Batch, batch_id)
    if not b or b.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Batch not found")
    job = enqueue_batch_report_job(db, user.tenant_id, user.id, batch_id)
    return {"job_id": job.id, "job_key": job.job_key, "status": job.status, "artifact_path": job.artifact_path}


@router.get("/jobs/{job_id}")
def get_job_status(
    job_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("institute_admin", "faculty")),
) -> dict[str, Any]:
    job = db.get(BackgroundJob, job_id)
    if not job or job.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"job_id": job.id, "status": job.status, "retries": job.retries, "artifact_path": job.artifact_path, "error": job.error_message}

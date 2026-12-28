"""Super-Admin platform administration, subscriptions, and audit log endpoints."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.models import AttemptResult, AuditLog, StudyPackage, Tenant, TenantSubscription, User
from backend.core.security import log_audit, require_roles

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


class UpdateSubReq(BaseModel):
    plan_name: str | None = None
    max_students: int | None = None
    max_batches: int | None = None
    is_active: bool | None = None


@router.get("/overview")
def platform_overview(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("super_admin")),
) -> dict[str, Any]:
    return {
        "tenants_count": db.query(Tenant).count(),
        "users_count": db.query(User).count(),
        "completed_cbt_attempts": db.query(AttemptResult).count(),
        "study_packages_generated": db.query(StudyPackage).count(),
    }


@router.get("/tenants")
def list_tenants(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("super_admin")),
) -> list[dict[str, Any]]:
    tenants = db.query(Tenant).all()
    out = []
    for t in tenants:
        sub = db.query(TenantSubscription).filter(TenantSubscription.tenant_id == t.id).first()
        out.append({
            "id": t.id,
            "name": t.name,
            "slug": t.slug,
            "plan": t.plan,
            "is_active": t.is_active,
            "max_students": sub.max_students if sub else None,
            "max_batches": sub.max_batches if sub else None,
        })
    return out


@router.patch("/tenants/{tenant_id}/subscription")
def update_subscription(
    tenant_id: int,
    req: UpdateSubReq,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("super_admin")),
) -> dict[str, Any]:
    t = db.get(Tenant, tenant_id)
    if not t:
        raise HTTPException(status_code=404, detail="Tenant not found")
    sub = db.query(TenantSubscription).filter(TenantSubscription.tenant_id == tenant_id).first()
    if not sub:
        sub = TenantSubscription(tenant_id=tenant_id)
        db.add(sub)
    if req.plan_name is not None:
        sub.plan_name = req.plan_name
        t.plan = req.plan_name
    if req.max_students is not None:
        sub.max_students = req.max_students
    if req.max_batches is not None:
        sub.max_batches = req.max_batches
    if req.is_active is not None:
        sub.is_active = req.is_active
        t.is_active = req.is_active
    sub.updated_at = datetime.now(timezone.utc)
    db.commit()
    log_audit(db, tenant_id, admin.id, "subscription_updated", "tenant", str(tenant_id), {"plan": sub.plan_name})
    return {"tenant_id": tenant_id, "plan_name": sub.plan_name, "max_students": sub.max_students, "max_batches": sub.max_batches, "is_active": sub.is_active}


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = 50,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("super_admin")),
) -> list[dict[str, Any]]:
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 200)).all()
    return [
        {"id": r.id, "tenant_id": r.tenant_id, "user_id": r.user_id, "action": r.action, "resource_type": r.resource_type, "resource_id": r.resource_id, "created_at": r.created_at.isoformat()}
        for r in rows
    ]

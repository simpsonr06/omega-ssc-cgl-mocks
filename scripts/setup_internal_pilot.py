"""Idempotent Internal Pilot Institute & Cohort Setup (1 Admin, 1 Faculty, 5 Students, 1 Batch)."""
from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parents[1]
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from backend.core.database import SessionLocal
from backend.core.models import (
    Batch,
    BatchAssignment,
    BatchMembership,
    Tenant,
    TenantSubscription,
    User,
)
from backend.core.security import hash_password, log_audit

PILOT_SLUG = "omega-internal-pilot-01"
PILOT_NAME = "OMEGA SRI Internal Pilot Institute"
BATCH_CODE = "PILOT-CGL26"
BATCH_NAME = "SSC CGL 2026 Internal Pilot Cohort"
ASSIGNED_PAPER_ID = "tier1_s1_mock_01"


def setup_internal_pilot(default_password: str) -> dict:
    if len(default_password) < 10:
        raise ValueError("OMEGA_PILOT_DEFAULT_PASSWORD must be at least 10 characters.")

    db = SessionLocal()
    try:
        tenant = db.query(Tenant).filter(Tenant.slug == PILOT_SLUG).first()
        if not tenant:
            tenant = Tenant(name=PILOT_NAME, slug=PILOT_SLUG, plan="internal_pilot", is_active=True)
            db.add(tenant)
            db.commit()
            db.refresh(tenant)

        sub = db.query(TenantSubscription).filter(TenantSubscription.tenant_id == tenant.id).first()
        if not sub:
            sub = TenantSubscription(
                tenant_id=tenant.id, plan_name="internal_pilot", max_students=50, max_batches=5, is_active=True
            )
            db.add(sub)
            db.commit()

        def ensure_user(email: str, full_name: str, role: str) -> User:
            u = db.query(User).filter(User.email == email).first()
            if u:
                if u.tenant_id != tenant.id or u.role != role:
                    raise RuntimeError(f"User {email} exists with mismatched tenant/role.")
                return u
            u = User(
                tenant_id=tenant.id,
                email=email,
                full_name=full_name,
                password_hash=hash_password(default_password),
                role=role,
                is_active=True,
            )
            db.add(u)
            db.commit()
            db.refresh(u)
            return u

        admin = ensure_user("pilot.admin@omega-internal.local", "Pilot Institute Admin", "institute_admin")
        faculty = ensure_user("pilot.faculty@omega-internal.local", "Pilot Faculty Lead", "faculty")
        students = [
            ensure_user(f"pilot.student0{i}@omega-internal.local", f"Pilot Student 0{i}", "student")
            for i in range(1, 6)
        ]

        batch = db.query(Batch).filter(Batch.tenant_id == tenant.id, Batch.code == BATCH_CODE).first()
        if not batch:
            batch = Batch(
                id=uuid.uuid4().hex[:16],
                tenant_id=tenant.id,
                name=BATCH_NAME,
                code=BATCH_CODE,
                faculty_user_id=faculty.id,
                is_archived=False,
            )
            db.add(batch)
            db.commit()
            db.refresh(batch)

        enrolled_new = 0
        for st in students:
            exists = (
                db.query(BatchMembership)
                .filter(BatchMembership.batch_id == batch.id, BatchMembership.user_id == st.id)
                .first()
            )
            if not exists:
                db.add(BatchMembership(tenant_id=tenant.id, batch_id=batch.id, user_id=st.id))
                enrolled_new += 1
        db.commit()

        asgn = (
            db.query(BatchAssignment)
            .filter(BatchAssignment.batch_id == batch.id, BatchAssignment.paper_id == ASSIGNED_PAPER_ID)
            .first()
        )
        if not asgn:
            asgn = BatchAssignment(
                id=uuid.uuid4().hex[:16],
                tenant_id=tenant.id,
                batch_id=batch.id,
                assigned_by_user_id=faculty.id,
                assignment_type="exam",
                paper_id=ASSIGNED_PAPER_ID,
            )
            db.add(asgn)
            db.commit()

        log_audit(
            db,
            tenant.id,
            admin.id,
            "internal_pilot_setup_verified",
            "tenant",
            str(tenant.id),
            {"batch_id": batch.id, "students": len(students), "newly_enrolled": enrolled_new},
        )
        return {
            "status": "ok",
            "tenant_id": tenant.id,
            "tenant_slug": tenant.slug,
            "batch_id": batch.id,
            "batch_code": batch.code,
            "assigned_paper_id": ASSIGNED_PAPER_ID,
            "accounts": {
                "institute_admin": admin.email,
                "faculty": faculty.email,
                "students": [s.email for s in students],
            },
        }
    finally:
        db.close()


if __name__ == "__main__":
    pw = os.environ.get("OMEGA_PILOT_DEFAULT_PASSWORD", "")
    res = setup_internal_pilot(pw)
    print(json.dumps(res, indent=2))


"""One-time, non-hardcoded Super Admin bootstrap CLI for OMEGA SRI V3."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parents[2]
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from backend.core.database import SessionLocal, init_db
from backend.core.models import User
from backend.core.security import hash_password, log_audit
from backend.exams.loader import ensure_default_tenant


def validate_strong_password(password: str) -> None:
    if (
        len(password) < 12
        or not re.search(r"[A-Z]", password)
        or not re.search(r"[a-z]", password)
        or not re.search(r"[0-9]", password)
    ):
        raise ValueError("Super Admin password must be >= 12 chars with uppercase, lowercase, and digit.")


def bootstrap_super_admin(
    email: str | None = None,
    full_name: str | None = None,
    password: str | None = None,
    db=None,
) -> dict:
    em = (email or os.environ.get("OMEGA_SUPERADMIN_EMAIL", "")).strip().lower()
    fn = (full_name or os.environ.get("OMEGA_SUPERADMIN_NAME", "OMEGA Super Admin")).strip()
    pw = password or os.environ.get("OMEGA_SUPERADMIN_PASSWORD", "")

    if not em or "@" not in em:
        raise ValueError("Valid OMEGA_SUPERADMIN_EMAIL is required.")
    validate_strong_password(pw)

    own_db = db is None
    if own_db:
        init_db()
        db = SessionLocal()
    try:
        existing_sa = db.query(User).filter(User.role == "super_admin").first()
        if existing_sa:
            raise RuntimeError("super_admin already exists; repeated bootstrap is blocked.")
        if db.query(User).filter(User.email == em).first():
            raise RuntimeError(f"Email '{em}' is already registered.")

        tenant = ensure_default_tenant(db)
        user = User(
            tenant_id=tenant.id,
            email=em,
            full_name=fn,
            password_hash=hash_password(pw),
            role="super_admin",
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        log_audit(db, tenant.id, user.id, "super_admin_bootstrapped", "user", str(user.id), {"email": em})
        return {"status": "ok", "user_id": user.id, "email": user.email, "role": user.role}
    finally:
        if own_db:
            db.close()


if __name__ == "__main__":
    try:
        res = bootstrap_super_admin()
        print(json.dumps(res))
    except Exception as exc:
        print(json.dumps({"status": "error", "detail": str(exc)}), file=sys.stderr)
        sys.exit(1)


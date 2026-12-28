"""Authentication & registration routes (B2C + B2B tenant-scoped)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.models import Tenant, User
from backend.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    log_audit,
    verify_password,
)
from backend.exams.loader import ensure_default_tenant

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class RegisterReq(BaseModel):
    email: str = Field(min_length=4, max_length=180)
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6, max_length=128)
    tenant_slug: str | None = None


class LoginReq(BaseModel):
    email: str
    password: str


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(req: RegisterReq, db: Session = Depends(get_db)) -> dict:
    if db.query(User).filter(User.email == req.email.lower().strip()).first():
        raise HTTPException(status_code=409, detail="Email already registered")
    if req.tenant_slug:
        tenant = db.query(Tenant).filter(Tenant.slug == req.tenant_slug.strip()).first()
        if not tenant:
            tenant = Tenant(name=req.tenant_slug.strip(), slug=req.tenant_slug.strip(), plan="b2b", is_active=True)
            db.add(tenant)
            db.commit()
            db.refresh(tenant)
    else:
        tenant = ensure_default_tenant(db)

    user = User(
        tenant_id=tenant.id,
        email=req.email.lower().strip(),
        full_name=req.full_name.strip(),
        password_hash=hash_password(req.password),
        role="student",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    log_audit(db, tenant.id, user.id, "user_registered", "user", str(user.id), {"email": user.email})
    token = create_access_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role, "tenant_id": user.tenant_id},
    }


@router.post("/login")
def login(req: LoginReq, db: Session = Depends(get_db)) -> dict:
    user = db.query(User).filter(User.email == req.email.lower().strip()).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")
    log_audit(db, user.tenant_id, user.id, "user_login", "user", str(user.id))
    token = create_access_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role, "tenant_id": user.tenant_id},
    }


@router.get("/me")
def me(user: User = Depends(get_current_user)) -> dict:
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role, "tenant_id": user.tenant_id}

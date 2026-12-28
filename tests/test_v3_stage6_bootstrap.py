"""Automated tests for Stage 6 one-time Super Admin bootstrap & RBAC enforcement."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ENGINE_ROOT = Path(__file__).resolve().parents[1]
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from backend.core.bootstrap_admin import bootstrap_super_admin
from backend.core.database import Base


def test_stage6_bootstrap_password_policy_and_one_time_guard(tmp_path):
    db_file = tmp_path / "boot.db"
    eng = create_engine(f"sqlite:///{db_file.as_posix()}", future=True)
    Base.metadata.create_all(bind=eng)
    Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)
    db = Sess()

    # 1. Missing or weak password must fail
    with pytest.raises(ValueError):
        bootstrap_super_admin("sa@omega.test", "Super Admin", "weak123", db=db)

    # 2. Strong password succeeds on first run
    res = bootstrap_super_admin("sa@omega.test", "Super Admin", "StrongPilot#2026", db=db)
    assert res["status"] == "ok" and res["role"] == "super_admin"

    # 3. Repeated bootstrap must be blocked
    with pytest.raises(RuntimeError, match="repeated bootstrap is blocked"):
        bootstrap_super_admin("sa2@omega.test", "Another SA", "StrongPilot#2026", db=db)

    db.close()


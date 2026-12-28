"""Stage 4 Production Readiness, Security, Backup/Restore & Full E2E Pilot Acceptance Tests."""
from __future__ import annotations

import hashlib
import os
import sqlite3
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ENGINE_ROOT = Path(__file__).resolve().parents[1]
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from backend.app import _AUTH_RATE_BUCKETS, app
from backend.core.config import INSECURE_DEFAULT_SECRET, Settings
from backend.core.database import Base, get_db
from backend.core.models import ExamPaperQuestion, PracticeSessionQuestion, User
from backend.core.security import create_access_token, hash_password
from backend.exams.loader import ensure_default_tenant, seed_existing_omega_papers, sync_exam_configs


@pytest.fixture(scope="module")
def stage4_env(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("v3_s4_db") / "test_omega_v3_s4.db"
    test_engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False}, future=True)
    TestSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    db = TestSession()
    t = ensure_default_tenant(db)
    sync_exam_configs(db)
    seed_existing_omega_papers(db)
    sa = User(tenant_id=t.id, email="sa4@omega.test", full_name="Super Admin", password_hash=hash_password("SuperPass123!"), role="super_admin", is_active=True)
    db.add(sa)
    db.commit()
    db.refresh(sa)
    sa_tok = create_access_token(sa)
    db.close()

    def override_get_db():
        s = TestSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestSession, db_file, {"Authorization": f"Bearer {sa_tok}"}
    app.dependency_overrides.clear()


def test_stage4_security_production_secret_jwt_expiry_and_rate_limit(stage4_env, monkeypatch):
    client, TestSession, _, _ = stage4_env

    # 1. Production mode must reject insecure default secret
    monkeypatch.setenv("OMEGA_ENV", "production")
    monkeypatch.setenv("OMEGA_V3_SECRET_KEY", INSECURE_DEFAULT_SECRET)
    with pytest.raises(RuntimeError):
        Settings()
    monkeypatch.setenv("OMEGA_ENV", "development")

    # 2. Expired JWT must return 401
    db = TestSession()
    u = db.query(User).first()
    db.close()
    expired_tok = create_access_token(u, ttl_minutes=-5)
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_tok}"}).status_code == 401

    # 3. Auth rate limiter triggers 429 when limit exceeded
    _AUTH_RATE_BUCKETS.clear()
    monkeypatch.setenv("OMEGA_AUTH_RATE_LIMIT_PER_MIN", "3")
    for _ in range(3):
        client.post("/api/v1/auth/login", json={"email": "nobody@omega.test", "password": "wrong"})
    r4 = client.post("/api/v1/auth/login", json={"email": "nobody@omega.test", "password": "wrong"})
    assert r4.status_code == 429
    _AUTH_RATE_BUCKETS.clear()


def test_stage4_backup_restore_and_readonly_question_banks(stage4_env, tmp_path):
    _, _, db_file, _ = stage4_env
    backup_file = tmp_path / "omega_v3_backup.db"

    src = sqlite3.connect(str(db_file))
    dst = sqlite3.connect(str(backup_file))
    src.backup(dst)
    dst.close()
    src.close()

    # Verify restored DB integrity and table presence
    restored = sqlite3.connect(str(backup_file))
    assert restored.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert restored.execute("SELECT COUNT(*) FROM exam_papers").fetchone()[0] >= 20
    restored.close()

    # Verify original question banks are intact and readable
    for qb in ["question_bank.db", "tier2_question_bank.db"]:
        p = ENGINE_ROOT / "data" / qb
        assert p.exists()
        c = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        c.close()


def test_stage4_complete_pilot_chain(stage4_env):
    client, TestSession, _, sa_hdrs = stage4_env

    # Super Admin verifies overview -> Onboard Pilot Institute -> Admin -> Faculty -> Batch -> Student -> CBT -> Study -> Practice -> Retest -> Faculty Report
    assert client.get("/api/v1/admin/overview", headers=sa_hdrs).status_code == 200

    inst = client.post(
        "/api/v1/portal/institutes/onboard",
        json={"institute_name": "Pilot Institute", "slug": "pilot-inst-1", "admin_email": "padmin@pilot.test", "admin_name": "Pilot Admin", "admin_password": "Password123!"},
    )
    assert inst.status_code == 201
    adm_hdrs = {"Authorization": f"Bearer {inst.json()['access_token']}"}

    fac = client.post("/api/v1/portal/users", json={"email": "pfac@pilot.test", "full_name": "Pilot Faculty", "password": "Password123!", "role": "faculty"}, headers=adm_hdrs)
    assert fac.status_code == 201
    fac_hdrs = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'pfac@pilot.test', 'password': 'Password123!'}).json()['access_token']}"}

    stu = client.post("/api/v1/portal/users", json={"email": "pstu@pilot.test", "full_name": "Pilot Student", "password": "Password123!", "role": "student"}, headers=adm_hdrs)
    assert stu.status_code == 201
    stu_id = stu.json()["id"]
    stu_hdrs = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'pstu@pilot.test', 'password': 'Password123!'}).json()['access_token']}"}

    batch_id = client.post("/api/v1/portal/batches", json={"name": "Pilot Batch 01", "code": "PB01", "faculty_user_id": fac.json()["id"]}, headers=adm_hdrs).json()["id"]
    assert client.post(f"/api/v1/portal/batches/{batch_id}/enroll", json={"student_ids": [stu_id]}, headers=adm_hdrs).json()["enrolled"] == 1
    assert client.post(f"/api/v1/portal/batches/{batch_id}/assignments", json={"assignment_type": "exam", "paper_id": "tier1_s1_mock_01"}, headers=fac_hdrs).status_code == 201

    aid = client.post("/api/v1/cbt/attempts/start", json={"paper_id": "tier1_s1_mock_01"}, headers=stu_hdrs).json()["attempt_id"]
    db = TestSession()
    qs = {q.qno: q for q in db.query(ExamPaperQuestion).filter(ExamPaperQuestion.paper_id == "tier1_s1_mock_01").all()}
    db.close()

    for _ in range(3):
        client.post(f"/api/v1/cbt/attempts/{aid}/next-section", headers=stu_hdrs)
    for qno in range(76, 86):
        wrong = "B" if qs[qno].correct_answer != "B" else "A"
        client.put(f"/api/v1/cbt/attempts/{aid}/responses/{qno}", json={"selected_option": wrong, "time_spent_delta_sec": 15.0}, headers=stu_hdrs)
    assert client.post(f"/api/v1/cbt/attempts/{aid}/submit", headers=stu_hdrs).status_code == 200

    pkgs = client.post(f"/api/v1/study/generate-from-attempt/{aid}", headers=stu_hdrs).json()
    pkg_id = pkgs[0]["id"]
    topic = pkgs[0]["topic"]
    assert client.get(f"/api/v1/study/packages/{pkg_id}/pdf", headers=stu_hdrs).content[:4] == b"%PDF"

    sess = client.post("/api/v1/practice/sessions/start", json={"mode": "retest", "topic": topic, "source_attempt_id": aid, "study_package_id": pkg_id, "count": 5}, headers=stu_hdrs).json()
    db = TestSession()
    pqs = {q.qno: q.correct_answer for q in db.query(PracticeSessionQuestion).filter(PracticeSessionQuestion.session_id == sess["session_id"]).all()}
    db.close()
    retest = client.post(f"/api/v1/practice/sessions/{sess['session_id']}/submit", json={"answers": [{"qno": qno, "selected_option": ans, "time_spent_sec": 12.0} for qno, ans in pqs.items()]}, headers=stu_hdrs).json()
    assert retest["accuracy_pct"] == 100.0
    assert retest["improvement_delta_pct"] > 0

    perf = client.get(f"/api/v1/portal/batches/{batch_id}/performance", headers=fac_hdrs).json()
    assert perf["enrolled_students"] == 1 and perf["total_completed_attempts"] == 1
    assert client.get(f"/api/v1/portal/batches/{batch_id}/report.pdf", headers=fac_hdrs).content[:4] == b"%PDF"


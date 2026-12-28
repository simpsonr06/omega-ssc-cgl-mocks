"""Automated acceptance tests for OMEGA SRI V3 Stage 3 (B2B Portals, RBAC, Celery Jobs, Migrations)."""
from __future__ import annotations

import concurrent.futures
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

ENGINE_ROOT = Path(__file__).resolve().parents[1]
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import backend.worker.tasks as worker_tasks
from backend.app import app
from backend.core.database import Base, get_db
from backend.core.models import ExamPaperQuestion, Tenant, User
from backend.core.security import create_access_token, hash_password
from backend.exams.loader import ensure_default_tenant, seed_existing_omega_papers, sync_exam_configs


@pytest.fixture(scope="module")
def stage3_env(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("v3_s3_db") / "test_omega_v3_s3.db"
    test_engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False}, future=True)
    TestSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    db = TestSession()
    t = ensure_default_tenant(db)
    sync_exam_configs(db)
    seed_existing_omega_papers(db)
    sa = User(tenant_id=t.id, email="super@omega.test", full_name="Super Admin", password_hash=hash_password("SuperPass123!"), role="super_admin", is_active=True)
    db.add(sa)
    db.commit()
    db.refresh(sa)
    sa_token = create_access_token(sa)
    db.close()

    def override_get_db():
        s = TestSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    orig_session_local = worker_tasks.SessionLocal
    worker_tasks.SessionLocal = TestSession
    with TestClient(app) as client:
        yield client, TestSession, {"Authorization": f"Bearer {sa_token}"}
    worker_tasks.SessionLocal = orig_session_local
    app.dependency_overrides.clear()


def test_stage3_end_to_end_b2b_rbac_isolation_and_async_jobs(stage3_env):
    client, TestSession, sa_hdrs = stage3_env

    # 1. Onboard Institute A & Institute B
    inst_a = client.post(
        "/api/v1/portal/institutes/onboard",
        json={"institute_name": "Alpha Academy", "slug": "alpha-acad", "admin_email": "admin@alpha.test", "admin_name": "Alpha Admin", "admin_password": "Password123!"},
    )
    assert inst_a.status_code == 201, inst_a.text
    adm_a_hdrs = {"Authorization": f"Bearer {inst_a.json()['access_token']}"}
    tid_a = inst_a.json()["tenant"]["id"]

    inst_b = client.post(
        "/api/v1/portal/institutes/onboard",
        json={"institute_name": "Beta Academy", "slug": "beta-acad", "admin_email": "admin@beta.test", "admin_name": "Beta Admin", "admin_password": "Password123!"},
    )
    assert inst_b.status_code == 201
    adm_b_hdrs = {"Authorization": f"Bearer {inst_b.json()['access_token']}"}

    # 2. Institute Admin creates Faculty & Student
    fac_r = client.post("/api/v1/portal/users", json={"email": "fac@alpha.test", "full_name": "Prof Rao", "password": "Password123!", "role": "faculty"}, headers=adm_a_hdrs)
    assert fac_r.status_code == 201
    fac_id = fac_r.json()["id"]
    fac_hdrs = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'fac@alpha.test', 'password': 'Password123!'}).json()['access_token']}"}

    stu_r = client.post("/api/v1/portal/users", json={"email": "stu@alpha.test", "full_name": "Asha Verma", "password": "Password123!", "role": "student"}, headers=adm_a_hdrs)
    assert stu_r.status_code == 201
    stu_id = stu_r.json()["id"]
    stu_hdrs = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'stu@alpha.test', 'password': 'Password123!'}).json()['access_token']}"}

    # 3. RBAC enforcement: student & faculty forbidden ops
    assert client.get("/api/v1/portal/dashboard", headers=stu_hdrs).status_code == 403
    assert client.get("/api/v1/admin/overview", headers=adm_a_hdrs).status_code == 403
    assert client.post("/api/v1/portal/users", json={"email": "x@alpha.test", "full_name": "X", "password": "Password123!", "role": "student"}, headers=fac_hdrs).status_code == 403

    # 4. Create batch & concurrent student enrollment
    b_r = client.post("/api/v1/portal/batches", json={"name": "CGL 2026 Morning", "code": "CGL26M", "faculty_user_id": fac_id}, headers=adm_a_hdrs)
    assert b_r.status_code == 201
    batch_id = b_r.json()["id"]

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        e1 = pool.submit(client.post, f"/api/v1/portal/batches/{batch_id}/enroll", json={"student_ids": [stu_id]}, headers=adm_a_hdrs)
        e2 = pool.submit(client.post, f"/api/v1/portal/batches/{batch_id}/enroll", json={"student_ids": [stu_id]}, headers=adm_a_hdrs)
        r1, r2 = e1.result(), e2.result()
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["enrolled"] + r2.json()["enrolled"] == 1

    # 5. Cross-tenant isolation: Institute B cannot view/enroll/report Institute A's batch
    assert client.get(f"/api/v1/portal/batches/{batch_id}/performance", headers=adm_b_hdrs).status_code == 404
    assert client.post(f"/api/v1/portal/batches/{batch_id}/enroll", json={"student_ids": [stu_id]}, headers=adm_b_hdrs).status_code == 404

    # 6. Faculty assigns mock exam -> Student sees assignment & completes CBT
    asgn = client.post(f"/api/v1/portal/batches/{batch_id}/assignments", json={"assignment_type": "exam", "paper_id": "tier1_s1_mock_01"}, headers=fac_hdrs)
    assert asgn.status_code == 201
    stu_asgn = client.get("/api/v1/portal/student/assignments", headers=stu_hdrs)
    assert stu_asgn.status_code == 200 and stu_asgn.json()[0]["paper_id"] == "tier1_s1_mock_01"

    att = client.post("/api/v1/cbt/attempts/start", json={"paper_id": "tier1_s1_mock_01"}, headers=stu_hdrs).json()
    aid = att["attempt_id"]
    db = TestSession()
    q1 = db.query(ExamPaperQuestion).filter(ExamPaperQuestion.paper_id == "tier1_s1_mock_01", ExamPaperQuestion.qno == 1).first()
    db.close()
    client.put(f"/api/v1/cbt/attempts/{aid}/responses/1", json={"selected_option": q1.correct_answer, "time_spent_delta_sec": 12.0}, headers=stu_hdrs)
    assert client.post(f"/api/v1/cbt/attempts/{aid}/submit", headers=stu_hdrs).status_code == 200

    # 7. Faculty views real batch performance & downloads OMEGA PDF report
    perf = client.get(f"/api/v1/portal/batches/{batch_id}/performance", headers=fac_hdrs)
    assert perf.status_code == 200
    assert perf.json()["enrolled_students"] == 1
    assert perf.json()["total_completed_attempts"] == 1
    assert perf.json()["students"][0]["latest_score"] == 2.0

    pdf_r = client.get(f"/api/v1/portal/batches/{batch_id}/report.pdf", headers=fac_hdrs)
    assert pdf_r.status_code == 200 and pdf_r.content[:4] == b"%PDF"

    # 8. Background job deduplication (Celery eager mode)
    j1 = client.post(f"/api/v1/portal/batches/{batch_id}/report-async", headers=fac_hdrs).json()
    j2 = client.post(f"/api/v1/portal/batches/{batch_id}/report-async", headers=fac_hdrs).json()
    assert j1["job_id"] == j2["job_id"]
    assert j1["status"] == "completed"
    assert j1["artifact_path"] is not None

    # 9. Super-Admin platform overview, subscription update & audit logs
    assert client.get("/api/v1/admin/overview", headers=sa_hdrs).json()["tenants_count"] >= 3
    sub_u = client.patch(f"/api/v1/admin/tenants/{tid_a}/subscription", json={"max_students": 1000}, headers=sa_hdrs)
    assert sub_u.status_code == 200 and sub_u.json()["max_students"] == 1000
    assert len(client.get("/api/v1/admin/audit-logs", headers=sa_hdrs).json()) >= 5


def test_stage3_alembic_migration_on_fresh_db(tmp_path):
    mig_db = tmp_path / "alembic_check.db"
    env = os.environ.copy()
    env["OMEGA_V3_DB_URL"] = f"sqlite:///{mig_db.as_posix()}"
    res = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=str(ENGINE_ROOT), env=env, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr + res.stdout
    eng = create_engine(env["OMEGA_V3_DB_URL"])
    tables = set(inspect(eng).get_table_names())
    assert {"tenants", "users", "batches", "batch_memberships", "batch_assignments", "background_jobs", "exam_attempts", "study_packages", "practice_sessions"}.issubset(tables)

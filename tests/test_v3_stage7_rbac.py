"""Stage 7 RBAC, Faculty Batch Ownership, and 4-Role Verification Tests."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ENGINE_ROOT = Path(__file__).resolve().parents[1]
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from backend.app import app
from backend.core.database import Base, get_db
from backend.core.models import User
from backend.core.security import create_access_token, hash_password
from backend.exams.loader import ensure_default_tenant, seed_existing_omega_papers, sync_exam_configs


@pytest.fixture(scope="module")
def rbac_env(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("v3_s7_db") / "test_omega_v3_s7.db"
    test_engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False}, future=True)
    TestSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    db = TestSession()
    t = ensure_default_tenant(db)
    sync_exam_configs(db)
    seed_existing_omega_papers(db)
    sa = User(tenant_id=t.id, email="sa7@omega.test", full_name="Super Admin 7", password_hash=hash_password("SuperPass123!"), role="super_admin", is_active=True)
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
        yield client, {"Authorization": f"Bearer {sa_tok}"}
    app.dependency_overrides.clear()


def test_stage7_four_roles_and_faculty_batch_ownership(rbac_env):
    client, sa_hdrs = rbac_env

    # Onboard Institute A & Institute B
    inst_a = client.post(
        "/api/v1/portal/institutes/onboard",
        json={"institute_name": "Inst A", "slug": "inst-a-7", "admin_email": "adm@a7.test", "admin_name": "Admin A", "admin_password": "Password123!"},
    ).json()
    adm_a = {"Authorization": f"Bearer {inst_a['access_token']}"}

    inst_b = client.post(
        "/api/v1/portal/institutes/onboard",
        json={"institute_name": "Inst B", "slug": "inst-b-7", "admin_email": "adm@b7.test", "admin_name": "Admin B", "admin_password": "Password123!"},
    ).json()
    adm_b = {"Authorization": f"Bearer {inst_b['access_token']}"}

    # Admin A creates Faculty 1, Faculty 2, and Student 1
    fac1 = client.post("/api/v1/portal/users", json={"email": "f1@a7.test", "full_name": "Fac One", "password": "Password123!", "role": "faculty"}, headers=adm_a).json()
    fac2 = client.post("/api/v1/portal/users", json={"email": "f2@a7.test", "full_name": "Fac Two", "password": "Password123!", "role": "faculty"}, headers=adm_a).json()
    stu1 = client.post("/api/v1/portal/users", json={"email": "s1@a7.test", "full_name": "Stu One", "password": "Password123!", "role": "student"}, headers=adm_a).json()

    f1_hdrs = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'f1@a7.test', 'password': 'Password123!'}).json()['access_token']}"}
    f2_hdrs = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'f2@a7.test', 'password': 'Password123!'}).json()['access_token']}"}
    s1_hdrs = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 's1@a7.test', 'password': 'Password123!'}).json()['access_token']}"}

    # Admin A creates Batch 1 (assigned to Faculty 1) and Batch 2 (assigned to Faculty 2)
    b1 = client.post("/api/v1/portal/batches", json={"name": "Batch 1", "code": "B1", "faculty_user_id": fac1["id"]}, headers=adm_a)
    assert b1.status_code == 201
    b1_id = b1.json()["id"]
    b2_id = client.post("/api/v1/portal/batches", json={"name": "Batch 2", "code": "B2", "faculty_user_id": fac2["id"]}, headers=adm_a).json()["id"]

    # Faculty CANNOT create or archive batches (403)
    assert client.post("/api/v1/portal/batches", json={"name": "Fac Batch", "code": "FB"}, headers=f1_hdrs).status_code == 403
    assert client.patch(f"/api/v1/portal/batches/{b1_id}", json={"is_archived": True}, headers=f1_hdrs).status_code == 403

    # Faculty 1 sees ONLY Batch 1 in list_batches, and gets 403 on Batch 2
    f1_batches = client.get("/api/v1/portal/batches", headers=f1_hdrs).json()
    assert [b["id"] for b in f1_batches] == [b1_id]
    assert client.get(f"/api/v1/portal/batches/{b2_id}/performance", headers=f1_hdrs).status_code == 403
    assert client.post(f"/api/v1/portal/batches/{b2_id}/enroll", json={"student_ids": [stu1["id"]]}, headers=f1_hdrs).status_code == 403

    # Faculty 1 CAN enroll, assign with due_at, and view performance on Batch 1
    assert client.post(f"/api/v1/portal/batches/{b1_id}/enroll", json={"student_ids": [stu1["id"]]}, headers=f1_hdrs).status_code == 200
    asgn = client.post(
        f"/api/v1/portal/batches/{b1_id}/assignments",
        json={"assignment_type": "exam", "paper_id": "tier1_s2_mock_01", "due_at": "2026-12-31T23:59:00Z"},
        headers=f1_hdrs,
    )
    assert asgn.status_code == 201 and asgn.json()["due_at"] is not None
    assert client.get(f"/api/v1/portal/batches/{b1_id}/performance", headers=f1_hdrs).status_code == 200

    # Student 1 sees assignment, is blocked from portal/admin (403)
    assert client.get("/api/v1/portal/student/assignments", headers=s1_hdrs).json()[0]["paper_id"] == "tier1_s2_mock_01"
    assert client.get("/api/v1/portal/dashboard", headers=s1_hdrs).status_code == 403
    assert client.get("/api/v1/admin/overview", headers=s1_hdrs).status_code == 403

    # Admin A can archive Batch 1; Admin B gets 404 (cross-tenant isolation)
    assert client.patch(f"/api/v1/portal/batches/{b1_id}", json={"is_archived": True}, headers=adm_a).json()["is_archived"] is True
    assert client.get(f"/api/v1/portal/batches/{b1_id}/performance", headers=adm_b).status_code == 404
    assert client.get("/api/v1/admin/overview", headers=sa_hdrs).status_code == 200


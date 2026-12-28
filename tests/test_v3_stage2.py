"""Automated acceptance tests for OMEGA SRI V3 Stage 2 (Study Material + Adaptive Practice)."""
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
from backend.core.models import ExamPaperQuestion, PracticeSessionQuestion
from backend.exams.loader import ensure_default_tenant, seed_existing_omega_papers, sync_exam_configs


@pytest.fixture(scope="module")
def stage2_env(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("v3_s2_db") / "test_omega_v3_s2.db"
    test_engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False}, future=True)
    TestSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    db = TestSession()
    ensure_default_tenant(db)
    sync_exam_configs(db)
    seed_existing_omega_papers(db)
    db.close()

    def override_get_db():
        s = TestSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestSession
    app.dependency_overrides.clear()


def _reg(client: TestClient, email: str, tenant_slug: str | None = None) -> dict[str, str]:
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Stage2 Student", "password": "Password123!", "tenant_slug": tenant_slug},
    )
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_stage2_end_to_end_study_practice_retest_and_isolation(stage2_env):
    client, TestSession = stage2_env
    hdrs = _reg(client, "s2_student@omega.test", tenant_slug="s2-inst-a")
    hdrs_other = _reg(client, "s2_other@omega.test", tenant_slug="s2-inst-b")

    # 1. Complete a CBT Tier-I attempt with intentional errors in Reasoning (Section 0)
    start = client.post("/api/v1/cbt/attempts/start", json={"paper_id": "tier1_s1_mock_01"}, headers=hdrs).json()
    aid = start["attempt_id"]

    db = TestSession()
    qs = {q.qno: q for q in db.query(ExamPaperQuestion).filter(ExamPaperQuestion.paper_id == "tier1_s1_mock_01").all()}
    db.close()

    # 1. Advance to English (Section 3) and answer Q76-Q85 wrong to trigger real topic diagnosis
    for _ in range(3):
        assert client.post(f"/api/v1/cbt/attempts/{aid}/next-section", headers=hdrs).status_code == 200

    for qno in range(76, 86):
        wrong_opt = "B" if qs[qno].correct_answer != "B" else "A"
        client.put(f"/api/v1/cbt/attempts/{aid}/responses/{qno}", json={"selected_option": wrong_opt, "time_spent_delta_sec": 18.0}, headers=hdrs)

    assert client.post(f"/api/v1/cbt/attempts/{aid}/submit", headers=hdrs).status_code == 200
    cbt_res_before = client.get(f"/api/v1/cbt/attempts/{aid}/result", headers=hdrs).json()
    orig_score = cbt_res_before["summary"]["total_score"]

    # 2. Generate personalized study packages directly from CBT weakness diagnosis
    gen_resp = client.post(f"/api/v1/study/generate-from-attempt/{aid}", headers=hdrs)
    assert gen_resp.status_code == 200, gen_resp.text
    pkgs = gen_resp.json()
    assert len(pkgs) >= 1
    pkg_id = pkgs[0]["id"]

    # Verify study package content quality (no short/missing explanations, provenance present)
    pkg_detail = client.get(f"/api/v1/study/packages/{pkg_id}", headers=hdrs)
    assert pkg_detail.status_code == 200
    content = pkg_detail.json()["content"]
    assert len(content["solved_examples"]) >= 1
    for ex in content["solved_examples"]:
        assert len(ex["detailed_explanation"].strip()) >= 30
        assert "Verified" in ex["provenance"]

    # Verify OMEGA PDF download works and starts with %PDF
    pdf_resp = client.get(f"/api/v1/study/packages/{pkg_id}/pdf", headers=hdrs)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:4] == b"%PDF"

    # Mark study package completed
    assert client.post(f"/api/v1/study/packages/{pkg_id}/complete", headers=hdrs).json()["is_completed"] is True

    # Tenant isolation on study package & PDF
    assert client.get(f"/api/v1/study/packages/{pkg_id}", headers=hdrs_other).status_code == 404
    assert client.get(f"/api/v1/study/packages/{pkg_id}/pdf", headers=hdrs_other).status_code == 404

    # 3. Start Targeted Adaptive Practice / Retest for the diagnosed topic (with source_attempt_id)
    retest_topic = content["topic"]
    p_start = client.post(
        "/api/v1/practice/sessions/start",
        json={"mode": "retest", "topic": retest_topic, "source_attempt_id": aid, "study_package_id": pkg_id, "count": 5},
        headers=hdrs,
    )
    assert p_start.status_code == 200, p_start.text
    pdata = p_start.json()
    sid = pdata["session_id"]
    assert pdata["status"] == "in_progress"
    assert len(pdata["questions"]) >= 3
    for pq in pdata["questions"]:
        assert "correct_answer" not in pq
        assert "detailed_explanation" not in pq

    # Tenant isolation on practice session
    assert client.get(f"/api/v1/practice/sessions/{sid}", headers=hdrs_other).status_code == 404

    # Lookup practice answers in DB to verify 100% score & improvement tracking
    db = TestSession()
    pqs = {q.qno: q.correct_answer for q in db.query(PracticeSessionQuestion).filter(PracticeSessionQuestion.session_id == sid).all()}
    db.close()

    answers = [{"qno": qno, "selected_option": ans, "time_spent_sec": 15.0} for qno, ans in pqs.items()]
    p_sub = client.post(f"/api/v1/practice/sessions/{sid}/submit", json={"answers": answers}, headers=hdrs)
    assert p_sub.status_code == 200
    sub_data = p_sub.json()
    assert sub_data["status"] == "submitted"
    assert sub_data["accuracy_pct"] == 100.0
    assert sub_data["improvement_delta_pct"] is not None
    assert "detailed_explanation" in sub_data["questions"][0]

    # Verify official CBT mock score was NOT altered by practice session
    cbt_res_after = client.get(f"/api/v1/cbt/attempts/{aid}/result", headers=hdrs).json()
    assert cbt_res_after["summary"]["total_score"] == orig_score

    # Verify learning dashboard aggregates weak topics, study packages, and practice history
    dash = client.get("/api/v1/practice/dashboard", headers=hdrs)
    assert dash.status_code == 200
    assert len(dash.json()["study_packages"]) >= 1
    assert len(dash.json()["practice_sessions"]) >= 1


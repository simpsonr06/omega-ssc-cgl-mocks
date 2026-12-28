"""Automated acceptance tests for OMEGA SRI V3 Stage 1 (CBT, Timers, Scoring, Isolation, Analytics)."""
from __future__ import annotations

import concurrent.futures
import sys
from datetime import datetime, timedelta, timezone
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
from backend.core.models import ExamAttempt, ExamPaper, ExamPaperQuestion, Tenant
from backend.exams.loader import ensure_default_tenant, seed_existing_omega_papers, sync_exam_configs


@pytest.fixture(scope="module")
def v3_env(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("v3_db") / "test_omega_v3.db"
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


def _register_and_headers(client: TestClient, email: str, tenant_slug: str | None = None) -> dict[str, str]:
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Test Candidate", "password": "Password123!", "tenant_slug": tenant_slug},
    )
    assert r.status_code == 201, r.text
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_v3_01_exam_configs_and_no_answer_leakage(v3_env):
    client, _ = v3_env
    hdrs = _register_and_headers(client, "cand1@omega.test")

    cfgs = client.get("/api/v1/exams/configs", headers=hdrs)
    assert cfgs.status_code == 200
    codes = {c["paper_code"] for c in cfgs.json()}
    assert {"TIER1", "TIER2_P1", "TIER2_P2_STATS", "TIER2_P3_FINANCE"}.issubset(codes)

    papers = client.get("/api/v1/exams/papers", headers=hdrs)
    assert papers.status_code == 200
    pids = {p["id"] for p in papers.json()}
    assert "tier1_s1_mock_01" in pids
    assert "tier2_p1_mock_01" in pids

    start = client.post("/api/v1/cbt/attempts/start", json={"paper_id": "tier1_s1_mock_01"}, headers=hdrs)
    assert start.status_code == 200, start.text
    body = start.json()
    assert len(body["questions"]) == 100
    assert body["active_section_id"] == "reasoning"
    for q in body["questions"]:
        assert "correct_answer" not in q
        assert "detailed_explanation" not in q

    # Result endpoint must be blocked before submission
    res_early = client.get(f"/api/v1/cbt/attempts/{body['attempt_id']}/result", headers=hdrs)
    assert res_early.status_code == 403


def test_v3_02_persistence_review_clear_and_refresh_recovery(v3_env):
    client, _ = v3_env
    hdrs = _register_and_headers(client, "cand2@omega.test")
    start = client.post("/api/v1/cbt/attempts/start", json={"paper_id": "tier1_s1_mock_01"}, headers=hdrs).json()
    aid = start["attempt_id"]

    # Save & mark for review Q1
    r1 = client.put(
        f"/api/v1/cbt/attempts/{aid}/responses/1",
        json={"selected_option": "B", "is_marked_for_review": True, "time_spent_delta_sec": 12.5},
        headers=hdrs,
    )
    assert r1.status_code == 200
    assert r1.json()["selected_option"] == "B"

    # Clear response on Q1
    r2 = client.put(
        f"/api/v1/cbt/attempts/{aid}/responses/1",
        json={"selected_option": None, "is_marked_for_review": False, "time_spent_delta_sec": 3.0},
        headers=hdrs,
    )
    assert r2.status_code == 200
    assert r2.json()["selected_option"] is None
    assert r2.json()["time_spent_sec"] == 15.5

    # Save Q2 and simulate browser refresh via /start or /state
    client.put(
        f"/api/v1/cbt/attempts/{aid}/responses/2",
        json={"selected_option": "A", "is_marked_for_review": False, "time_spent_delta_sec": 20.0},
        headers=hdrs,
    )
    recovered = client.post("/api/v1/cbt/attempts/start", json={"paper_id": "tier1_s1_mock_01"}, headers=hdrs).json()
    assert recovered["attempt_id"] == aid
    assert recovered["responses"]["2"]["selected_option"] == "A"


def test_v3_03_sectional_lock_and_server_timer_auto_advance(v3_env):
    client, TestSession = v3_env
    hdrs = _register_and_headers(client, "cand3@omega.test")
    start = client.post("/api/v1/cbt/attempts/start", json={"paper_id": "tier1_s1_mock_01"}, headers=hdrs).json()
    aid = start["attempt_id"]

    # Trying to answer Q26 (general_awareness) while reasoning is active must fail 403
    locked_try = client.put(
        f"/api/v1/cbt/attempts/{aid}/responses/26",
        json={"selected_option": "A", "is_marked_for_review": False, "time_spent_delta_sec": 5.0},
        headers=hdrs,
    )
    assert locked_try.status_code == 403

    # Simulate server clock passing section_expires_at for Section 0 (reasoning)
    db = TestSession()
    att = db.get(ExamAttempt, aid)
    att.section_expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
    db.commit()
    db.close()

    state = client.get(f"/api/v1/cbt/attempts/{aid}/state", headers=hdrs).json()
    assert state["current_section_idx"] == 1
    assert state["active_section_id"] == "general_awareness"
    assert "reasoning" in state["locked_sections"]

    # Now Q1 (reasoning) is locked and Q26 (general_awareness) is writable
    assert client.put(f"/api/v1/cbt/attempts/{aid}/responses/1", json={"selected_option": "A"}, headers=hdrs).status_code == 403
    assert client.put(f"/api/v1/cbt/attempts/{aid}/responses/26", json={"selected_option": "C"}, headers=hdrs).status_code == 200


def test_v3_04_marking_analytics_weakness_and_duplicate_submit(v3_env):
    client, TestSession = v3_env
    hdrs = _register_and_headers(client, "cand4@omega.test")
    start = client.post("/api/v1/cbt/attempts/start", json={"paper_id": "tier1_s1_mock_01"}, headers=hdrs).json()
    aid = start["attempt_id"]

    # Lookup actual answers in DB for test verification only
    db = TestSession()
    qs = {
        q.qno: q.correct_answer
        for q in db.query(ExamPaperQuestion).filter(ExamPaperQuestion.paper_id == "tier1_s1_mock_01").all()
    }
    db.close()

    # Answer 2 correct, 1 wrong in reasoning (Q1, Q2 correct; Q3 wrong fast guess)
    wrong_opt = "B" if qs[3] != "B" else "A"
    client.put(f"/api/v1/cbt/attempts/{aid}/responses/1", json={"selected_option": qs[1], "time_spent_delta_sec": 25.0}, headers=hdrs)
    client.put(f"/api/v1/cbt/attempts/{aid}/responses/2", json={"selected_option": qs[2], "time_spent_delta_sec": 30.0}, headers=hdrs)
    client.put(f"/api/v1/cbt/attempts/{aid}/responses/3", json={"selected_option": wrong_opt, "time_spent_delta_sec": 4.0}, headers=hdrs)

    sub = client.post(f"/api/v1/cbt/attempts/{aid}/submit", headers=hdrs)
    assert sub.status_code == 200
    assert sub.json()["total_score"] == 3.5  # 2 * 2.0 - 1 * 0.5

    # Duplicate submission must be prevented with 409 Conflict
    dup = client.post(f"/api/v1/cbt/attempts/{aid}/submit", headers=hdrs)
    assert dup.status_code == 409

    res = client.get(f"/api/v1/cbt/attempts/{aid}/result", headers=hdrs)
    assert res.status_code == 200
    rdata = res.json()
    assert rdata["summary"]["correct_count"] == 2
    assert rdata["summary"]["wrong_count"] == 1
    assert rdata["summary"]["unattempted_count"] == 97
    assert rdata["summary"]["negative_marks"] == 0.5
    assert len(rdata["topic_breakdown"]) > 0
    assert len(rdata["weakness_diagnosis"]) > 0
    assert rdata["question_review"][0]["correct_answer"] == qs[1]


def test_v3_05_tier2_paper1_marking_merit_vs_qualifying(v3_env):
    client, TestSession = v3_env
    hdrs = _register_and_headers(client, "cand5@omega.test")
    start = client.post("/api/v1/cbt/attempts/start", json={"paper_id": "tier2_p1_mock_01"}, headers=hdrs).json()
    aid = start["attempt_id"]

    db = TestSession()
    qs = {q.qno: q.correct_answer for q in db.query(ExamPaperQuestion).filter(ExamPaperQuestion.paper_id == "tier2_p1_mock_01").all()}
    db.close()

    # Q1 correct in Maths (+3 merit)
    client.put(f"/api/v1/cbt/attempts/{aid}/responses/1", json={"selected_option": qs[1], "time_spent_delta_sec": 35.0}, headers=hdrs)
    # Advance to Computer Knowledge (index 4) and answer Q131 wrong (-1 qualifying)
    for _ in range(4):
        assert client.post(f"/api/v1/cbt/attempts/{aid}/next-section", headers=hdrs).status_code == 200
    wrong_131 = "B" if qs[131] != "B" else "A"
    client.put(f"/api/v1/cbt/attempts/{aid}/responses/131", json={"selected_option": wrong_131, "time_spent_delta_sec": 12.0}, headers=hdrs)

    client.post(f"/api/v1/cbt/attempts/{aid}/submit", headers=hdrs)
    res = client.get(f"/api/v1/cbt/attempts/{aid}/result", headers=hdrs).json()
    assert res["summary"]["merit_score"] == 3.0
    assert res["summary"]["qualifying_score"] == -1.0
    assert res["summary"]["total_score"] == 2.0
    assert res["summary"]["max_score"] == 450.0


def test_v3_06_tenant_isolation_and_concurrent_submit(v3_env):
    client, _ = v3_env
    hdrs_a = _register_and_headers(client, "stud_a@instA.test", tenant_slug="institute-a")
    hdrs_b = _register_and_headers(client, "stud_b@instB.test", tenant_slug="institute-b")

    aid_a = client.post("/api/v1/cbt/attempts/start", json={"paper_id": "tier1_s1_mock_01"}, headers=hdrs_a).json()["attempt_id"]
    # Tenant B student must NOT be able to read or submit Tenant A's attempt
    assert client.get(f"/api/v1/cbt/attempts/{aid_a}/state", headers=hdrs_b).status_code == 404
    assert client.post(f"/api/v1/cbt/attempts/{aid_a}/submit", headers=hdrs_b).status_code == 404

    # Concurrent submit: only one succeeds (200), the other gets 409
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(client.post, f"/api/v1/cbt/attempts/{aid_a}/submit", headers=hdrs_a)
        f2 = pool.submit(client.post, f"/api/v1/cbt/attempts/{aid_a}/submit", headers=hdrs_a)
        codes = sorted([f1.result().status_code, f2.result().status_code])
    assert codes == [200, 409]


def test_v3_07_total_exam_timer_expiry_auto_submit_and_auth_guards(v3_env):
    client, TestSession = v3_env
    # Unauthenticated & invalid-token requests must be rejected with 401
    assert client.get("/api/v1/exams/papers").status_code == 401
    assert client.get("/api/v1/exams/papers", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401

    hdrs = _register_and_headers(client, "cand7@omega.test")
    start = client.post("/api/v1/cbt/attempts/start", json={"paper_id": "tier1_s1_mock_01"}, headers=hdrs).json()
    aid = start["attempt_id"]

    # Save 1 response, then expire total exam timer on the server
    client.put(f"/api/v1/cbt/attempts/{aid}/responses/1", json={"selected_option": "A", "time_spent_delta_sec": 10.0}, headers=hdrs)
    db = TestSession()
    att = db.get(ExamAttempt, aid)
    att.section_expires_at = datetime.now(timezone.utc) - timedelta(minutes=50)
    att.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
    db.commit()
    db.close()

    # Fetching state must automatically finalize and lock all 4 sections
    state = client.get(f"/api/v1/cbt/attempts/{aid}/state", headers=hdrs).json()
    assert state["status"] == "auto_submitted"
    assert len(state["locked_sections"]) == 4

    # Subsequent write or manual submit must return 409
    assert client.put(f"/api/v1/cbt/attempts/{aid}/responses/2", json={"selected_option": "B"}, headers=hdrs).status_code == 409
    assert client.post(f"/api/v1/cbt/attempts/{aid}/submit", headers=hdrs).status_code == 409

    # Result must now be available
    res = client.get(f"/api/v1/cbt/attempts/{aid}/result", headers=hdrs)
    assert res.status_code == 200
    assert res.json()["summary"]["correct_count"] + res.json()["summary"]["wrong_count"] == 1



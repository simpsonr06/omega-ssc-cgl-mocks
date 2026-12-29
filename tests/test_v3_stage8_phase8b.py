"""Phase 8B multi-mock longitudinal mastery validation, negative tests, and PDF checks."""
from __future__ import annotations

import os
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

os.environ.setdefault("OMEGA_V3_DB_URL", "sqlite:///./output/test_v3_phase8b.db")
os.environ.setdefault("OMEGA_CELERY_EAGER", "1")

from backend.app import app, bootstrap_v3
from backend.core.config import settings
from backend.core.database import SessionLocal
from backend.core.models import (
    ExamPaperQuestion,
    PracticeSessionQuestion,
    QuestionPerformanceRecord,
    StudyRecommendation,
)


def _client() -> TestClient:
    db_file = Path("./output/test_v3_phase8b.db")
    if db_file.exists():
        db_file.unlink()
    bootstrap_v3()
    return TestClient(app)


def _advance_to_section(client: TestClient, att_id: str, target_sec: str, hdr: dict[str, str], cur_sec: str) -> None:
    while cur_sec != target_sec:
        r = client.post(f"/api/v1/cbt/attempts/{att_id}/next-section", headers=hdr)
        assert r.status_code == 200, r.text
        d = r.json()
        cur_sec = d["sections"][d["current_section_idx"]]["id"]


def test_phase8b_three_mock_mastery_negative_tests_and_pdfs() -> None:
    client = _client()
    uid = uuid.uuid4().hex[:6]
    pw = "Phase8B#2026"

    # Isolated institutes, faculty, students, batch
    inst_a = client.post(
        "/api/v1/portal/institutes/onboard",
        json={"institute_name": f"P8B A {uid}", "slug": f"p8ba-{uid}", "admin_email": f"admA-{uid}@p8b.test", "admin_name": "AdmA", "admin_password": pw},
    )
    assert inst_a.status_code == 201
    adm_a_hdr = {"Authorization": f"Bearer {inst_a.json()['access_token']}"}

    inst_b = client.post(
        "/api/v1/portal/institutes/onboard",
        json={"institute_name": f"P8B B {uid}", "slug": f"p8bb-{uid}", "admin_email": f"admB-{uid}@p8b.test", "admin_name": "AdmB", "admin_password": pw},
    )
    assert inst_b.status_code == 201
    adm_b_hdr = {"Authorization": f"Bearer {inst_b.json()['access_token']}"}

    fac = client.post("/api/v1/portal/users", json={"email": f"fac-{uid}@p8b.test", "full_name": "Fac", "password": pw, "role": "faculty"}, headers=adm_a_hdr).json()
    s1 = client.post("/api/v1/portal/users", json={"email": f"s1-{uid}@p8b.test", "full_name": "Stu1", "password": pw, "role": "student"}, headers=adm_a_hdr).json()
    s2 = client.post("/api/v1/portal/users", json={"email": f"s2-{uid}@p8b.test", "full_name": "Stu2", "password": pw, "role": "student"}, headers=adm_a_hdr).json()

    fac_hdr = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': f'fac-{uid}@p8b.test', 'password': pw}).json()['access_token']}"}
    s1_hdr = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': f's1-{uid}@p8b.test', 'password': pw}).json()['access_token']}"}
    s2_hdr = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': f's2-{uid}@p8b.test', 'password': pw}).json()['access_token']}"}

    bid = client.post("/api/v1/portal/batches", json={"name": f"B {uid}", "code": f"B{uid}", "faculty_user_id": fac["id"]}, headers=adm_a_hdr).json()["id"]
    client.post(f"/api/v1/portal/batches/{bid}/enroll", json={"student_ids": [s1["id"]]}, headers=adm_a_hdr)

    # Mock 1: Percentage 0/2 wrong (weak), Statistics & Probability 4/4 right (proficient, NOT mastered)
    start1 = client.post("/api/v1/cbt/attempts/start", json={"paper_id": "tier2_p1_mock_01"}, headers=s1_hdr).json()
    att1 = start1["attempt_id"]
    db = SessionLocal()
    m1_qs = db.query(ExamPaperQuestion).filter(ExamPaperQuestion.paper_id == "tier2_p1_mock_01", ExamPaperQuestion.section_id == "mathematical_abilities").all()
    db.close()
    for q in m1_qs:
        if q.topic == "Percentage":
            opt = "B" if q.correct_answer == "A" else "A"
            assert client.put(f"/api/v1/cbt/attempts/{att1}/responses/{q.qno}", json={"selected_option": opt, "is_marked_for_review": False, "time_spent_delta_sec": 35}, headers=s1_hdr).status_code == 200
        elif q.topic == "Statistics & Probability":
            assert client.put(f"/api/v1/cbt/attempts/{att1}/responses/{q.qno}", json={"selected_option": q.correct_answer, "is_marked_for_review": False, "time_spent_delta_sec": 20}, headers=s1_hdr).status_code == 200

    assert client.post(f"/api/v1/cbt/attempts/{att1}/submit", headers=s1_hdr).status_code == 200
    assert client.post(f"/api/v1/cbt/attempts/{att1}/submit", headers=s1_hdr).status_code == 409

    ov1 = client.get("/api/v1/analytics/overview", headers=s1_hdr).json()
    assert next(t for t in ov1["topic_accuracy"] if t["topic"] == "Percentage")["mastery_status"] == "weak"
    assert next(t for t in ov1["topic_accuracy"] if t["topic"] == "Statistics & Probability")["mastery_status"] == "proficient"

    # Intervention: Complete lesson + practice + retest -> improving (CBT accuracy still 0.0%)
    pct_rec = next(rc for rc in ov1["recommendations"] if rc["topic"] == "Percentage")
    assert client.post(f"/api/v1/analytics/recommendations/{pct_rec['id']}/status?status=completed", headers=s1_hdr).status_code == 200

    for mode in ("topic", "retest"):
        sess = client.post("/api/v1/practice/sessions/start", json={"mode": mode, "topic": "Percentage", "source_attempt_id": att1, "count": 6}, headers=s1_hdr).json()
        db = SessionLocal()
        pqs = db.query(PracticeSessionQuestion).filter(PracticeSessionQuestion.session_id == sess["session_id"]).all()
        ans = [{"qno": q.qno, "selected_option": q.correct_answer, "time_spent_sec": 18} for q in pqs]
        db.close()
        assert client.post(f"/api/v1/practice/sessions/{sess['session_id']}/submit", json={"answers": ans}, headers=s1_hdr).status_code == 200

    ov_int = client.get("/api/v1/analytics/overview", headers=s1_hdr).json()
    pct_int = next(t for t in ov_int["topic_accuracy"] if t["topic"] == "Percentage")
    assert pct_int["mastery_status"] == "improving"
    assert pct_int["accuracy_pct"] == 0.0  # Retest/practice do not inflate CBT accuracy

    # Mock 2 & Mock 3 (Tier-I Geometry 3/3 + 3/3 = 6/6 across 2 attempts -> mastered)
    for pid in ("tier1_s2_mock_01", "tier1_s2_mock_02"):
        st = client.post("/api/v1/cbt/attempts/start", json={"paper_id": pid}, headers=s1_hdr).json()
        att_id = st["attempt_id"]
        _advance_to_section(client, att_id, "quantitative_aptitude", s1_hdr, st["sections"][st["current_section_idx"]]["id"])
        db = SessionLocal()
        qs = db.query(ExamPaperQuestion).filter(ExamPaperQuestion.paper_id == pid, ExamPaperQuestion.section_id == "quantitative_aptitude", ExamPaperQuestion.topic == "Geometry").all()
        db.close()
        for q in qs:
            assert client.put(f"/api/v1/cbt/attempts/{att_id}/responses/{q.qno}", json={"selected_option": q.correct_answer, "is_marked_for_review": False, "time_spent_delta_sec": 20}, headers=s1_hdr).status_code == 200
        assert client.post(f"/api/v1/cbt/attempts/{att_id}/submit", headers=s1_hdr).status_code == 200

    ov3 = client.get("/api/v1/analytics/overview", headers=s1_hdr).json()
    assert len(ov3["attempt_trends"]) == 3
    geo = next(t for t in ov3["topic_accuracy"] if t["topic"] == "Geometry" and t["section_id"] == "quantitative_aptitude")
    assert geo["mastery_status"] == "mastered"

    # Negative isolation tests
    assert client.get("/api/v1/analytics/overview", headers=s2_hdr).json()["has_data"] is False
    assert client.get(f"/api/v1/portal/batches/{bid}/performance", headers=adm_b_hdr).status_code == 404
    assert client.get(f"/api/v1/portal/batches/{bid}/performance", headers=fac_hdr).json()["total_completed_attempts"] == 3

    # PDF generation for all 3 modes
    for t in ("Percentage", "Time & Work", "Coordinate Geometry"):
        r = client.post("/api/v1/study/generate-topic", json={"topic": t, "section_id": "quantitative_aptitude"}, headers=s1_hdr)
        assert r.status_code == 200, r.text
        assert (settings.engine_root / r.json()["pdf_path"]).exists()

    # DEF-008: Overall cross-tier mastery aggregates Tier-II mathematical_abilities + Tier-I quantitative_aptitude without double counting
    pct_overall = [o for o in ov3["overall_topic_mastery"] if o["topic"] == "Percentage"]
    assert len(pct_overall) == 1
    assert set(pct_overall[0]["tiers_assessed"]) == {"mathematical_abilities", "quantitative_aptitude"}
    assert pct_overall[0]["total"] == 4  # 2 from Tier-II + 2 from Tier-I, zero double-counting
    assert pct_overall[0]["total_attempts"] == 3

    # DEF-009: Coordinate Geometry PDF uses CURATED LESSON WORKED EXAMPLES (no empty VERIFIED SOLVED EXAMPLES)
    import fitz
    cg_res = client.post("/api/v1/study/generate-topic", json={"topic": "Coordinate Geometry", "section_id": "quantitative_aptitude"}, headers=s1_hdr)
    assert cg_res.status_code == 200
    cg_doc = fitz.open(str(settings.engine_root / cg_res.json()["pdf_path"]))
    cg_text = "\n".join(page.get_text() for page in cg_doc)
    cg_doc.close()
    assert "CURATED LESSON WORKED EXAMPLES" in cg_text
    assert "VERIFIED SOLVED EXAMPLES" not in cg_text
    assert "TIERED PRACTICE QUESTIONS" not in cg_text


def test_def010_quant_option_alignment_quarantine() -> None:
    from backend.study.service import fetch_verified_explained_questions
    from engine.validation.validator import validate_question

    bad_item = {
        "question_id": "claude_mock_01_q075",
        "section": "quantitative_aptitude",
        "topic": "Percentage",
        "question_text": "By what per cent did branch Q's sales fall from 2024 to 2025?",
        "option_a": "No improvement",
        "option_b": "so weak that he cannot",
        "option_c": "very weak to",
        "option_d": "so weak to",
        "correct_answer": "A",
        "detailed_explanation": "75. Answer: (1) 10% Concept: Base is the earlier value. Reasoning: (450 - 405) / 450 = 10%.",
    }
    ok, reason = validate_question(bad_item)
    assert ok is False and reason == "quant_option_mismatch"

    pool = fetch_verified_explained_questions(topic="Percentage", section_id="quantitative_aptitude", limit=24)
    assert all(q["question_id"] != "claude_mock_01_q075" for q in pool)
    assert all("no improvement" not in (q.get("option_a") or "").lower() for q in pool)

    # Data Sufficiency with text options must NOT be false-positive quarantined
    ds_item = {
        "question_id": "ds_valid_01",
        "section": "quantitative_aptitude",
        "topic": "Time & Work",
        "question_text": "Instructions: Evaluate the following statements. How many days will A take?",
        "option_a": "Statement I alone is sufficient",
        "option_b": "Statement II alone is sufficient",
        "option_c": "Both statements together are sufficient",
        "option_d": "Neither statement is sufficient",
        "correct_answer": "C",
        "detailed_explanation": "Combining both statements gives total work and efficiency.",
    }
    ok_ds, reason_ds = validate_question(ds_item)
    assert ok_ds is True, reason_ds


def test_def003_redis_rate_limiter_multi_worker(monkeypatch) -> None:
    import backend.app as app_mod

    class FakeRedis:
        def __init__(self) -> None:
            self.counts: dict[str, int] = {}

        def incr(self, key: str) -> int:
            self.counts[key] = self.counts.get(key, 0) + 1
            return self.counts[key]

        def expire(self, key: str, ttl: int) -> bool:
            return True

    fake = FakeRedis()
    monkeypatch.setenv("OMEGA_REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("OMEGA_CELERY_EAGER", "0")
    monkeypatch.setattr(app_mod, "_REDIS_RL_CLIENT", fake)

    assert app_mod._check_redis_rate_limit("10.0.0.1", 2) is True
    assert app_mod._check_redis_rate_limit("10.0.0.1", 2) is True
    assert app_mod._check_redis_rate_limit("10.0.0.1", 2) is False
    # Reset global client so subsequent tests are unaffected
    monkeypatch.setattr(app_mod, "_REDIS_RL_CLIENT", None)


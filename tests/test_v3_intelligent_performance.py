"""Automated tests for OMEGA SRI V3 Intelligent Performance Engine Upgrade."""
from __future__ import annotations

import os
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

os.environ.setdefault("OMEGA_V3_DB_URL", "sqlite:///./output/test_v3_intelligent.db")
os.environ.setdefault("OMEGA_CELERY_EAGER", "1")

from backend.app import app, bootstrap_v3
from backend.core.database import SessionLocal
from backend.core.models import (
    ExamAttempt,
    ExamPaper,
    ExamPaperQuestion,
    QuestionPerformanceRecord,
    StudentTopicMastery,
    WeaknessRecord,
)


def _setup_client() -> TestClient:
    db_file = Path("./output/test_v3_intelligent.db")
    if db_file.exists():
        db_file.unlink()
    bootstrap_v3()
    return TestClient(app)


def test_intelligent_performance_cycle_and_rbac() -> None:
    client = _setup_client()
    uid = uuid.uuid4().hex[:6]

    # 1. Onboard Institute A and Institute B
    inst_a = client.post(
        "/api/v1/portal/institutes/onboard",
        json={
            "institute_name": f"Alpha Academy {uid}",
            "slug": f"alpha-intel-{uid}",
            "admin_email": f"admin-{uid}@alpha-intel.test",
            "admin_name": "Alpha Admin",
            "admin_password": "Password123!",
        },
    )
    assert inst_a.status_code == 201, inst_a.text
    adm_a_hdr = {"Authorization": f"Bearer {inst_a.json()['access_token']}"}

    inst_b = client.post(
        "/api/v1/portal/institutes/onboard",
        json={
            "institute_name": f"Beta Academy {uid}",
            "slug": f"beta-intel-{uid}",
            "admin_email": f"admin-{uid}@beta-intel.test",
            "admin_name": "Beta Admin",
            "admin_password": "Password123!",
        },
    )
    assert inst_b.status_code == 201
    adm_b_hdr = {"Authorization": f"Bearer {inst_b.json()['access_token']}"}

    # 2. Create Faculty & Students in Alpha
    fac = client.post(
        "/api/v1/portal/users",
        json={"email": f"fac-{uid}@alpha-intel.test", "full_name": "Fac Alpha", "password": "Password123!", "role": "faculty"},
        headers=adm_a_hdr,
    )
    assert fac.status_code == 201
    fac_id = fac.json()["id"]

    stu1 = client.post(
        "/api/v1/portal/users",
        json={"email": f"stu1-{uid}@alpha-intel.test", "full_name": "Stu One", "password": "Password123!", "role": "student"},
        headers=adm_a_hdr,
    )
    assert stu1.status_code == 201
    stu1_id = stu1.json()["id"]

    stu2 = client.post(
        "/api/v1/portal/users",
        json={"email": f"stu2-{uid}@alpha-intel.test", "full_name": "Stu Two", "password": "Password123!", "role": "student"},
        headers=adm_a_hdr,
    )
    assert stu2.status_code == 201

    fac_hdr = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': f'fac-{uid}@alpha-intel.test', 'password': 'Password123!'}).json()['access_token']}"}
    s1_hdr = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': f'stu1-{uid}@alpha-intel.test', 'password': 'Password123!'}).json()['access_token']}"}
    s2_hdr = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': f'stu2-{uid}@alpha-intel.test', 'password': 'Password123!'}).json()['access_token']}"}

    # 3. Empty state before any exam attempt
    empty_ov = client.get("/api/v1/analytics/overview", headers=s1_hdr)
    assert empty_ov.status_code == 200
    assert empty_ov.json()["has_data"] is False
    assert empty_ov.json()["summary"]["total_attempts"] == 0

    # 4. Taxonomy & Admin classification workflow (student blocked with 403)
    tax = client.get("/api/v1/analytics/taxonomy", headers=s1_hdr)
    assert tax.status_code == 200 and len(tax.json()) > 20
    assert client.get("/api/v1/analytics/unclassified", headers=s1_hdr).status_code == 403

    papers = client.get("/api/v1/exams/papers", headers=s1_hdr).json()
    paper_id = papers[0]["id"]

    # 5. Student 1 takes a CBT attempt and answers intentionally wrong on a topic to trigger weakness + recommendation
    start = client.post("/api/v1/cbt/attempts/start", json={"paper_id": paper_id}, headers=s1_hdr)
    assert start.status_code == 200
    att_id = start.json()["attempt_id"]

    db = SessionLocal()
    try:
        pqs = db.query(ExamPaperQuestion).filter(ExamPaperQuestion.paper_id == paper_id).order_by(ExamPaperQuestion.qno).all()
        first_sec = pqs[0].section_id
        active_pqs = [q for q in pqs if q.section_id == first_sec]
        # Pick a topic in the active section with >= 2 questions and answer them wrong
        by_t: dict[tuple[str, str], list[ExamPaperQuestion]] = {}
        for q in active_pqs:
            by_t.setdefault((q.section_id, q.topic), []).append(q)
        target_sec, target_topic = max(by_t.keys(), key=lambda k: len(by_t[k]))
        wrong_qnos = {q.qno: ("B" if q.correct_answer == "A" else "A") for q in by_t[(target_sec, target_topic)][:3]}
        right_qnos = {q.qno: q.correct_answer for q in active_pqs if q.qno not in wrong_qnos}
    finally:
        db.close()

    for qno, opt in wrong_qnos.items():
        r = client.put(
            f"/api/v1/cbt/attempts/{att_id}/responses/{qno}",
            json={"selected_option": opt, "is_marked_for_review": False, "time_spent_delta_sec": 25},
            headers=s1_hdr,
        )
        assert r.status_code == 200, r.text
    for qno, opt in list(right_qnos.items())[:10]:
        r = client.put(
            f"/api/v1/cbt/attempts/{att_id}/responses/{qno}",
            json={"selected_option": opt, "is_marked_for_review": False, "time_spent_delta_sec": 18},
            headers=s1_hdr,
        )
        assert r.status_code == 200, r.text

    sub = client.post(f"/api/v1/cbt/attempts/{att_id}/submit", headers=s1_hdr)
    assert sub.status_code == 200

    # 6. Verify QuestionPerformanceRecord, StudentTopicMastery, WeaknessRecord, and StudyRecommendation
    db = SessionLocal()
    try:
        qperf_cnt = db.query(QuestionPerformanceRecord).filter(QuestionPerformanceRecord.attempt_id == att_id).count()
        assert qperf_cnt == len(pqs)
        mast = db.query(StudentTopicMastery).filter(StudentTopicMastery.user_id == stu1_id).all()
        assert len(mast) > 0
        weak_recs = db.query(WeaknessRecord).filter(WeaknessRecord.attempt_id == att_id).all()
        assert len(weak_recs) >= 1
    finally:
        db.close()

    # 7. Verify Student Analytics Overview (real data, filters, recommendations)
    ov = client.get("/api/v1/analytics/overview", headers=s1_hdr)
    assert ov.status_code == 200
    data = ov.json()
    assert data["has_data"] is True
    assert data["summary"]["total_attempts"] == 1
    assert len(data["subject_performance"]) >= 1
    assert len(data["topic_accuracy"]) >= 1
    assert len(data["attempt_trends"]) == 1
    assert len(data["recommendations"]) >= 1

    rec_id = data["recommendations"][0]["id"]
    upd_rec = client.post(f"/api/v1/analytics/recommendations/{rec_id}/status?status=completed", headers=s1_hdr)
    assert upd_rec.status_code == 200 and upd_rec.json()["status"] == "completed"

    # Subject filter
    ov_filtered = client.get(f"/api/v1/analytics/overview?exam_id={paper_id}", headers=s1_hdr)
    assert ov_filtered.status_code == 200 and ov_filtered.json()["has_data"] is True

    # Student 2 isolation: must NOT see Student 1's performance data
    ov_s2 = client.get("/api/v1/analytics/overview", headers=s2_hdr)
    assert ov_s2.status_code == 200 and ov_s2.json()["has_data"] is False

    # 8. Adaptive Practice & Retest -> Mastery update
    prac = client.post(
        "/api/v1/practice/sessions/start",
        json={"mode": "retest", "topic": "Percentage", "source_attempt_id": att_id, "count": 6},
        headers=s1_hdr,
    )
    assert prac.status_code == 200
    sess = prac.json()
    assert len(sess["questions"]) >= 3
    # Verify progressive ordering (easy <= moderate <= difficult)
    diff_rank = {"easy": 0, "moderate": 1, "difficult": 2, "hard": 2}
    ranks = [diff_rank.get(q["difficulty"].lower(), 1) for q in sess["questions"]]
    assert ranks == sorted(ranks)

    # 9. Faculty batch analytics & cross-tenant isolation
    batch = client.post(
        "/api/v1/portal/batches",
        json={"name": "Intel Batch", "code": "INT-1", "faculty_user_id": fac_id},
        headers=adm_a_hdr,
    )
    assert batch.status_code == 201
    bid = batch.json()["id"]
    assert client.post(f"/api/v1/portal/batches/{bid}/enroll", json={"student_ids": [stu1_id]}, headers=adm_a_hdr).status_code == 200

    bperf = client.get(f"/api/v1/portal/batches/{bid}/performance", headers=fac_hdr)
    assert bperf.status_code == 200
    bp = bperf.json()
    assert bp["enrolled_students"] == 1
    assert bp["total_completed_attempts"] == 1
    assert "common_weak_topics" in bp and len(bp["common_weak_topics"]) >= 1
    assert bp["students"][0]["weak_topics"] >= 1

    # Cross-tenant admin must get 404
    assert client.get(f"/api/v1/portal/batches/{bid}/performance", headers=adm_b_hdr).status_code == 404

    # 10. Historical preservation: original attempt still exists
    db = SessionLocal()
    try:
        assert db.query(ExamAttempt).filter(ExamAttempt.id == att_id).first() is not None
    finally:
        db.close()


def test_post_e2e_mastery_aliases_and_fallback() -> None:
    from backend.analytics.engine import _classify_mastery_with_reason
    from backend.analytics.lessons_catalog import canonical_topic

    client = _setup_client()
    uid = uuid.uuid4().hex[:6]

    # 1. Mastery progression rules: retest >= 75% moves weak -> improving, NEVER proficient/mastered from practice alone
    st_w, r_w = _classify_mastery_with_reason(total_q=2, total_att=1, accuracy_pct=0.0, trend_delta_pct=0.0)
    assert st_w == "weak"
    st_imp, r_imp = _classify_mastery_with_reason(
        total_q=3, total_att=2, accuracy_pct=33.3, trend_delta_pct=100.0,
        practice_cnt=2, practice_acc=100.0, retest_cnt=1, retest_acc=100.0,
    )
    assert st_imp == "improving" and "100.0%" in r_imp
    st_no_mast, _ = _classify_mastery_with_reason(
        total_q=1, total_att=1, accuracy_pct=0.0, trend_delta_pct=0.0,
        practice_cnt=3, practice_acc=100.0, retest_cnt=2, retest_acc=100.0,
    )
    assert st_no_mast == "improving"  # Never proficient/mastered from practice alone

    # 2. Topic alias normalization
    assert canonical_topic("Ratio & Proportion") == "Ratio, Proportion & Mixture"
    assert canonical_topic("Profit & Loss") == "Profit, Loss & Discount"

    # 3. Register student & onboard admin for unclassified + coverage + Time & Work fallback
    inst = client.post(
        "/api/v1/portal/institutes/onboard",
        json={
            "institute_name": f"PostE2E {uid}",
            "slug": f"poste2e-{uid}",
            "admin_email": f"adm-{uid}@pe2e.test",
            "admin_name": "PE2E Admin",
            "admin_password": "Password123!",
        },
    )
    assert inst.status_code == 201
    adm_hdr = {"Authorization": f"Bearer {inst.json()['access_token']}"}
    stu = client.post(
        "/api/v1/portal/users",
        json={"email": f"stu-{uid}@pe2e.test", "full_name": "PE2E Stu", "password": "Password123!", "role": "student"},
        headers=adm_hdr,
    )
    assert stu.status_code == 201
    stu_hdr = {"Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': f'stu-{uid}@pe2e.test', 'password': 'Password123!'}).json()['access_token']}"}

    # Expanded curated lessons & coverage report
    res_list = client.get("/api/v1/analytics/resources", headers=stu_hdr)
    assert res_list.status_code == 200 and len(res_list.json()) >= 45
    cov = client.get("/api/v1/analytics/coverage-report", headers=stu_hdr)
    assert cov.status_code == 200 and cov.json()["curated_lessons_total"] >= 45

    # Time & Work fallback study package must succeed (200) instead of 422
    tw = client.post(
        "/api/v1/study/generate-topic",
        json={"topic": "Time & Work", "section_id": "quantitative_aptitude"},
        headers=stu_hdr,
    )
    assert tw.status_code == 200, tw.text
    pkg_id = tw.json()["id"]
    pkg_detail = client.get(f"/api/v1/study/packages/{pkg_id}", headers=stu_hdr)
    assert pkg_detail.status_code == 200
    assert "Structured Concept Lesson" in pkg_detail.json()["content"].get("source_mode", "")

    # Admin unclassified review & classify endpoint
    unc = client.get("/api/v1/analytics/unclassified?limit=5", headers=adm_hdr)
    assert unc.status_code == 200
    assert "summary" in unc.json() and "items" in unc.json()
    if unc.json()["items"]:
        item0 = unc.json()["items"][0]
        cls_res = client.post(
            "/api/v1/analytics/classify-question",
            json={
                "paper_id": item0["paper_id"],
                "qno": item0["qno"],
                "section_id": item0["section_id"],
                "subject": item0["subject"],
                "topic": "Series",
                "subtopic": "Number Series",
            },
            headers=adm_hdr,
        )
        assert cls_res.status_code == 200 and cls_res.json()["status"] == "classified"


def test_phase8a_coverage_aliases_and_dedup() -> None:
    from backend.analytics.engine import sync_learning_resources
    from backend.analytics.lessons_catalog import CURATED_LESSONS, canonical_topic
    from backend.core.models import LearningResource, ResourceTopicMapping, StudyRecommendation

    client = _setup_client()
    uid = uuid.uuid4().hex[:6]

    # 1. Verify all 55 curated lessons are complete
    assert len(CURATED_LESSONS) == 55
    for lesson in CURATED_LESSONS:
        assert lesson["concept_explanation"]
        assert len(lesson["formulas"]) >= 1
        assert len(lesson["worked_examples"]) >= 1
        assert len(lesson["common_mistakes"]) >= 1
        assert len(lesson["shortcuts"]) >= 1

    # 2. Verify alias mappings
    assert canonical_topic("LCM & HCF") == "Number System"
    assert canonical_topic("Mensuration 2D") == "Mensuration"
    assert canonical_topic("Mensuration 3D") == "Mensuration"
    assert canonical_topic("Partnership") == "Ratio, Proportion & Mixture"
    assert canonical_topic("Height & Distance") == "Trigonometry"

    # 3. Register student and inspect coverage report
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": f"p8a-{uid}@test.local", "full_name": "P8A Student", "password": "Password123!"},
    )
    assert reg.status_code == 201
    hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    cov = client.get("/api/v1/analytics/coverage-report", headers=hdr)
    assert cov.status_code == 200
    c = cov.json()
    assert c["curated_lessons_total"] == 55
    assert c["coverage_pct"] >= 95.0
    assert "General" not in c["topics_with_direct_lesson"]
    assert "General" not in c["uncovered_topics"]
    assert c["topics_covered_via_alias_count"] >= 5
    assert c["duplicate_resource_ids"] == []
    assert c["invalid_or_missing_mappings"] == []

    # 4. Simulate legacy res_computer_basics duplicate + StudyRecommendation & verify safe idempotent cleanup
    db = SessionLocal()
    try:
        if not db.get(LearningResource, "res_computer_basics"):
            db.add(
                LearningResource(
                    id="res_computer_basics",
                    subject="Computer Knowledge",
                    section_id="computer_knowledge",
                    topic="Networking & Internet",
                    subtopic="OSI Layers & Protocols",
                    title="Legacy Networking",
                    resource_type="lesson",
                    concept_explanation="Legacy",
                )
            )
            db.flush()
        rec_id = f"rec_{uid}"
        db.add(
            StudyRecommendation(
                id=rec_id,
                tenant_id=1,
                user_id=reg.json()["user"]["id"],
                resource_id="res_computer_basics",
                section_id="computer_knowledge",
                topic="Networking & Internet",
            )
        )
        db.commit()

        sync_learning_resources(db)
        sync_learning_resources(db)  # Idempotent second run

        assert db.get(LearningResource, "res_computer_basics") is None
        assert db.get(LearningResource, "res_comp_network") is not None
        repointed = db.get(StudyRecommendation, rec_id)
        assert repointed is not None and repointed.resource_id == "res_comp_network"
        assert db.query(ResourceTopicMapping).filter(ResourceTopicMapping.resource_id == "res_computer_basics").count() == 0
    finally:
        db.close()

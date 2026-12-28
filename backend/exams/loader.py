"""Versioned exam configuration loader and read-only V2 mock paper seeder."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.core.models import ExamConfigVersion, ExamPaper, ExamPaperQuestion, Tenant


def ensure_default_tenant(db: Session) -> Tenant:
    t = db.query(Tenant).filter(Tenant.slug == settings.default_tenant_slug).first()
    if not t:
        t = Tenant(name="OMEGA SRI B2C", slug=settings.default_tenant_slug, plan="b2c", is_active=True)
        db.add(t)
        db.commit()
        db.refresh(t)
    return t


def sync_exam_configs(db: Session, configs_dir: Path | None = None) -> int:
    cdir = configs_dir or (settings.engine_root / "config" / "exam_configs")
    count = 0
    for jf in sorted(cdir.glob("*.json")):
        data = json.loads(jf.read_text(encoding="utf-8"))
        cid = data["config_id"]
        existing = db.get(ExamConfigVersion, cid)
        title = f"{data['exam_name']} {data['tier']} ({data['paper_code']}) v{data['version']}"
        if not existing:
            db.add(
                ExamConfigVersion(
                    config_id=cid,
                    version=data["version"],
                    paper_code=data["paper_code"],
                    title=title,
                    config_json=json.dumps(data, ensure_ascii=False),
                    is_active=True,
                )
            )
            count += 1
        else:
            existing.config_json = json.dumps(data, ensure_ascii=False)
            existing.title = title
    db.commit()
    return count


def _import_paper_json(
    db: Session,
    json_path: Path,
    paper_id: str,
    config_id: str,
    tier: str,
    paper_code: str,
    title: str,
    total_marks: float,
) -> bool:
    if db.get(ExamPaper, paper_id):
        return False
    raw = json.loads(json_path.read_text(encoding="utf-8"))
    qs = raw.get("questions", [])
    paper = ExamPaper(
        id=paper_id,
        tenant_id=None,
        config_id=config_id,
        tier=tier,
        paper_code=paper_code,
        mock_number=int(raw.get("mock_number", 1)),
        title=title,
        seed=raw.get("seed"),
        source_json_path=str(json_path.relative_to(settings.engine_root)),
        total_questions=len(qs),
        total_marks=total_marks,
    )
    db.add(paper)
    for idx, q in enumerate(qs, 1):
        qno = int(q.get("qno") or q.get("question_number") or idx)
        sec_id = q.get("section") or q.get("module") or "general"
        tbl = q.get("table_json")
        diag = q.get("diagram_spec")
        db.add(
            ExamPaperQuestion(
                paper_id=paper_id,
                qno=qno,
                section_id=sec_id,
                topic=q.get("topic") or "General",
                subtopic=q.get("subtopic") or "General",
                archetype=q.get("archetype") or "general",
                difficulty=q.get("difficulty") or "moderate",
                question_type=q.get("question_type") or "mcq",
                group_id=q.get("group_id") or q.get("passage_group_id"),
                group_type=q.get("group_type"),
                passage_text=q.get("passage_text"),
                question_text=q["question_text"],
                option_a=q["option_a"],
                option_b=q["option_b"],
                option_c=q["option_c"],
                option_d=q["option_d"],
                correct_answer=q["correct_answer"],
                detailed_explanation=q.get("detailed_explanation") or "",
                table_json=json.dumps(tbl, ensure_ascii=False) if isinstance(tbl, (dict, list)) else tbl,
                diagram_spec_json=json.dumps(diag, ensure_ascii=False) if isinstance(diag, dict) else diag,
                estimated_solving_time_sec=int(q.get("estimated_solving_time_sec") or 45),
            )
        )
    db.commit()
    return True


def seed_existing_omega_papers(db: Session) -> int:
    """Seed read-only V2 Tier-I & Tier-II mock JSONs into exam_papers."""
    root = settings.engine_root
    added = 0

    # Tier-I Series 1 (Mocks 01..10)
    for jf in sorted((root / "output" / "mock_papers").glob("SSC_CGL_MOCK_TEST_*.json")):
        num = int(jf.stem.split("_")[-1])
        if _import_paper_json(
            db, jf,
            paper_id=f"tier1_s1_mock_{num:02d}",
            config_id="ssc_cgl_tier1_2026_v1",
            tier="Tier-I",
            paper_code="TIER1",
            title=f"SSC CGL Tier-I · Series 1 Mock {num:02d}",
            total_marks=200.0,
        ):
            added += 1

    # Tier-I Series 2 (Mocks 01..10)
    s2_dir = root / "output" / "omega_series_2" / "forest_ochre" / "mock_papers"
    if s2_dir.exists():
        for jf in sorted(s2_dir.glob("SSC_CGL_MOCK_TEST_*.json")):
            num = int(jf.stem.split("_")[-1])
            if _import_paper_json(
                db, jf,
                paper_id=f"tier1_s2_mock_{num:02d}",
                config_id="ssc_cgl_tier1_2026_v1",
                tier="Tier-I",
                paper_code="TIER1",
                title=f"SSC CGL Tier-I · OMEGA Series 2 Mock {num:02d}",
                total_marks=200.0,
            ):
                added += 1

    # Tier-II Paper-I (Mocks 01..02)
    t2_dir = root / "output" / "omega_tier2" / "forest_ochre" / "mock_papers"
    if t2_dir.exists():
        for jf in sorted(t2_dir.glob("OMEGA_TIER2_MOCK_TEST_*.json")):
            num = int(jf.stem.split("_")[-1])
            if _import_paper_json(
                db, jf,
                paper_id=f"tier2_p1_mock_{num:02d}",
                config_id="ssc_cgl_tier2_paper1_2026_v1",
                tier="Tier-II",
                paper_code="TIER2_P1",
                title=f"SSC CGL Tier-II (Paper-I) · OMEGA Mock {num:02d}",
                total_marks=450.0,
            ):
                added += 1

    return added

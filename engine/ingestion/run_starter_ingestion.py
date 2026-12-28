"""Run Phase 2–3 starter ingestion and build data/source_registry.json + data/question_bank.db."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parents[2]
WORKSPACE_ROOT = ENGINE_ROOT.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from engine.extraction.pdf_extractors import (
    extract_2026_pyq,
    extract_rankiq_2024,
    extract_reference_mock,
)
from engine.ingestion.db import QuestionBankDB
from engine.ingestion.source_registry import build_source_registry, update_source_status

STARTER_TASKS = [
    ("sample/ssc-cgl-mock-test1-en.pdf", "reference", None),
    ("SSC_CGL_2026_Tier-1_English_Comprehension_PYQ_English_Medium.pdf", "2026_pyq", "english"),
    ("SSC_CGL_2026_Tier-1_General_Awareness_PYQ_English_Medium.pdf", "2026_pyq", "general_awareness"),
    ("SSC_CGL_2026_Tier-1_Quantitative_Aptitude_PYQ_English_Medium.pdf", "2026_pyq", "quantitative_aptitude"),
    ("SSC_CGL_2026_Tier-1_Reasoning_PYQ_English_Medium.pdf", "2026_pyq", "reasoning"),
    ("SSC_CGL_PRE_2024_General_Awareness(English)_Hard_To_Easy.pdf", "rankiq_2024", "general_awareness"),
    ("SSC_CGL_PRE_2024_Maths(English)_Hard_To_Easy_RankiQSSC.pdf", "rankiq_2024", "quantitative_aptitude"),
    ("SSC_CGL_PRE_2024_Reasoning(English)_Hard_To_Easy_RankiQSSC.pdf", "rankiq_2024", "reasoning"),
]


def main() -> None:
    registry_path = ENGINE_ROOT / "data" / "source_registry.json"
    db_path = ENGINE_ROOT / "data" / "question_bank.db"

    records = build_source_registry(WORKSPACE_ROOT, registry_path)
    print(f"Cataloged {len(records)} PDFs in {registry_path}")

    by_rel = {r["local_file"]: r for r in records}
    db = QuestionBankDB(db_path)
    db.upsert_sources(records)

    summary = []
    for rel_path, kind, section in STARTER_TASKS:
        rec = by_rel[rel_path]
        src_id = rec["source_id"]
        pdf_path = WORKSPACE_ROOT / rel_path
        print(f"Extracting [{kind}] {rel_path} ...")

        if kind == "reference":
            parsed, rejected = extract_reference_mock(pdf_path, src_id)
        elif kind == "2026_pyq":
            parsed, rejected = extract_2026_pyq(pdf_path, src_id, section)
        else:
            parsed, rejected = extract_rankiq_2024(pdf_path, src_id, section)

        inserted, skipped_dup = db.insert_questions(parsed)
        db.log_rejections(rejected)

        stats = {
            "parsed_candidates": len(parsed),
            "inserted": inserted,
            "skipped_dup": skipped_dup,
            "rejected": len(rejected),
        }
        update_source_status(registry_path, src_id, "extracted_starter", stats)
        summary.append((rel_path, stats))
        print(f"  -> {stats}")

    # Sync updated statuses into SQLite sources table
    updated_records = json.loads(registry_path.read_text(encoding="utf-8"))
    db.upsert_sources(updated_records)

    counts = db.get_section_counts()
    print("\n=== QUESTION BANK SECTION SUMMARY ===")
    print(json.dumps(counts, indent=2))
    db.close()


if __name__ == "__main__":
    main()


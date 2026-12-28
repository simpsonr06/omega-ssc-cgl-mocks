"""Source registry builder and manager for SSC CGL Mock Engine."""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

STARTER_FILENAMES = {
    "sample/ssc-cgl-mock-test1-en.pdf",
    "SSC_CGL_2026_Tier-1_English_Comprehension_PYQ_English_Medium.pdf",
    "SSC_CGL_2026_Tier-1_General_Awareness_PYQ_English_Medium.pdf",
    "SSC_CGL_2026_Tier-1_Quantitative_Aptitude_PYQ_English_Medium.pdf",
    "SSC_CGL_2026_Tier-1_Reasoning_PYQ_English_Medium.pdf",
    "SSC_CGL_PRE_2024_General_Awareness(English)_Hard_To_Easy.pdf",
    "SSC_CGL_PRE_2024_Maths(English)_Hard_To_Easy_RankiQSSC.pdf",
    "SSC_CGL_PRE_2024_Reasoning(English)_Hard_To_Easy_RankiQSSC.pdf",
}


def _infer_metadata(rel_path: str) -> dict[str, Any]:
    name = Path(rel_path).name
    low = name.lower()

    # Language detection from filename
    if "hindi" in low and ("eng_" in low or "english" in low):
        lang = "bilingual_en_hi"
    elif "hindi" in low:
        lang = "hi"
    else:
        lang = "en"

    # Year detection
    years = re.findall(r"(20\d{2})", name)
    exam_year = int(years[-1]) if years else None

    # Publisher / Source type / Reliability
    if rel_path == "sample/ssc-cgl-mock-test1-en.pdf":
        publisher = "Abhishek Explained (Reference Sample)"
        source_type = "mock_paper_reference"
        reliability = "C"
        copyright_note = "Reference visual/structural blueprint only; do not copy stems or branding."
    elif "rankmitra" in low or "rankiq" in low or "pyq" in low or "all shift" in low or "40 sets" in low or "8 papers" in low or "solved_papers" in low:
        publisher = "RankMitra" if "rankmitra" in low else ("RankiQSSC" if "rankiq" in low else "PYQ Compilation")
        source_type = "pyq_compilation"
        reliability = "B"
        copyright_note = "Verified PYQ compilation; use for trend analysis and concept modeling."
    elif "inspector_baba" in low or "neetu" in low or "parmar" in low or "redbook" in low or "playbook" in low or "e-book" in low or "ebook" in low or "smart book" in low:
        publisher = "Coaching / Prep Publication"
        source_type = "study_book"
        reliability = "C"
        copyright_note = "Third-party prep material; do not redistribute verbatim."
    else:
        publisher = "Educational Compilation"
        source_type = "secondary_notes"
        reliability = "D"
        copyright_note = "Supplementary reference material; verify facts before use."

    is_starter = rel_path in STARTER_FILENAMES
    return {
        "source_id": re.sub(r"[^a-z0-9]+", "_", low).strip("_")[:64],
        "title": Path(rel_path).stem,
        "publisher": publisher,
        "examination_year": exam_year,
        "shift": "multiple_shifts" if ("shift" in low or "hard_to_easy" in low or "pyq" in low) else None,
        "source_type": source_type,
        "language": lang,
        "local_file": rel_path,
        "url": None,
        "verification_date": date.today().isoformat(),
        "reliability_level": reliability,
        "copyright_restrictions": copyright_note,
        "extraction_status": "pending_starter" if is_starter else "cataloged_deferred",
    }


def build_source_registry(workspace_root: Path, output_path: Path) -> list[dict[str, Any]]:
    pdfs = sorted(workspace_root.glob("*.pdf")) + sorted((workspace_root / "sample").glob("*.pdf"))
    records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for pdf in pdfs:
        rel = pdf.relative_to(workspace_root).as_posix()
        rec = _infer_metadata(rel)
        base_id = rec["source_id"]
        idx = 2
        while rec["source_id"] in seen_ids:
            rec["source_id"] = f"{base_id}_{idx}"
            idx += 1
        seen_ids.add(rec["source_id"])
        rec["file_size_bytes"] = pdf.stat().st_size
        records.append(rec)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    return records


def update_source_status(registry_path: Path, source_id: str, status: str, stats: dict[str, Any] | None = None) -> None:
    records = json.loads(registry_path.read_text(encoding="utf-8"))
    for r in records:
        if r["source_id"] == source_id:
            r["extraction_status"] = status
            if stats is not None:
                r["extraction_stats"] = stats
            break
    registry_path.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")


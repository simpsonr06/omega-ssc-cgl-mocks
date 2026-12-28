"""Multi-format ingestion adapters (CSV, JSON, TXT, DOCX) for the question bank."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any

from docx import Document

from engine.classification.classifier import classify_question


def ingest_json_questions(path: Path, source_id: str) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    items = data if isinstance(data, list) else data.get("questions", [])
    out: list[dict[str, Any]] = []
    for idx, q in enumerate(items, 1):
        sec = q["section"]
        cls = classify_question(sec, q["question_text"])
        out.append({**cls, **q, "question_id": q.get("question_id") or f"{source_id}_json_{idx}", "source_id": source_id})
    return out


def ingest_csv_questions(path: Path, source_id: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader, 1):
            sec = row["section"].strip().lower()
            cls = classify_question(sec, row["question_text"])
            out.append({
                **cls,
                "question_id": row.get("question_id") or f"{source_id}_csv_{idx}",
                "section": sec,
                "question_text": row["question_text"].strip(),
                "option_a": row["option_a"].strip(),
                "option_b": row["option_b"].strip(),
                "option_c": row["option_c"].strip(),
                "option_d": row["option_d"].strip(),
                "correct_answer": row["correct_answer"].strip().upper(),
                "detailed_explanation": row.get("detailed_explanation", "").strip() or None,
                "difficulty": row.get("difficulty") or cls["difficulty"],
                "source_id": source_id,
                "original_or_transformed": row.get("original_or_transformed", "original_pyq"),
                "verification_status": row.get("verification_status", "verified"),
            })
    return out


def ingest_txt_or_docx(path: Path, source_id: str, section: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if path.suffix.lower() == ".docx":
        doc = Document(str(path))
        text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    else:
        text = path.read_text(encoding="utf-8", errors="replace")

    blocks = re.split(r"(?m)^Q\s*\d+[\.\)]\s*", text)
    parsed: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for idx, blk in enumerate(blocks[1:], 1):
        m = re.search(
            r"(?s)(.*?)\(A\)\s*(.*?)\(B\)\s*(.*?)\(C\)\s*(.*?)\(D\)\s*(.*?)(?:Answer:\s*\(?([A-D])\)?|$)",
            blk,
        )
        if not m or not m.group(6):
            rejected.append({"source_id": source_id, "raw_ref": f"Q{idx}", "section": section, "reason": "incomplete_txt_docx_block", "raw_snippet": blk[:250]})
            continue
        stem = m.group(1).strip()
        cls = classify_question(section, stem)
        parsed.append({
            **cls,
            "question_id": f"{source_id}_doc_{idx}",
            "section": section,
            "question_text": stem,
            "option_a": m.group(2).strip(),
            "option_b": m.group(3).strip(),
            "option_c": m.group(4).strip(),
            "option_d": m.group(5).strip(),
            "correct_answer": m.group(6).upper(),
            "source_id": source_id,
            "original_or_transformed": "original_pyq",
            "verification_status": "verified",
        })
    return parsed, rejected


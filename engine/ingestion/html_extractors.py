"""Step 2: HTML PYQ Extractor for 2024-2026 web-saved compilations in new collection/."""
from __future__ import annotations

import base64
import json
import re
import sqlite3
import sys
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

ENGINE_ROOT = Path(__file__).resolve().parents[2]
WORKSPACE_ROOT = ENGINE_ROOT.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from engine.classification.classifier import classify_question, sanitize_english_text
from engine.ingestion.db import QuestionBankDB, compute_concept_fingerprint, compute_similarity_fingerprint

IDX_TO_ANS = {0: "A", 1: "B", 2: "C", 3: "D"}


def _infer_section(filename: str) -> str:
    low = filename.lower()
    if "english" in low:
        return "english"
    if "gk" in low or "gs" in low or "general" in low:
        return "general_awareness"
    if "math" in low or "quant" in low:
        return "quantitative_aptitude"
    if "reason" in low:
        return "reasoning"
    return "general_awareness"


def _extract_img_assets(html_snippet: str, asset_dir: Path, prefix: str, html_parent: Path) -> tuple[list[str], bool]:
    """Save valid base64 or local _files/ images; return (saved_paths, has_broken_img)."""
    if "<img" not in html_snippet.lower():
        return [], False
    soup = BeautifulSoup(html_snippet, "html.parser")
    saved: list[str] = []
    broken = False
    for idx, img in enumerate(soup.find_all("img")):
        src = (img.get("src") or "").strip()
        if not src or src.startswith("${"):
            continue
        if src.startswith("data:image/"):
            m = re.match(r"data:image/([a-zA-Z0-9+]+);base64,(.+)", src, re.S)
            if not m:
                broken = True
                continue
            ext = m.group(1).lower().replace("jpeg", "jpg")
            try:
                raw = base64.b64decode(m.group(2), validate=False)
                asset_dir.mkdir(parents=True, exist_ok=True)
                out_f = asset_dir / f"{prefix}_{idx}.{ext}"
                out_f.write_bytes(raw)
                saved.append(str(out_f.relative_to(ENGINE_ROOT)))
            except Exception:
                broken = True
        elif not src.startswith("http"):
            local_p = html_parent / src
            if local_p.exists():
                saved.append(str(local_p))
            else:
                broken = True
        else:
            broken = True  # Remote URL cannot be resolved offline
    return saved, broken


def parse_html_file(html_path: Path, exam_year: int, source_id: str, asset_dir: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    section = _infer_section(html_path.name)
    txt = html_path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(txt, "html.parser")

    parsed: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    q_idx = 0

    for sc in soup.find_all("script"):
        st = (sc.string or "").strip()
        if not st.startswith("["):
            continue
        try:
            data = json.loads(st)
        except Exception:
            continue
        if not isinstance(data, list):
            continue

        for ch in data:
            if not isinstance(ch, dict):
                continue
            ch_name = ch.get("name") or "General"
            for tp in ch.get("topics", []):
                tp_name = tp.get("name") or ch_name
                for qobj in tp.get("qs", []):
                    q_idx += 1
                    raw_q = qobj.get("q")
                    raw_opts = qobj.get("o")
                    ans_i = qobj.get("a")

                    if not raw_q or not isinstance(raw_opts, list) or len(raw_opts) != 4:
                        rejected.append({
                            "source_id": source_id,
                            "raw_ref": f"{html_path.name}#Q{q_idx}",
                            "section": section,
                            "reason": "image_only_no_text_stem" if qobj.get("i") or qobj.get("h") else "missing_text_or_options",
                            "raw_snippet": str({k: v for k, v in qobj.items() if k not in ("i", "x")})[:250],
                        })
                        continue

                    if ans_i not in IDX_TO_ANS:
                        rejected.append({
                            "source_id": source_id,
                            "raw_ref": f"{html_path.name}#Q{q_idx}",
                            "section": section,
                            "reason": "invalid_answer_index",
                            "raw_snippet": str(raw_q)[:250],
                        })
                        continue

                    imgs, broken_img = _extract_img_assets(str(raw_q), asset_dir, f"{source_id}_{q_idx}", html_path.parent)
                    if broken_img:
                        rejected.append({
                            "source_id": source_id,
                            "raw_ref": f"{html_path.name}#Q{q_idx}",
                            "section": section,
                            "reason": "broken_or_remote_image",
                            "raw_snippet": str(raw_q)[:250],
                        })
                        continue

                    stem = sanitize_english_text(BeautifulSoup(str(raw_q), "html.parser").get_text(" ")) or ""
                    opts = [sanitize_english_text(BeautifulSoup(str(o), "html.parser").get_text(" ")) or "" for o in raw_opts]
                    if len(stem) < 10 or any(not o for o in opts) or len({o.lower() for o in opts}) < 4:
                        rejected.append({
                            "source_id": source_id,
                            "raw_ref": f"{html_path.name}#Q{q_idx}",
                            "section": section,
                            "reason": "empty_or_duplicate_options_after_sanitize",
                            "raw_snippet": stem[:250],
                        })
                        continue

                    exp = sanitize_english_text(BeautifulSoup(str(qobj.get("e") or ""), "html.parser").get_text("\n"))
                    shift_info = qobj.get("s")
                    cls = classify_question(section, stem, chapter_hint=f"{ch_name} {tp_name}")

                    parsed.append({
                        **cls,
                        "question_id": f"{source_id}_h{q_idx:05d}",
                        "section": section,
                        "question_text": stem,
                        "option_a": opts[0],
                        "option_b": opts[1],
                        "option_c": opts[2],
                        "option_d": opts[3],
                        "correct_answer": IDX_TO_ANS[ans_i],
                        "detailed_explanation": exp if exp and len(exp) >= 15 else None,
                        "source_id": source_id,
                        "original_or_transformed": "original_pyq",
                        "verification_status": "verified",
                        "source_type": "reference_pyq",
                        "source_name": html_path.name,
                        "source_year": exam_year,
                        "source_shift": shift_info,
                        "verified_by": "v2_html_ingestor",
                        "question_type": "diagram" if imgs else "mcq",
                        "content_hash": compute_similarity_fingerprint(stem),
                        "explanation_status": "verified" if (exp and len(exp) >= 15) else "pending",
                        "metadata_json": {"shift": shift_info, "chapter": ch_name, "topic_hint": tp_name, "images": imgs},
                    })

    if q_idx == 0:
        rejected.append({
            "source_id": source_id,
            "raw_ref": html_path.name,
            "section": section,
            "reason": "shift_image_or_unsupported_js_layout",
            "raw_snippet": html_path.name,
        })
    return parsed, rejected


def run_html_ingestion() -> dict[str, Any]:
    nc_root = WORKSPACE_ROOT / "new collection"
    reg_path = ENGINE_ROOT / "data" / "source_registry.json"
    db_path = ENGINE_ROOT / "data" / "question_bank.db"
    asset_dir = ENGINE_ROOT / "data" / "assets" / "html_pyq"

    records = json.loads(reg_path.read_text(encoding="utf-8"))
    by_rel = {r["local_file"]: r for r in records}
    db = QuestionBankDB(db_path)

    breakdown: dict[str, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: {"parsed": 0, "inserted": 0, "rejected": 0, "has_explanation": 0}))
    now = datetime.now(timezone.utc).isoformat()

    for yr_str in ("2024", "2025", "2026"):
        yr_dir = nc_root / yr_str
        if not yr_dir.exists():
            continue
        yr = int(yr_str)
        for hf in sorted(yr_dir.rglob("*.html")):
            rel = "new collection/" + hf.relative_to(nc_root).as_posix()
            sid = re.sub(r"[^a-z0-9]+", "_", hf.name.lower()).strip("_")[:64]
            if rel not in by_rel:
                rec = {
                    "source_id": sid,
                    "title": hf.stem,
                    "publisher": "SSC_RESTART (Web-Saved HTML PYQ)",
                    "examination_year": yr,
                    "shift": "chapter_or_shift_wise",
                    "source_type": "pyq_compilation",
                    "language": "en",
                    "local_file": rel,
                    "url": None,
                    "verification_date": date.today().isoformat(),
                    "reliability_level": "B",
                    "copyright_restrictions": "Web-saved PYQ compilation; use for trend analysis and verified bank selection.",
                    "extraction_status": "extracted_html_v2",
                    "file_size_bytes": hf.stat().st_size,
                }
                records.append(rec)
                by_rel[rel] = rec
            else:
                sid = by_rel[rel]["source_id"]
                by_rel[rel]["extraction_status"] = "extracted_html_v2"

            db.upsert_sources([by_rel[rel]])
            parsed, rejected = parse_html_file(hf, yr, sid, asset_dir)

            # Insert with V2 provenance columns
            inserted = 0
            for q in parsed:
                fp = compute_similarity_fingerprint(q["question_text"])
                cfp = compute_concept_fingerprint(q["section"], q["topic"], q.get("archetype", ""), q["question_text"])
                try:
                    db.conn.execute(
                        """
                        INSERT INTO questions (
                            question_id, section, subject, topic, subtopic, archetype,
                            question_text, option_a, option_b, option_c, option_d,
                            correct_answer, detailed_explanation, difficulty, difficulty_basis,
                            estimated_solving_time_sec, source_id, original_or_transformed,
                            verification_status, date_added, similarity_fingerprint, concept_fingerprint,
                            source_type, source_name, source_year, source_shift, verified_by,
                            question_type, content_hash, explanation_status, metadata_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            q["question_id"], q["section"], q["subject"], q["topic"], q["subtopic"], q["archetype"],
                            q["question_text"], q["option_a"], q["option_b"], q["option_c"], q["option_d"],
                            q["correct_answer"], q["detailed_explanation"], q["difficulty"], q["difficulty_basis"],
                            q["estimated_solving_time_sec"], q["source_id"], q["original_or_transformed"],
                            q["verification_status"], now, fp, cfp,
                            q["source_type"], q["source_name"], q["source_year"], q["source_shift"], q["verified_by"],
                            q["question_type"], q["content_hash"], q["explanation_status"], json.dumps(q["metadata_json"]),
                        ),
                    )
                    inserted += 1
                except sqlite3.IntegrityError:
                    pass
            db.conn.commit()
            db.log_rejections(rejected)

            sec = _infer_section(hf.name)
            b = breakdown[yr_str][sec]
            b["parsed"] += len(parsed)
            b["inserted"] += inserted
            b["rejected"] += len(rejected)
            b["has_explanation"] += sum(1 for q in parsed if q.get("detailed_explanation"))

    reg_path.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    db.close()
    return {yr: dict(secs) for yr, secs in breakdown.items()}


if __name__ == "__main__":
    res = run_html_ingestion()
    print(json.dumps(res, indent=2))


"""Sanitize text and re-run classification across all rows in question_bank.db."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parents[2]
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from engine.classification.classifier import classify_question, sanitize_english_text
from engine.ingestion.db import compute_concept_fingerprint, compute_similarity_fingerprint


def main() -> None:
    db_path = ENGINE_ROOT / "data" / "question_bank.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    rows = conn.execute("SELECT * FROM questions").fetchall()
    updated = 0
    for r in rows:
        q_text = sanitize_english_text(r["question_text"]) or ""
        opt_a = sanitize_english_text(r["option_a"]) or ""
        opt_b = sanitize_english_text(r["option_b"]) or ""
        opt_c = sanitize_english_text(r["option_c"]) or ""
        opt_d = sanitize_english_text(r["option_d"]) or ""
        exp = sanitize_english_text(r["detailed_explanation"])
        trick = sanitize_english_text(r["shortcut_method"])
        cm = sanitize_english_text(r["common_mistake"])
        passage = sanitize_english_text(r["passage_text"])

        meta = json.loads(r["metadata_json"]) if r["metadata_json"] else {}
        right_pct = meta.get("attempted_right_pct")
        chapter_hint = meta.get("chapter")

        cls = classify_question(r["section"], q_text, chapter_hint=chapter_hint, right_pct=right_pct)
        fp = compute_similarity_fingerprint(q_text)
        cfp = compute_concept_fingerprint(r["section"], cls["topic"], cls["archetype"], q_text)

        conn.execute(
            """
            UPDATE questions SET
                question_text=?, option_a=?, option_b=?, option_c=?, option_d=?,
                detailed_explanation=?, shortcut_method=?, common_mistake=?, passage_text=?,
                subject=?, topic=?, subtopic=?, archetype=?, difficulty=?,
                difficulty_basis=?, estimated_solving_time_sec=?,
                similarity_fingerprint=?, concept_fingerprint=?
            WHERE question_id=?
            """,
            (
                q_text, opt_a, opt_b, opt_c, opt_d,
                exp, trick, cm, passage,
                cls["subject"], cls["topic"], cls["subtopic"], cls["archetype"], cls["difficulty"],
                cls["difficulty_basis"], cls["estimated_solving_time_sec"],
                fp, cfp, r["question_id"],
            ),
        )
        updated += 1

    conn.commit()
    sample = conn.execute(
        "SELECT question_id, topic, subtopic, difficulty FROM questions WHERE question_id='ssc_cgl_pre_2024_maths_english_hard_to_easy_rankiqssc_pdf_q0001'"
    ).fetchone()
    print(f"Re-cleaned and re-classified {updated} questions.")
    print("Sample Q1 check:", dict(sample) if sample else None)
    conn.close()


if __name__ == "__main__":
    main()


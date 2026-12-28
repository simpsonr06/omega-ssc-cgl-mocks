"""Phase 2: Non-destructive V2 database backup and schema migration."""
from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path

V2_QUESTION_COLUMNS = [
    ("source_type", "TEXT DEFAULT 'pyq'"),
    ("source_name", "TEXT"),
    ("source_year", "INTEGER"),
    ("source_shift", "TEXT"),
    ("verified_by", "TEXT DEFAULT 'v1_pipeline'"),
    ("question_type", "TEXT DEFAULT 'mcq'"),
    ("generator_id", "TEXT"),
    ("content_hash", "TEXT"),
    ("explanation_status", "TEXT DEFAULT 'pending'"),
    ("group_id", "TEXT"),
]

QUESTION_GROUPS_SQL = """
CREATE TABLE IF NOT EXISTS question_groups (
    group_id TEXT PRIMARY KEY,
    group_type TEXT NOT NULL CHECK (group_type IN ('grouped_di', 'grouped_cloze', 'reading_comprehension')),
    section TEXT NOT NULL,
    title TEXT,
    shared_text TEXT,
    chart_spec_json TEXT,
    table_json TEXT,
    source_type TEXT DEFAULT 'generated',
    source_name TEXT,
    verification_status TEXT DEFAULT 'verified',
    created_at TEXT NOT NULL
);
"""


def backup_database(db_path: Path) -> Path:
    backup_path = db_path.with_name("question_bank_v1_backup.db")
    if not backup_path.exists():
        shutil.copy2(db_path, backup_path)
    return backup_path


def migrate_v2(db_path: Path) -> dict[str, int]:
    backup_path = backup_database(db_path)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("BEGIN")
        existing_cols = {r[1] for r in conn.execute("PRAGMA table_info(questions)").fetchall()}
        added_cols = 0
        for col_name, col_def in V2_QUESTION_COLUMNS:
            if col_name not in existing_cols:
                conn.execute(f"ALTER TABLE questions ADD COLUMN {col_name} {col_def}")
                added_cols += 1

        conn.execute(QUESTION_GROUPS_SQL)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_questions_source_type ON questions(source_type)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_questions_content_hash ON questions(content_hash)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_questions_group_id ON questions(group_id)")

        # Backfill V2 provenance columns for existing 7,129 rows
        rows = conn.execute(
            """
            SELECT q.question_id, q.original_or_transformed, q.similarity_fingerprint,
                   q.detailed_explanation, q.table_json, q.diagram_spec, q.passage_group_id,
                   q.metadata_json, s.title AS src_title, s.source_type AS src_type,
                   s.examination_year, s.reliability_level
            FROM questions q
            JOIN sources s ON q.source_id = s.source_id
            """
        ).fetchall()

        updated = 0
        for r in rows:
            meta = json.loads(r["metadata_json"]) if r["metadata_json"] else {}
            if r["original_or_transformed"] == "original_pyq":
                stype = "official_pyq" if r["reliability_level"] == "A" else "reference_pyq"
            elif r["original_or_transformed"] == "reference_mock":
                stype = "reference_mock"
            else:
                stype = "generated"

            qtype = "mcq"
            if r["diagram_spec"]:
                qtype = "diagram"
            elif r["table_json"]:
                qtype = "di"
            elif r["passage_group_id"]:
                qtype = "grouped_passage"

            exp_status = "verified" if (r["detailed_explanation"] and len(r["detailed_explanation"].strip()) >= 15) else "pending"
            conn.execute(
                """
                UPDATE questions SET
                    source_type = ?,
                    source_name = ?,
                    source_year = ?,
                    source_shift = ?,
                    verified_by = ?,
                    question_type = ?,
                    content_hash = ?,
                    explanation_status = ?,
                    group_id = COALESCE(group_id, passage_group_id)
                WHERE question_id = ?
                """,
                (
                    stype,
                    r["src_title"],
                    r["examination_year"],
                    meta.get("shift"),
                    "v1_extraction_gate",
                    qtype,
                    r["similarity_fingerprint"],
                    exp_status,
                    r["question_id"],
                ),
            )
            updated += 1

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return {"backup_created": 1 if backup_path.exists() else 0, "added_columns": added_cols, "backfilled_rows": updated}


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    res = migrate_v2(root / "data" / "question_bank.db")
    print("V2 migration result:", res)


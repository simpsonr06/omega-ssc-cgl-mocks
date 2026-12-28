"""Isolated SQLite database schema and persistence for SSC CGL Tier-II."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TIER2_SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS tier2_sources (
    source_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    local_file TEXT NOT NULL,
    module_coverage TEXT NOT NULL,
    reliability_level TEXT NOT NULL,
    extraction_status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tier2_questions (
    question_id TEXT PRIMARY KEY,
    module TEXT NOT NULL CHECK (module IN (
        'mathematical_abilities',
        'reasoning',
        'english',
        'general_awareness',
        'computer_knowledge'
    )),
    topic TEXT NOT NULL,
    subtopic TEXT,
    archetype TEXT,
    question_type TEXT DEFAULT 'mcq',
    question_text TEXT NOT NULL,
    option_a TEXT NOT NULL,
    option_b TEXT NOT NULL,
    option_c TEXT NOT NULL,
    option_d TEXT NOT NULL,
    correct_answer TEXT NOT NULL CHECK (correct_answer IN ('A','B','C','D')),
    detailed_explanation TEXT,
    shortcut_method TEXT,
    common_mistake TEXT,
    difficulty TEXT NOT NULL CHECK (difficulty IN ('easy','moderate','difficult')),
    difficulty_basis TEXT DEFAULT 'editorial_estimate',
    estimated_solving_time_sec INTEGER DEFAULT 60,
    source_id TEXT NOT NULL,
    source_type TEXT NOT NULL,
    source_name TEXT NOT NULL,
    source_year INTEGER,
    source_shift TEXT,
    verification_status TEXT NOT NULL CHECK (verification_status IN ('verified','pending','rejected')),
    similarity_fingerprint TEXT NOT NULL,
    group_id TEXT,
    group_type TEXT,
    passage_text TEXT,
    table_json TEXT,
    diagram_spec TEXT,
    metadata_json TEXT,
    date_added TEXT NOT NULL,
    FOREIGN KEY (source_id) REFERENCES tier2_sources(source_id)
);

CREATE INDEX IF NOT EXISTS idx_t2_module ON tier2_questions(module);
CREATE INDEX IF NOT EXISTS idx_t2_fp ON tier2_questions(similarity_fingerprint);
CREATE INDEX IF NOT EXISTS idx_t2_group ON tier2_questions(group_id);

CREATE TABLE IF NOT EXISTS tier2_rejected (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id TEXT NOT NULL,
    raw_ref TEXT,
    module TEXT,
    reason TEXT NOT NULL,
    raw_snippet TEXT,
    logged_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tier2_mock_papers (
    mock_id TEXT PRIMARY KEY,
    mock_number INTEGER NOT NULL,
    title TEXT NOT NULL,
    seed INTEGER,
    config_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tier2_mock_history (
    mock_id TEXT NOT NULL,
    question_number INTEGER NOT NULL,
    module TEXT NOT NULL,
    question_id TEXT NOT NULL,
    similarity_fingerprint TEXT NOT NULL,
    PRIMARY KEY (mock_id, question_number),
    FOREIGN KEY (mock_id) REFERENCES tier2_mock_papers(mock_id)
);
"""


class Tier2DB:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(TIER2_SCHEMA_SQL)

    def close(self) -> None:
        self.conn.close()

    def upsert_source(self, rec: dict[str, Any]) -> None:
        self.conn.execute(
            """
            INSERT INTO tier2_sources (source_id, title, local_file, module_coverage, reliability_level, extraction_status)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_id) DO UPDATE SET extraction_status=excluded.extraction_status
            """,
            (rec["source_id"], rec["title"], rec["local_file"], rec["module_coverage"], rec["reliability_level"], rec["extraction_status"]),
        )
        self.conn.commit()

    def insert_questions(self, items: list[dict[str, Any]]) -> tuple[int, int]:
        inserted = 0
        dup = 0
        now = datetime.now(timezone.utc).isoformat()
        for q in items:
            try:
                self.conn.execute(
                    """
                    INSERT INTO tier2_questions (
                        question_id, module, topic, subtopic, archetype, question_type,
                        question_text, option_a, option_b, option_c, option_d,
                        correct_answer, detailed_explanation, shortcut_method, common_mistake,
                        difficulty, difficulty_basis, estimated_solving_time_sec,
                        source_id, source_type, source_name, source_year, source_shift,
                        verification_status, similarity_fingerprint, group_id, group_type,
                        passage_text, table_json, diagram_spec, metadata_json, date_added
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        q["question_id"], q["module"], q["topic"], q.get("subtopic"), q.get("archetype"),
                        q.get("question_type", "mcq"), q["question_text"],
                        q["option_a"], q["option_b"], q["option_c"], q["option_d"],
                        q["correct_answer"], q.get("detailed_explanation"), q.get("shortcut_method"), q.get("common_mistake"),
                        q["difficulty"], q.get("difficulty_basis", "editorial_estimate"), q.get("estimated_solving_time_sec", 60),
                        q["source_id"], q["source_type"], q["source_name"], q.get("source_year"), q.get("source_shift"),
                        q.get("verification_status", "verified"), q["similarity_fingerprint"],
                        q.get("group_id"), q.get("group_type"), q.get("passage_text"),
                        json.dumps(q["table_json"]) if q.get("table_json") else None,
                        json.dumps(q["diagram_spec"]) if q.get("diagram_spec") else None,
                        json.dumps(q["metadata_json"]) if q.get("metadata_json") else None,
                        now,
                    ),
                )
                inserted += 1
            except sqlite3.IntegrityError:
                dup += 1
        self.conn.commit()
        return inserted, dup

    def log_rejections(self, rejs: list[dict[str, Any]]) -> None:
        if not rejs:
            return
        now = datetime.now(timezone.utc).isoformat()
        self.conn.executemany(
            "INSERT INTO tier2_rejected (source_id, raw_ref, module, reason, raw_snippet, logged_at) VALUES (?, ?, ?, ?, ?, ?)",
            [(r["source_id"], r.get("raw_ref"), r.get("module"), r["reason"], (r.get("raw_snippet") or "")[:300], now) for r in rejs],
        )
        self.conn.commit()

    def get_used_fingerprints(self, exclude_mock_id: str | None = None) -> set[str]:
        if exclude_mock_id:
            rows = self.conn.execute("SELECT similarity_fingerprint FROM tier2_mock_history WHERE mock_id != ?", (exclude_mock_id,)).fetchall()
        else:
            rows = self.conn.execute("SELECT similarity_fingerprint FROM tier2_mock_history").fetchall()
        return {r[0] for r in rows}

    def record_mock_paper(self, paper: dict[str, Any]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            """
            INSERT OR REPLACE INTO tier2_mock_papers (mock_id, mock_number, title, seed, config_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (paper["mock_id"], paper["mock_number"], paper["mock_id"], paper["seed"], json.dumps(paper["blueprint"]), now),
        )
        self.conn.execute("DELETE FROM tier2_mock_history WHERE mock_id=?", (paper["mock_id"],))
        self.conn.executemany(
            "INSERT INTO tier2_mock_history (mock_id, question_number, module, question_id, similarity_fingerprint) VALUES (?, ?, ?, ?, ?)",
            [(paper["mock_id"], q["qno"], q["module"], q["question_id"], q["similarity_fingerprint"]) for q in paper["questions"]],
        )
        self.conn.commit()

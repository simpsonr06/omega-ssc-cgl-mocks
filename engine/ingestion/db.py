"""SQLite database schema and persistence helpers for the SSC CGL Question Bank."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS sources (
    source_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    publisher TEXT,
    examination_year INTEGER,
    shift TEXT,
    source_type TEXT NOT NULL,
    language TEXT DEFAULT 'en',
    local_file TEXT,
    url TEXT,
    verification_date TEXT,
    reliability_level TEXT NOT NULL CHECK (reliability_level IN ('A','B','C','D','E')),
    copyright_restrictions TEXT,
    extraction_status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS questions (
    question_id TEXT PRIMARY KEY,
    section TEXT NOT NULL CHECK (section IN ('reasoning','general_awareness','quantitative_aptitude','english')),
    subject TEXT NOT NULL,
    topic TEXT NOT NULL,
    subtopic TEXT,
    archetype TEXT,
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
    estimated_solving_time_sec INTEGER DEFAULT 45,
    source_id TEXT NOT NULL,
    original_or_transformed TEXT NOT NULL CHECK (original_or_transformed IN ('original_pyq','reference_mock','transformed','synthetic_fresh')),
    verification_status TEXT NOT NULL CHECK (verification_status IN ('verified','pending','rejected')),
    date_added TEXT NOT NULL,
    similarity_fingerprint TEXT NOT NULL,
    concept_fingerprint TEXT,
    passage_group_id TEXT,
    passage_text TEXT,
    table_json TEXT,
    diagram_spec TEXT,
    metadata_json TEXT,
    FOREIGN KEY (source_id) REFERENCES sources(source_id)
);

CREATE INDEX IF NOT EXISTS idx_questions_section ON questions(section);
CREATE INDEX IF NOT EXISTS idx_questions_topic ON questions(topic);
CREATE INDEX IF NOT EXISTS idx_questions_fingerprint ON questions(similarity_fingerprint);
CREATE INDEX IF NOT EXISTS idx_questions_source ON questions(source_id);

CREATE TABLE IF NOT EXISTS rejected_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id TEXT NOT NULL,
    raw_ref TEXT,
    section TEXT,
    reason TEXT NOT NULL,
    raw_snippet TEXT,
    logged_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mock_papers (
    mock_id TEXT PRIMARY KEY,
    mock_number INTEGER NOT NULL,
    title TEXT NOT NULL,
    mode TEXT NOT NULL,
    difficulty_profile TEXT NOT NULL,
    seed INTEGER,
    config_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    benchmark_score REAL
);

CREATE TABLE IF NOT EXISTS mock_history (
    mock_id TEXT NOT NULL,
    question_number INTEGER NOT NULL,
    section TEXT NOT NULL,
    question_id TEXT NOT NULL,
    similarity_fingerprint TEXT NOT NULL,
    PRIMARY KEY (mock_id, question_number),
    FOREIGN KEY (mock_id) REFERENCES mock_papers(mock_id)
);
"""


def normalize_text_for_fingerprint(text: str) -> str:
    cleaned = re.sub(r"\[SSC CGL.*?\]", "", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"[^a-z0-9]+", " ", cleaned.lower()).strip()
    return cleaned


def compute_similarity_fingerprint(question_text: str) -> str:
    norm = normalize_text_for_fingerprint(question_text)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:24]


def compute_concept_fingerprint(section: str, topic: str, archetype: str, stem: str) -> str:
    tokens = [w for w in normalize_text_for_fingerprint(stem).split() if len(w) > 3 and not w.isdigit()]
    sig = f"{section}|{topic}|{archetype}|{' '.join(sorted(set(tokens))[:8])}"
    return hashlib.sha256(sig.encode("utf-8")).hexdigest()[:20]


class QuestionBankDB:
    """Thin SQLite wrapper for the SSC CGL Question Bank."""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA_SQL)

    def close(self) -> None:
        self.conn.close()

    def upsert_sources(self, records: list[dict[str, Any]]) -> None:
        sql = """
        INSERT INTO sources (
            source_id, title, publisher, examination_year, shift, source_type,
            language, local_file, url, verification_date, reliability_level,
            copyright_restrictions, extraction_status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(source_id) DO UPDATE SET
            title=excluded.title,
            publisher=excluded.publisher,
            examination_year=excluded.examination_year,
            shift=excluded.shift,
            source_type=excluded.source_type,
            language=excluded.language,
            local_file=excluded.local_file,
            verification_date=excluded.verification_date,
            reliability_level=excluded.reliability_level,
            copyright_restrictions=excluded.copyright_restrictions,
            extraction_status=excluded.extraction_status
        """
        rows = [
            (
                r["source_id"],
                r["title"],
                r.get("publisher"),
                r.get("examination_year"),
                r.get("shift"),
                r["source_type"],
                r.get("language", "en"),
                r.get("local_file"),
                r.get("url"),
                r.get("verification_date"),
                r["reliability_level"],
                r.get("copyright_restrictions"),
                r["extraction_status"],
            )
            for r in records
        ]
        self.conn.executemany(sql, rows)
        self.conn.commit()

    def insert_questions(self, items: list[dict[str, Any]]) -> tuple[int, int]:
        """Insert validated questions; skips exact fingerprint duplicates within same source."""
        inserted = 0
        skipped_dup = 0
        now = datetime.now(timezone.utc).isoformat()
        for q in items:
            fp = q.get("similarity_fingerprint") or compute_similarity_fingerprint(q["question_text"])
            cfp = q.get("concept_fingerprint") or compute_concept_fingerprint(
                q["section"], q["topic"], q.get("archetype", ""), q["question_text"]
            )
            try:
                self.conn.execute(
                    """
                    INSERT INTO questions (
                        question_id, section, subject, topic, subtopic, archetype,
                        question_text, option_a, option_b, option_c, option_d,
                        correct_answer, detailed_explanation, shortcut_method, common_mistake,
                        difficulty, difficulty_basis, estimated_solving_time_sec,
                        source_id, original_or_transformed, verification_status,
                        date_added, similarity_fingerprint, concept_fingerprint,
                        passage_group_id, passage_text, table_json, diagram_spec, metadata_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        q["question_id"],
                        q["section"],
                        q["subject"],
                        q["topic"],
                        q.get("subtopic"),
                        q.get("archetype"),
                        q["question_text"],
                        q["option_a"],
                        q["option_b"],
                        q["option_c"],
                        q["option_d"],
                        q["correct_answer"],
                        q.get("detailed_explanation"),
                        q.get("shortcut_method"),
                        q.get("common_mistake"),
                        q["difficulty"],
                        q.get("difficulty_basis", "editorial_estimate"),
                        q.get("estimated_solving_time_sec", 45),
                        q["source_id"],
                        q["original_or_transformed"],
                        q.get("verification_status", "verified"),
                        q.get("date_added", now),
                        fp,
                        cfp,
                        q.get("passage_group_id"),
                        q.get("passage_text"),
                        json.dumps(q["table_json"]) if q.get("table_json") else None,
                        json.dumps(q["diagram_spec"]) if q.get("diagram_spec") else None,
                        json.dumps(q["metadata_json"]) if q.get("metadata_json") else None,
                    ),
                )
                inserted += 1
            except sqlite3.IntegrityError:
                skipped_dup += 1
        self.conn.commit()
        return inserted, skipped_dup

    def log_rejections(self, rejections: list[dict[str, Any]]) -> None:
        if not rejections:
            return
        now = datetime.now(timezone.utc).isoformat()
        rows = [
            (
                r["source_id"],
                r.get("raw_ref"),
                r.get("section"),
                r["reason"],
                (r.get("raw_snippet") or "")[:400],
                now,
            )
            for r in rejections
        ]
        self.conn.executemany(
            "INSERT INTO rejected_questions (source_id, raw_ref, section, reason, raw_snippet, logged_at) VALUES (?, ?, ?, ?, ?, ?)",
            rows,
        )
        self.conn.commit()

    def get_section_counts(self) -> dict[str, dict[str, int]]:
        parsed = dict(
            self.conn.execute("SELECT section, COUNT(*) FROM questions GROUP BY section").fetchall()
        )
        rejected = dict(
            self.conn.execute("SELECT COALESCE(section, 'unknown'), COUNT(*) FROM rejected_questions GROUP BY section").fetchall()
        )
        sections = ["reasoning", "general_awareness", "quantitative_aptitude", "english"]
        return {
            s: {"parsed": parsed.get(s, 0), "rejected": rejected.get(s, 0)}
            for s in sections
        }


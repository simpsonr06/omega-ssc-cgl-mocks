"""Intelligent Mock Paper Generator (Phase 5) supporting 7 modes, diversity guards & deterministic seeds."""
from __future__ import annotations

import json
import random
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from engine.generation.diagram_reasoning import DIAGRAM_REASONING_POOL
from engine.generation.grouped_generators import gen_grouped_cloze_set, gen_grouped_di_set
from engine.generation.parametric_generators import PARAMETRIC_POOL
from engine.ingestion.db import compute_concept_fingerprint, compute_similarity_fingerprint


class MockGenerationEngine:
    def __init__(self, root: Path):
        self.root = root
        self.db_path = root / "data" / "question_bank.db"
        self.exam_pattern = json.loads((root / "config" / "exam_pattern.json").read_text(encoding="utf-8"))
        self.diff_profiles = json.loads((root / "config" / "difficulty_profiles.json").read_text(encoding="utf-8"))["profiles"]
        self.gen_profiles = json.loads((root / "config" / "generation_profiles.json").read_text(encoding="utf-8"))["modes"]
        trend_file = root / "data" / "historical_analysis" / "trend_summary.json"
        self.trend_data = json.loads(trend_file.read_text(encoding="utf-8")) if trend_file.exists() else {}

    def _load_used_fingerprints(self, conn: sqlite3.Connection) -> set[str]:
        rows = conn.execute("SELECT similarity_fingerprint FROM mock_history").fetchall()
        return {r[0] for r in rows}

    def _load_bank_candidates(self, conn: sqlite3.Connection, section: str, cutoff_date: str | None = None) -> list[dict[str, Any]]:
        # Trust hierarchy: official_pyq (1) > reference_pyq (2) > verified authored (3); exclude reference_mock & unverified
        rows = conn.execute(
            """
            SELECT q.*, s.reliability_level, s.examination_year
            FROM questions q
            JOIN sources s ON q.source_id = s.source_id
            WHERE q.section = ?
              AND q.verification_status = 'verified'
              AND COALESCE(q.source_type, '') != 'reference_mock'
              AND q.original_or_transformed != 'reference_mock'
              AND q.passage_group_id IS NULL
              AND q.group_id IS NULL
            ORDER BY CASE
                        WHEN q.source_type = 'official_pyq' THEN 0
                        WHEN q.source_type = 'reference_pyq' THEN 1
                        WHEN q.source_type = 'authored' THEN 2
                        ELSE 3
                     END,
                     CASE WHEN q.detailed_explanation IS NOT NULL THEN 0 ELSE 1 END,
                     s.examination_year DESC
            """,
            (section,),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            for col in ("table_json", "diagram_spec", "metadata_json"):
                if d.get(col) and isinstance(d[col], str):
                    d[col] = json.loads(d[col])
            out.append(d)
        return out

    def _is_too_similar(self, stem: str, selected_stems: list[str], threshold: float = 0.72) -> bool:
        if not selected_stems:
            return False
        try:
            vec = TfidfVectorizer(stop_words="english")
            mat = vec.fit_transform(selected_stems + [stem])
            sims = cosine_similarity(mat[-1:], mat[:-1])[0]
            return float(sims.max()) >= threshold
        except ValueError:
            return False

    def generate_mock(
        self,
        mock_number: int,
        mode: str = "MODE_1",
        difficulty_profile: str | None = None,
        seed: int | None = None,
        topic_weights: dict[str, float] | None = None,
        include_diagrams: bool = True,
        cutoff_date: str | None = None,
        validator_fn: Any = None,
        series_number: int = 1,
        max_archetype_repeat: int = 2,
    ) -> dict[str, Any]:
        seed = seed if seed is not None else (1000 + mock_number * 137)
        rng = random.Random(seed)
        mode_cfg = self.gen_profiles.get(mode, self.gen_profiles["MODE_1"])
        diff_name = difficulty_profile or ("v2_default" if mode == "MODE_1" else mode_cfg["default_difficulty"])
        diff_cfg = self.diff_profiles.get(diff_name, self.diff_profiles.get("v2_default", self.diff_profiles["balanced"]))
        fresh_ratio = mode_cfg["fresh_ratio"]

        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        used_fps = self._load_used_fingerprints(conn)

        sections_out: list[dict[str, Any]] = []
        all_questions: list[dict[str, Any]] = []
        validation_rejections: list[dict[str, Any]] = []
        q_counter = 1

        for sec_cfg in self.exam_pattern["sections"]:
            sec_id = sec_cfg["id"]
            needed = sec_cfg["question_count"]
            candidates = self._load_bank_candidates(conn, sec_id, cutoff_date)
            rng.shuffle(candidates)
            # Re-prioritize explained candidates while keeping randomness within each tier
            explained = [c for c in candidates if c.get("detailed_explanation")]
            unexplained = [c for c in candidates if not c.get("detailed_explanation")]
            candidates = explained + unexplained

            selected: list[dict[str, Any]] = []
            selected_stems: list[str] = []
            selected_fps: set[str] = set()
            topic_cap = max(4, needed // 4)
            topic_counts: Counter[str] = Counter()
            archetype_counts: Counter[str] = Counter()

            # Stage A0: Grouped sets (Grouped DI in Quant, Grouped Cloze in English)
            if include_diagrams and sec_id == "quantitative_aptitude" and needed >= 10:
                di_grp = gen_grouped_di_set(rng, q_counter, chart_kind=rng.choice(["bar", "line", "table"]))
                for gq in di_grp["questions"]:
                    gq["similarity_fingerprint"] = compute_similarity_fingerprint(gq["question_text"] + gq["question_id"])
                    gq["concept_fingerprint"] = compute_concept_fingerprint(sec_id, gq["topic"], gq["archetype"], gq["question_text"])
                    if validator_fn:
                        ok, _ = validator_fn(gq)
                        if not ok:
                            continue
                    selected.append(gq)
                    selected_stems.append(gq["question_text"])
                    selected_fps.add(gq["similarity_fingerprint"])
                    topic_counts[gq["topic"]] += 1

            if sec_id == "english" and needed >= 10:
                cloze_grp = gen_grouped_cloze_set(rng, q_counter, mock_number=mock_number, series_number=series_number)
                for gq in cloze_grp["questions"]:
                    gq["similarity_fingerprint"] = compute_similarity_fingerprint(gq["question_text"] + gq["question_id"])
                    gq["concept_fingerprint"] = compute_concept_fingerprint(sec_id, gq["topic"], gq["archetype"], gq["question_text"])
                    if validator_fn:
                        ok, _ = validator_fn(gq)
                        if not ok:
                            continue
                    selected.append(gq)
                    selected_stems.append(gq["question_text"])
                    selected_fps.add(gq["similarity_fingerprint"])
                    topic_counts[gq["topic"]] += 1

            # Stage A0.5: Ensure Priority-A diagram Reasoning coverage when include_diagrams=True
            if include_diagrams and sec_id == "reasoning":
                diag_funcs = list(DIAGRAM_REASONING_POOL)
                rng.shuffle(diag_funcs)
                for dfn in diag_funcs[:2]:  # Include 2 distinct V2 diagram types per mock
                    dq = dfn(rng, q_counter + len(selected))
                    dq["similarity_fingerprint"] = compute_similarity_fingerprint(dq["question_text"] + dq["question_id"])
                    dq["concept_fingerprint"] = compute_concept_fingerprint(sec_id, dq["topic"], dq["archetype"], dq["question_text"])
                    if validator_fn:
                        ok, reason = validator_fn(dq)
                        if not ok:
                            validation_rejections.append({"question_id": dq["question_id"], "section": sec_id, "reason": reason})
                            continue
                    selected.append(dq)
                    selected_stems.append(dq["question_text"])
                    selected_fps.add(dq["similarity_fingerprint"])
                    topic_counts[dq["topic"]] += 1
                    archetype_counts[dq["archetype"]] += 1

            # Target fresh parametric questions for Quant & Reasoning
            target_fresh = 0
            if sec_id in PARAMETRIC_POOL:
                target_fresh = min(needed, int(round(needed * fresh_ratio)))
                if mode == "MODE_6":
                    target_fresh = needed

            # Stage A1: Generate fresh parametric items (capped at 2 per archetype)
            gen_funcs = list(PARAMETRIC_POOL.get(sec_id, []))
            if include_diagrams and sec_id == "reasoning":
                gen_funcs.extend(DIAGRAM_REASONING_POOL)
            rng.shuffle(gen_funcs)
            attempts = 0
            while len(selected) < target_fresh and gen_funcs and attempts < target_fresh * 12:
                attempts += 1
                fn = gen_funcs[attempts % len(gen_funcs)]
                if not include_diagrams and ("diagram" in fn.__name__ or "cube" in fn.__name__):
                    continue
                q = fn(rng, q_counter + len(selected))
                if archetype_counts[q["archetype"]] >= max_archetype_repeat:
                    continue
                fp_seed = (
                    q["question_text"]
                    + (json.dumps(q["diagram_spec"], sort_keys=True) if q.get("diagram_spec") else "")
                    + (json.dumps(q["table_json"], sort_keys=True) if q.get("table_json") else "")
                )
                q["similarity_fingerprint"] = compute_similarity_fingerprint(fp_seed)
                q["concept_fingerprint"] = compute_concept_fingerprint(sec_id, q["topic"], q["archetype"], q["question_text"])
                if q["similarity_fingerprint"] in used_fps or q["similarity_fingerprint"] in selected_fps:
                    continue
                if self._is_too_similar(q["question_text"], selected_stems, 0.78):
                    continue
                if validator_fn:
                    ok, reason = validator_fn(q)
                    if not ok:
                        validation_rejections.append({"question_id": q["question_id"], "section": sec_id, "reason": reason})
                        continue
                selected.append(q)
                selected_stems.append(q["question_text"])
                selected_fps.add(q["similarity_fingerprint"])
                topic_counts[q["topic"]] += 1
                archetype_counts[q["archetype"]] += 1

            # Stage A2: Fill remaining slots from verified bank with diversity + difficulty weighting
            for cand in candidates:
                if len(selected) >= needed:
                    break
                fp = cand["similarity_fingerprint"]
                if fp in used_fps or fp in selected_fps:
                    continue
                if topic_counts[cand["topic"]] >= topic_cap and not topic_weights:
                    continue
                if topic_weights and cand["topic"] in topic_weights and topic_weights[cand["topic"]] <= 0:
                    continue
                if self._is_too_similar(cand["question_text"], selected_stems, 0.72):
                    continue

                if validator_fn:
                    ok, reason = validator_fn(cand)
                    if not ok:
                        validation_rejections.append({"question_id": cand["question_id"], "section": sec_id, "reason": reason})
                        continue

                selected.append(cand)
                selected_stems.append(cand["question_text"])
                selected_fps.add(fp)
                topic_counts[cand["topic"]] += 1

            # Stage A3: If strict real-explanation filter left slots in Quant/Reasoning, top up with unused parametric archetypes
            extra_attempts = 0
            while len(selected) < needed and gen_funcs and extra_attempts < needed * 25:
                extra_attempts += 1
                fn = gen_funcs[extra_attempts % len(gen_funcs)]
                if not include_diagrams and ("diagram" in fn.__name__ or "cube" in fn.__name__):
                    continue
                q = fn(rng, q_counter + len(selected))
                if archetype_counts[q["archetype"]] >= max_archetype_repeat:
                    continue
                fp_seed = (
                    q["question_text"]
                    + (json.dumps(q["diagram_spec"], sort_keys=True) if q.get("diagram_spec") else "")
                    + (json.dumps(q["table_json"], sort_keys=True) if q.get("table_json") else "")
                )
                q["similarity_fingerprint"] = compute_similarity_fingerprint(fp_seed)
                q["concept_fingerprint"] = compute_concept_fingerprint(sec_id, q["topic"], q["archetype"], q["question_text"])
                if q["similarity_fingerprint"] in used_fps or q["similarity_fingerprint"] in selected_fps:
                    continue
                if validator_fn:
                    ok, reason = validator_fn(q)
                    if not ok:
                        continue
                selected.append(q)
                selected_stems.append(q["question_text"])
                selected_fps.add(q["similarity_fingerprint"])
                topic_counts[q["topic"]] += 1
                archetype_counts[q["archetype"]] += 1

            # Assign sequential question numbers 1..100
            for q in selected:
                q["question_number"] = q_counter
                q_counter += 1
                all_questions.append(q)
                used_fps.add(q["similarity_fingerprint"])

            sections_out.append({
                "id": sec_id,
                "display_name": sec_cfg["display_name"],
                "official_name": sec_cfg["official_name"],
                "duration_minutes": sec_cfg["duration_minutes"],
                "question_count": len(selected),
                "question_range": [selected[0]["question_number"], selected[-1]["question_number"]] if selected else [0, 0],
            })

        diff_actual = Counter(q["difficulty"] for q in all_questions)
        mock_id = f"ssc_cgl_tier1_s{series_number}_mock_{mock_number:02d}_seed{seed}" if series_number > 1 else f"ssc_cgl_tier1_mock_{mock_number:02d}_seed{seed}"
        paper = {
            "mock_id": mock_id,
            "series_number": series_number,
            "mock_number": mock_number,
            "title": f"SSC CGL Full Mock Test {mock_number:02d}",
            "exam_pattern": self.exam_pattern,
            "mode": mode,
            "mode_name": mode_cfg["name"],
            "difficulty_profile": diff_name,
            "difficulty_target_weights": diff_cfg["weights"],
            "difficulty_actual_counts": dict(diff_actual),
            "difficulty_basis": diff_cfg["basis"],
            "seed": seed,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "sections": sections_out,
            "questions": all_questions,
            "validation_rejections": validation_rejections,
        }

        # Record in mock_papers and mock_history for cross-mock anti-repetition
        conn.execute(
            """
            INSERT OR REPLACE INTO mock_papers (mock_id, mock_number, title, mode, difficulty_profile, seed, config_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (mock_id, mock_number, paper["title"], mode, diff_name, seed, json.dumps({"mode": mode, "seed": seed, "difficulty": diff_name}), paper["generated_at"]),
        )
        conn.execute("DELETE FROM mock_history WHERE mock_id = ?", (mock_id,))
        conn.executemany(
            "INSERT INTO mock_history (mock_id, question_number, section, question_id, similarity_fingerprint) VALUES (?, ?, ?, ?, ?)",
            [(mock_id, q["question_number"], q["section"], q["question_id"], q["similarity_fingerprint"]) for q in all_questions],
        )
        conn.commit()
        conn.close()
        return paper


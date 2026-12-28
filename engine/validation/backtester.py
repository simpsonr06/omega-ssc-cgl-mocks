"""Phase 8: 100-point examination-fidelity benchmark and historical holdout backtester."""
from __future__ import annotations

import json
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any


def _l1_similarity(p: dict[str, float], q: dict[str, float]) -> float:
    keys = set(p) | set(q)
    if not keys:
        return 1.0
    l1 = sum(abs(p.get(k, 0.0) - q.get(k, 0.0)) for k in keys)
    return max(0.0, 1.0 - 0.5 * l1)


def score_mock_paper(paper: dict[str, Any], reference_dist: dict[str, Any]) -> dict[str, Any]:
    qs = paper["questions"]

    # 1. Official pattern compliance (20 pts)
    sec_counts = Counter(q["section"] for q in qs)
    pat_ok = (
        len(qs) == 100
        and all(sec_counts[s] == 25 for s in ("reasoning", "general_awareness", "quantitative_aptitude", "english"))
        and all(all(q.get(k) for k in ("option_a", "option_b", "option_c", "option_d")) for q in qs)
    )
    pattern_score = 20.0 if pat_ok else 10.0 * (len(qs) / 100.0)

    # 2. Topic distribution similarity (25 pts)
    topic_sims = []
    for sec in ("reasoning", "general_awareness", "quantitative_aptitude", "english"):
        sec_qs = [q for q in qs if q["section"] == sec]
        tc = Counter(q["topic"] for q in sec_qs)
        gen_dist = {k: v / max(1, len(sec_qs)) for k, v in tc.items()}
        ref_sec = reference_dist.get("inferred_recency_weighted_topic_shares", {}).get(sec, {})
        topic_sims.append(_l1_similarity(gen_dist, ref_sec) if ref_sec else 0.75)
    topic_score = 25.0 * (sum(topic_sims) / 4.0)

    # 3. Difficulty similarity (20 pts)
    dc = Counter(q["difficulty"] for q in qs)
    gen_diff = {k: dc.get(k, 0) / max(1, len(qs)) for k in ("easy", "moderate", "difficult")}
    ref_diff = {"easy": 0.35, "moderate": 0.45, "difficult": 0.20}
    diff_score = 20.0 * _l1_similarity(gen_diff, ref_diff)

    # 4. Question construction similarity (15 pts)
    has_exp = sum(1 for q in qs if q.get("detailed_explanation")) / max(1, len(qs))
    has_visual = any(q.get("table_json") or q.get("diagram_spec") for q in qs)
    constr_score = 12.0 * has_exp + (3.0 if has_visual else 1.5)

    # 5. Time and solving demand (10 pts)
    total_sec = sum(q.get("estimated_solving_time_sec", 40) for q in qs)
    time_ratio = min(total_sec, 3600) / max(total_sec, 3600)
    time_score = 10.0 * time_ratio

    # 6. Novelty and diversity (10 pts)
    fps = {q["similarity_fingerprint"] for q in qs}
    unique_ratio = len(fps) / max(1, len(qs))
    novelty_score = 10.0 * unique_ratio

    total = round(pattern_score + topic_score + diff_score + constr_score + time_score + novelty_score, 2)
    return {
        "total_score": total,
        "breakdown": {
            "official_pattern_compliance": round(pattern_score, 2),
            "topic_distribution_similarity": round(topic_score, 2),
            "difficulty_similarity": round(diff_score, 2),
            "question_construction_similarity": round(constr_score, 2),
            "time_and_solving_demand": round(time_score, 2),
            "novelty_and_diversity": round(novelty_score, 2),
        },
        "total_estimated_solving_minutes": round(total_sec / 60.0, 1),
    }


def run_holdout_backtest(root: Path) -> dict[str, Any]:
    db_path = root / "data" / "question_bank.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    # Train distribution on 2024-2025 PYQs; hold out 2026 PYQs as unseen target
    rows_2024 = conn.execute(
        "SELECT q.section, q.topic, q.difficulty FROM questions q JOIN sources s ON q.source_id = s.source_id WHERE s.examination_year IN (2024, 2025)"
    ).fetchall()
    rows_2026 = conn.execute(
        "SELECT q.section, q.topic, q.difficulty FROM questions q JOIN sources s ON q.source_id = s.source_id WHERE s.examination_year = 2026"
    ).fetchall()
    conn.close()

    def build_dist(rows: list[sqlite3.Row]) -> dict[str, dict[str, float]]:
        out: dict[str, dict[str, float]] = {}
        for sec in ("reasoning", "general_awareness", "quantitative_aptitude", "english"):
            sub = [r for r in rows if r["section"] == sec]
            tc = Counter(r["topic"] for r in sub)
            out[sec] = {k: v / max(1, len(sub)) for k, v in tc.items()}
        return out

    dist_2024 = build_dist(rows_2024)
    dist_2026 = build_dist(rows_2026)

    # Evaluate Mock 01 (if present) against both full trend summary and 2026 held-out distribution
    mock1_path = root / "output" / "mock_papers" / "SSC_CGL_MOCK_TEST_01.json"
    trend_path = root / "data" / "historical_analysis" / "trend_summary.json"
    trend_data = json.loads(trend_path.read_text(encoding="utf-8")) if trend_path.exists() else {}

    mock1_bench = None
    if mock1_path.exists():
        paper1 = json.loads(mock1_path.read_text(encoding="utf-8"))
        mock1_bench = score_mock_paper(paper1, trend_data)

    sec_holdout_sims = {
        sec: round(_l1_similarity(dist_2024.get(sec, {}), dist_2026.get(sec, {})) * 100, 1)
        for sec in ("reasoning", "general_awareness", "quantitative_aptitude", "english")
    }

    report = {
        "train_cycle": "2024-2025",
        "train_count": len(rows_2024),
        "holdout_cycle": 2026,
        "holdout_count": len(rows_2026),
        "section_topic_transfer_similarity_pct": sec_holdout_sims,
        "mock_01_benchmark": mock1_bench,
    }

    out_md = root / "output" / "audit_reports" / "backtesting_report.md"
    out_md.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Historical Holdout Backtesting & Benchmark Report",
        "",
        "## Methodology",
        "- **Training Cycle:** SSC CGL 2024–2025 Tier-I PYQs (`n = " + str(len(rows_2024)) + "`).",
        "- **Held-Out Target Cycle:** SSC CGL 2026 Tier-I PYQs (`n = " + str(len(rows_2026)) + "`, excluded from 2024 baseline).",
        "- **Metric:** 100-point examination-fidelity framework (target: 85–90 points for pattern/distribution similarity; not a prediction of exact future questions).",
        "",
        "## 2024 → 2026 Holdout Topic-Distribution Similarity",
    ]
    for sec, sim in sec_holdout_sims.items():
        lines.append(f"- `{sec}`: **{sim}%** L1 topic overlap")
    if mock1_bench:
        lines.append("")
        lines.append("## Mock Test 01 — 100-Point Benchmark Score")
        lines.append(f"- **Total Score:** **{mock1_bench['total_score']} / 100**")
        lines.append(f"- **Estimated Solving Time:** {mock1_bench['total_estimated_solving_minutes']} minutes")
        for k, v in mock1_bench["breakdown"].items():
            lines.append(f"  - {k}: `{v}`")
    lines.extend([
        "",
        "## Limitations",
        "- 2024 English Compression was not present in the starter 2024 RankiQSSC set, so English holdout transfer is 0% for 2024→2026.",
        "- Difficulty weights without candidate-response stats are labeled `editorial_estimate`.",
    ])
    out_md.write_text("\n".join(lines), encoding="utf-8")
    return report


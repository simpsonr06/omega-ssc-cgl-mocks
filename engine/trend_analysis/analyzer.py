"""Historical trend analysis engine (observed vs. recency-weighted inferred trends)."""
from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _year_weight(year: int | None, max_year: int) -> float:
    if year is None:
        return 0.5
    diff = max(0, max_year - year)
    return max(0.35, 1.0 - 0.15 * diff)


def run_trend_analysis(db_path: Path, out_dir: Path, max_cycles: int = 5) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    rows = conn.execute(
        """
        SELECT q.section, q.topic, q.subtopic, q.archetype, q.difficulty,
               q.difficulty_basis, q.estimated_solving_time_sec, q.concept_fingerprint,
               s.examination_year, s.reliability_level
        FROM questions q
        JOIN sources s ON q.source_id = s.source_id
        WHERE s.reliability_level IN ('A', 'B')
        """
    ).fetchall()
    conn.close()

    years = sorted({r["examination_year"] for r in rows if r["examination_year"] is not None}, reverse=True)[:max_cycles]
    max_year = max(years) if years else 2026

    observed_by_section: dict[str, dict[str, Any]] = {}
    inferred_weights: dict[str, dict[str, float]] = {}

    sec_rows: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for r in rows:
        if r["examination_year"] in years or not years:
            sec_rows[r["section"]].append(r)

    for sec, items in sec_rows.items():
        topic_counts = Counter(r["topic"] for r in items)
        subtopic_counts = Counter(r["subtopic"] for r in items)
        archetype_counts = Counter(r["archetype"] for r in items)
        diff_counts = Counter(r["difficulty"] for r in items)
        concept_counts = Counter(r["concept_fingerprint"] for r in items if r["concept_fingerprint"])
        repeated_concepts = sum(1 for _, c in concept_counts.items() if c > 1)
        avg_time = round(sum(r["estimated_solving_time_sec"] for r in items) / max(1, len(items)), 1)

        # Recency-weighted topic distribution (inferred)
        weighted_topics: dict[str, float] = defaultdict(float)
        for r in items:
            w = _year_weight(r["examination_year"], max_year)
            weighted_topics[r["topic"]] += w
        total_w = sum(weighted_topics.values()) or 1.0
        inferred_weights[sec] = {
            t: round(w / total_w, 4)
            for t, w in sorted(weighted_topics.items(), key=lambda x: -x[1])
        }

        observed_by_section[sec] = {
            "total_observed": len(items),
            "topic_frequency": dict(topic_counts.most_common()),
            "subtopic_frequency": dict(subtopic_counts.most_common(15)),
            "archetype_frequency": dict(archetype_counts.most_common()),
            "difficulty_distribution": dict(diff_counts),
            "avg_estimated_solving_time_sec": avg_time,
            "repeated_concept_clusters": repeated_concepts,
        }

    summary = {
        "cycles_analyzed": years,
        "total_pyq_items": len(rows),
        "note": "Observed frequencies reflect ingested Level-A/B PYQ sources only. Inferred weights apply recency decay and do not guarantee future exam composition.",
        "observed": observed_by_section,
        "inferred_recency_weighted_topic_shares": inferred_weights,
    }

    (out_dir / "trend_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    # Charts
    _plot_topic_distributions(observed_by_section, out_dir / "section_topic_distribution.png")
    _plot_difficulty_distributions(observed_by_section, out_dir / "difficulty_distribution.png")

    # Markdown report
    md_lines = [
        "# Historical Trend Analysis Report",
        f"- **Exam cycles analyzed:** {', '.join(map(str, years)) or 'N/A'}",
        f"- **Total Level-A/B PYQ items:** {len(rows)}",
        "",
        "> Observed counts are strictly separated from recency-weighted inferred target shares.",
        "",
    ]
    for sec, obs in observed_by_section.items():
        md_lines.append(f"## {sec.replace('_', ' ').title()} ({obs['total_observed']} items)")
        md_lines.append(f"- Avg estimated solving time: `{obs['avg_estimated_solving_time_sec']}s`")
        md_lines.append(f"- Repeated concept clusters: `{obs['repeated_concept_clusters']}`")
        md_lines.append("- **Top Topics (Observed vs. Inferred Share):**")
        for t, cnt in list(obs["topic_frequency"].items())[:8]:
            share = inferred_weights[sec].get(t, 0.0) * 100
            md_lines.append(f"  - {t}: {cnt} ({share:.1f}% inferred share)")
        md_lines.append("")
    (out_dir / "trend_report.md").write_text("\n".join(md_lines), encoding="utf-8")
    return summary


def _plot_topic_distributions(observed: dict[str, Any], out_path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    fig.suptitle("SSC CGL Tier-I Observed Topic Distribution (Level-A/B PYQs)", fontsize=14, fontweight="bold", color="#0D2147")
    sections = ["reasoning", "general_awareness", "quantitative_aptitude", "english"]
    for ax, sec in zip(axes.flat, sections):
        data = observed.get(sec, {}).get("topic_frequency", {})
        top = list(data.items())[:8]
        if top:
            labels = [k[:24] for k, _ in reversed(top)]
            vals = [v for _, v in reversed(top)]
            ax.barh(labels, vals, color="#0D2147", edgecolor="#FACC15", linewidth=0.8)
        ax.set_title(sec.replace("_", " ").title(), fontsize=11, fontweight="bold", color="#0D2147")
        ax.tick_params(axis="both", labelsize=8)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_difficulty_distributions(observed: dict[str, Any], out_path: Path) -> None:
    sections = ["reasoning", "general_awareness", "quantitative_aptitude", "english"]
    diffs = ["easy", "moderate", "difficult"]
    colors = ["#22C55E", "#FACC15", "#0D2147"]
    x = range(len(sections))
    fig, ax = plt.subplots(figsize=(9, 5))
    bottoms = [0] * len(sections)
    for d, col in zip(diffs, colors):
        vals = [observed.get(s, {}).get("difficulty_distribution", {}).get(d, 0) for s in sections]
        ax.bar(x, vals, bottom=bottoms, label=d.title(), color=col)
        bottoms = [b + v for b, v in zip(bottoms, vals)]
    ax.set_xticks(list(x))
    ax.set_xticklabels([s.replace("_", " ").title() for s in sections])
    ax.set_title("Difficulty Distribution Across Sections", fontsize=13, fontweight="bold", color="#0D2147")
    ax.legend()
    plt.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    res = run_trend_analysis(root / "data" / "question_bank.db", root / "data" / "historical_analysis")
    print("Trend analysis complete. Cycles:", res["cycles_analyzed"], "Total items:", res["total_pyq_items"])


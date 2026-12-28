"""Isolated SSC CGL Tier-II Paper-I Mock Generator (150 Qs, +3 / -1)."""
from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ENGINE_ROOT = Path(__file__).resolve().parents[2]
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from engine.tier2.tier2_db import Tier2DB
from engine.tier2.tier2_extractor import load_tier1_exclusion_fps
from engine.tier2.tier2_parametric import (
    generate_tier2_mains_reasoning_topup,
    generate_tier2_maths_topup_pool,
    generate_tier2_stats_probability_pool,
)
from engine.tier2.tier2_validator import validate_tier2_paper, validate_tier2_question

TIER2_BLUEPRINT = {
    "exam_name": "SSC CGL Tier-II (Paper-I)",
    "total_questions": 150,
    "positive_marks": 3.0,
    "negative_marks": 1.0,
    "merit_marks": 390,
    "qualifying_marks": 60,
    "total_marks": 450,
    "sections": [
        {
            "section_id": "section_1",
            "title": "Section I — Mathematical Abilities & Reasoning",
            "modules": [
                {"module": "mathematical_abilities", "title": "Module I: Mathematical Abilities", "count": 30, "time_min": 30, "qualifying": False},
                {"module": "reasoning", "title": "Module II: Reasoning & General Intelligence", "count": 30, "time_min": 30, "qualifying": False},
            ],
        },
        {
            "section_id": "section_2",
            "title": "Section II — English Language & General Awareness",
            "modules": [
                {"module": "english", "title": "Module I: English Language & Comprehension", "count": 45, "time_min": 40, "qualifying": False},
                {"module": "general_awareness", "title": "Module II: General Awareness", "count": 25, "time_min": 20, "qualifying": False},
            ],
        },
        {
            "section_id": "section_3",
            "title": "Section III — Computer Knowledge (Qualifying)",
            "modules": [
                {"module": "computer_knowledge", "title": "Module I: Computer Knowledge", "count": 20, "time_min": 15, "qualifying": True},
            ],
        },
    ],
}


def _select_diverse(
    pool: list[dict[str, Any]],
    count: int,
    rng: random.Random,
    used_fps: set[str],
    t1_fps: set[str],
    max_per_topic: int = 4,
) -> list[dict[str, Any]]:
    by_topic: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for q in pool:
        fp = q["similarity_fingerprint"]
        if fp in used_fps or fp in t1_fps:
            continue
        ok, _ = validate_tier2_question(q, t1_fps=t1_fps)
        if not ok:
            continue
        by_topic[q.get("topic") or "General"].append(q)

    topics = list(by_topic.keys())
    rng.shuffle(topics)
    for t in topics:
        rng.shuffle(by_topic[t])

    picked: list[dict[str, Any]] = []
    topic_counts: dict[str, int] = defaultdict(int)
    # Round-robin across topics
    progressed = True
    while len(picked) < count and progressed:
        progressed = False
        for t in topics:
            if len(picked) >= count:
                break
            if topic_counts[t] >= max_per_topic or not by_topic[t]:
                continue
            cand = by_topic[t].pop()
            fp = cand["similarity_fingerprint"]
            if fp in used_fps:
                continue
            used_fps.add(fp)
            picked.append(cand)
            topic_counts[t] += 1
            progressed = True

    # Relax max_per_topic if still short
    if len(picked) < count:
        leftover = [q for lst in by_topic.values() for q in lst]
        rng.shuffle(leftover)
        for cand in leftover:
            if len(picked) >= count:
                break
            fp = cand["similarity_fingerprint"]
            if fp not in used_fps:
                used_fps.add(fp)
                picked.append(cand)
    return picked


def generate_tier2_mock(mock_number: int = 1, seed: int = 202801) -> dict[str, Any]:
    rng = random.Random(seed)
    db_path = ENGINE_ROOT / "data" / "tier2_question_bank.db"
    db = Tier2DB(db_path)
    t1_fps = load_tier1_exclusion_fps()
    mock_id = f"OMEGA_TIER2_MOCK_{mock_number:02d}"
    used_fps: set[str] = set(db.get_used_fingerprints(exclude_mock_id=mock_id))

    # Load module pools from tier2_question_bank.db
    def fetch_module(mod: str) -> list[dict[str, Any]]:
        rows = db.conn.execute(
            "SELECT * FROM tier2_questions WHERE module=? AND verification_status='verified'",
            (mod,),
        ).fetchall()
        return [dict(r) for r in rows]

    # 1. Mathematical Abilities (30 Qs: 3 Stats/Prob + 27 diverse Quant)
    maths_pool = fetch_module("mathematical_abilities")
    stats_db = [q for q in maths_pool if any(k in (q.get("topic") or "").lower() for k in ("stat", "probab"))]
    stats_picked = _select_diverse(stats_db, 3, rng, used_fps, t1_fps, max_per_topic=3)
    if len(stats_picked) < 3:
        param_stats = generate_tier2_stats_probability_pool(seed=seed, count_per_type=4)
        stats_picked.extend(_select_diverse(param_stats, 3 - len(stats_picked), rng, used_fps, t1_fps, max_per_topic=3))

    other_maths = [q for q in maths_pool if q["question_id"] not in {s["question_id"] for s in stats_picked}]
    # Add clean SymPy-verified Tier-II top-up for Coordinate Geometry, Heights & Distances, Algebra, Simplification
    db_maths_topics = {q.get("topic") for q in other_maths if validate_tier2_question(q, t1_fps=t1_fps)[0]}
    topup_maths = [
        q for q in generate_tier2_maths_topup_pool(seed=seed)
        if q.get("topic") not in db_maths_topics or sum(1 for x in other_maths if x.get("topic") == q.get("topic") and validate_tier2_question(x, t1_fps=t1_fps)[0]) < 2
    ]
    other_maths.extend(topup_maths)
    maths_picked = _select_diverse(other_maths, 30 - len(stats_picked), rng, used_fps, t1_fps, max_per_topic=3) + stats_picked
    rng.shuffle(maths_picked)

    # 2. Reasoning & General Intelligence (30 Qs: Mains 2024 PYQs + Tier-II top-up)
    reas_pool = fetch_module("reasoning")
    reas_picked = _select_diverse(reas_pool, 30, rng, used_fps, t1_fps, max_per_topic=5)
    if len(reas_picked) < 30:
        topup = generate_tier2_mains_reasoning_topup(seed=seed, count=30 - len(reas_picked) + 25)
        reas_picked.extend(_select_diverse(topup, 30 - len(reas_picked), rng, used_fps, t1_fps, max_per_topic=20))

    # 3. English Language & Comprehension (45 Qs: >=2 RC groups + 1 5-blank Cloze + standalone)
    eng_pool = fetch_module("english")
    by_group: dict[str, list[dict[str, Any]]] = defaultdict(list)
    standalone_eng: list[dict[str, Any]] = []
    for q in eng_pool:
        if q.get("group_id") and q.get("passage_text"):
            by_group[q["group_id"]].append(q)
        elif not q.get("group_id"):
            standalone_eng.append(q)

    eng_groups_picked: list[dict[str, Any]] = []
    rc_groups = [
        (gid, sorted(qs, key=lambda x: x["question_id"]))
        for gid, qs in by_group.items()
        if qs[0].get("group_type") == "reading_comprehension" and len(qs) >= 3
    ]
    cloze_groups = [
        (gid, sorted(qs, key=lambda x: x["question_id"]))
        for gid, qs in by_group.items()
        if qs[0].get("group_type") == "cloze_test" and len(qs) >= 5
    ]
    rng.shuffle(rc_groups)
    rng.shuffle(cloze_groups)

    rc_added = 0
    for gid, qs in rc_groups:
        if rc_added >= 2:
            break
        valid_qs = [q for q in qs[:5] if validate_tier2_question(q, t1_fps=t1_fps)[0] and q["similarity_fingerprint"] not in used_fps]
        if len(valid_qs) >= 3:
            for q in valid_qs:
                used_fps.add(q["similarity_fingerprint"])
                eng_groups_picked.append(q)
            rc_added += 1

    if cloze_groups:
        import re as _re
        for gid, qs in cloze_groups:
            valid_qs = [q for q in qs[:5] if validate_tier2_question(q, t1_fps=t1_fps)[0] and q["similarity_fingerprint"] not in used_fps]
            if len(valid_qs) == 5:
                p_txt = valid_qs[0]["passage_text"] or ""
                # Only truncate 10-blank passages if (5) ends a full sentence cleanly before (6)
                if "(6)" in p_txt:
                    idx6 = p_txt.index("(6)")
                    m5 = _re.search(r"\(5\)[^.!?]*[.!?]", p_txt[:idx6])
                    if not m5:
                        continue
                    p_txt = p_txt[: m5.end()].strip()
                for q in valid_qs:
                    q["passage_text"] = p_txt
                    used_fps.add(q["similarity_fingerprint"])
                    eng_groups_picked.append(q)
                break

    standalone_needed = 45 - len(eng_groups_picked)
    eng_standalone_picked = _select_diverse(standalone_eng, standalone_needed, rng, used_fps, t1_fps, max_per_topic=6)
    eng_picked = eng_standalone_picked + eng_groups_picked

    # 4. General Awareness (25 Qs)
    ga_pool = fetch_module("general_awareness")
    ga_picked = _select_diverse(ga_pool, 25, rng, used_fps, t1_fps, max_per_topic=5)

    # 5. Computer Knowledge (20 Qs — prioritize Mains 2024 Level-A first, then YCT PYQs)
    comp_pool = fetch_module("computer_knowledge")
    comp_a = [q for q in comp_pool if q.get("source_type") == "official_mains_pyq"]
    comp_b = [q for q in comp_pool if q.get("source_type") != "official_mains_pyq"]
    comp_picked = _select_diverse(comp_a, 10, rng, used_fps, t1_fps, max_per_topic=10)
    comp_picked.extend(_select_diverse(comp_b, 20 - len(comp_picked), rng, used_fps, t1_fps, max_per_topic=20))

    # Assemble 1..150 in official Section I -> II -> III order
    ordered = maths_picked + reas_picked + eng_picked + ga_picked + comp_picked
    for idx, q in enumerate(ordered, 1):
        q["qno"] = idx

    paper = {
        "mock_id": f"OMEGA_TIER2_MOCK_{mock_number:02d}",
        "mock_number": mock_number,
        "seed": seed,
        "blueprint": TIER2_BLUEPRINT,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "questions": ordered,
    }
    report = validate_tier2_paper(paper)
    paper["validation_report"] = report
    db.close()
    return paper


if __name__ == "__main__":
    p = generate_tier2_mock(1, 202801)
    print(json.dumps(p["validation_report"], indent=2))

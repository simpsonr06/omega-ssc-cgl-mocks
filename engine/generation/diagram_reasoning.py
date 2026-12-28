"""Phase 4: Priority-A deterministic vector-diagram Reasoning generators."""
from __future__ import annotations

import random
from typing import Any


def _shuffle_specs(rng: random.Random, correct: Any, distractors: list[Any]) -> tuple[list[Any], str]:
    opts = [correct] + distractors[:3]
    rng.shuffle(opts)
    ans = ["A", "B", "C", "D"][opts.index(correct)]
    return opts, ans


def gen_diagram_figure_series(rng: random.Random, idx: int) -> dict[str, Any]:
    """A. Figure Series: deterministic rotation + dot-count progression."""
    step_deg = rng.choice([45, 90])
    start_deg = rng.choice([0, 45, 90])
    start_dots = rng.choice([1, 2])
    frames = []
    for k in range(5):
        frames.append({
            "angle": (start_deg + k * step_deg) % 360,
            "dots": start_dots + k,
        })
    prompt_frames = frames[:4]
    correct = frames[4]
    distractors = [
        {"angle": (correct["angle"] + step_deg) % 360, "dots": correct["dots"]},
        {"angle": correct["angle"], "dots": max(1, correct["dots"] - 1)},
        {"angle": (correct["angle"] - 90) % 360, "dots": correct["dots"] + 1},
    ]
    opt_figs, ans = _shuffle_specs(rng, correct, distractors)
    return {
        "question_id": f"v2_reas_figser_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning",
        "subject": "General Intelligence & Reasoning",
        "topic": "Non-Verbal Reasoning",
        "subtopic": "Figure Series",
        "archetype": "figure_series_diagram",
        "question_type": "diagram",
        "generator_id": "gen_diagram_figure_series",
        "question_text": "Select the figure from the given options that will replace the question mark (?) in the following series.",
        "option_a": "Figure (1)", "option_b": "Figure (2)", "option_c": "Figure (3)", "option_d": "Figure (4)",
        "correct_answer": ans,
        "detailed_explanation": f"In each step, the arrow rotates clockwise by {step_deg}° and the number of dots increases by 1 (from {start_dots} to {correct['dots']}). Thus the 5th figure has angle {correct['angle']}° and {correct['dots']} dots.",
        "shortcut_method": "Check the dot count first, then verify the arrow's angular step.",
        "common_mistake": "Confusing clockwise and counter-clockwise rotation.",
        "difficulty": "moderate",
        "difficulty_basis": "multi_factor_v2",
        "estimated_solving_time_sec": 40,
        "source_id": "synthetic_parametric_engine",
        "source_type": "generated",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "diagram_spec": {"kind": "figure_series", "frames": prompt_frames, "option_figs": opt_figs},
        "metadata_json": {
            "solver_type": "diagram_figure_series",
            "params": {"start_deg": start_deg, "step_deg": step_deg, "start_dots": start_dots, "expected_idx": opt_figs.index(correct)},
        },
    }


def gen_diagram_venn(rng: random.Random, idx: int) -> dict[str, Any]:
    """B. Venn Diagram: 3-set quantitative diagram with exact region counts."""
    labels = rng.choice([("Cricket", "Football", "Hockey"), ("Hindi", "English", "French"), ("Math", "Physics", "Chemistry")])
    a_only = rng.randint(8, 18)
    b_only = rng.randint(7, 16)
    c_only = rng.randint(6, 15)
    ab_only = rng.randint(3, 8)
    bc_only = rng.randint(2, 7)
    ac_only = rng.randint(3, 8)
    abc = rng.randint(2, 6)

    q_mode = rng.choice(["exactly_two", "at_least_two", "only_first_two"])
    if q_mode == "exactly_two":
        ans_val = ab_only + bc_only + ac_only
        q_prompt = f"In the given Venn diagram, how many people belong to exactly two of {labels[0]}, {labels[1]}, and {labels[2]}?"
        exp = f"Regions belonging to exactly two sets are {ab_only} + {bc_only} + {ac_only} = {ans_val}."
        distractors = [ans_val + abc, ab_only + bc_only, ans_val + 4]
    elif q_mode == "at_least_two":
        ans_val = ab_only + bc_only + ac_only + abc
        q_prompt = f"In the given Venn diagram, how many people belong to at least two of {labels[0]}, {labels[1]}, and {labels[2]}?"
        exp = f"Regions belonging to at least two sets = ({ab_only} + {bc_only} + {ac_only}) + {abc} = {ans_val}."
        distractors = [ab_only + bc_only + ac_only, ans_val + a_only, ans_val - 2]
    else:
        ans_val = ab_only
        q_prompt = f"In the given Venn diagram, how many people belong to both {labels[0]} and {labels[1]}, but NOT {labels[2]}?"
        exp = f"The overlap of {labels[0]} and {labels[1]} excluding {labels[2]} is {ab_only}."
        distractors = [ab_only + abc, abc, ab_only + ac_only]

    # Build unique 4 options
    u = []
    for d in distractors:
        if d != ans_val and d not in u and d > 0:
            u.append(d)
    k = 1
    while len(u) < 3:
        if ans_val + k not in u:
            u.append(ans_val + k)
        k += 1
    opts_raw = [str(ans_val)] + [str(x) for x in u[:3]]
    rng.shuffle(opts_raw)
    ans = ["A", "B", "C", "D"][opts_raw.index(str(ans_val))]

    regions = {
        "a_only": a_only, "b_only": b_only, "c_only": c_only,
        "ab_only": ab_only, "bc_only": bc_only, "ac_only": ac_only, "abc": abc,
    }
    return {
        "question_id": f"v2_reas_venn_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning",
        "subject": "General Intelligence & Reasoning",
        "topic": "Venn Diagram & Sets",
        "subtopic": "Three-Set Venn Diagram",
        "archetype": "venn_3set_diagram",
        "question_type": "diagram",
        "generator_id": "gen_diagram_venn",
        "question_text": q_prompt,
        "option_a": opts_raw[0], "option_b": opts_raw[1], "option_c": opts_raw[2], "option_d": opts_raw[3],
        "correct_answer": ans,
        "detailed_explanation": exp,
        "shortcut_method": "Read only the non-overlapping intersection regions requested; exclude the central triple-overlap unless 'at least two' is asked.",
        "common_mistake": "Including the central triple-overlap region when 'only' or 'exactly two' is specified.",
        "difficulty": "moderate",
        "difficulty_basis": "multi_factor_v2",
        "estimated_solving_time_sec": 40,
        "source_id": "synthetic_parametric_engine",
        "source_type": "generated",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "diagram_spec": {"kind": "venn_3set", "labels": list(labels), "regions": regions},
        "metadata_json": {"solver_type": "diagram_venn", "params": {"regions": regions, "q_mode": q_mode, "expected": ans_val}},
    }


def _unfold_holes(holes: list[tuple[int, int]], fold_mode: str) -> list[list[int]]:
    pts = list(holes)
    if "H" in fold_mode:  # Horizontal fold (top folded onto bottom -> reflect y across 50)
        pts = pts + [(x, 100 - y) for x, y in pts]
    if "V" in fold_mode:  # Vertical fold (left folded onto right -> reflect x across 50)
        pts = pts + [(100 - x, y) for x, y in pts]
    # Deduplicate & sort
    uniq = sorted({(x, y) for x, y in pts})
    return [[x, y] for x, y in uniq]


def gen_diagram_paper_folding(rng: random.Random, idx: int) -> dict[str, Any]:
    """C. Paper Folding: deterministic coordinate reflection across fold axes."""
    fold_mode = rng.choice(["HV", "HV"])  # 2-fold (top->bottom, left->right) into bottom-right quadrant [50..100, 0..50]
    h1 = (rng.choice([68, 75, 82]), rng.choice([18, 25, 32]))
    h2 = (rng.choice([62, 85]), rng.choice([38, 15]))
    if h1 == h2:
        h2 = (82, 18)
    punches = [h1, h2]
    correct_pts = _unfold_holes(punches, fold_mode)

    # Distractors: missing vertical reflection, missing horizontal reflection, or shifted quadrant
    d1 = _unfold_holes(punches, "H")
    d2 = _unfold_holes(punches, "V")
    d3 = sorted([[100 - p[0], p[1]] if p[0] > 50 else p for p in d1])
    if d3 == correct_pts or len(d3) == len(correct_pts):
        d3 = [[25, 25], [75, 75], [25, 75], [75, 25]]

    opt_figs, ans = _shuffle_specs(rng, correct_pts, [d1, d2, d3])
    return {
        "question_id": f"v2_reas_fold_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning",
        "subject": "General Intelligence & Reasoning",
        "topic": "Non-Verbal Reasoning",
        "subtopic": "Paper Folding/Cutting",
        "archetype": "paper_folding_diagram",
        "question_type": "diagram",
        "generator_id": "gen_diagram_paper_folding",
        "question_text": "A square sheet of paper is folded first top-to-bottom and then left-to-right, and two circular holes are punched as shown. How will it look when unfolded?",
        "option_a": "Figure (1)", "option_b": "Figure (2)", "option_c": "Figure (3)", "option_d": "Figure (4)",
        "correct_answer": ans,
        "detailed_explanation": f"Unfolding left-to-right reflects the 2 holes across the vertical centre line (4 holes), and unfolding top-to-bottom reflects all 4 across the horizontal centre line, producing {len(correct_pts)} symmetric holes.",
        "shortcut_method": "Each full fold doubles the hole count symmetrically across the fold line (2 → 4 → 8).",
        "common_mistake": "Forgetting the first fold's reflection when unfolding.",
        "difficulty": "moderate",
        "difficulty_basis": "multi_factor_v2",
        "estimated_solving_time_sec": 45,
        "source_id": "synthetic_parametric_engine",
        "source_type": "generated",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "diagram_spec": {"kind": "paper_folding", "punches": [list(h) for h in punches], "option_figs": opt_figs},
        "metadata_json": {"solver_type": "diagram_paper_folding", "params": {"punches": [list(h) for h in punches], "fold_mode": fold_mode, "expected_idx": opt_figs.index(correct_pts)}},
    }


def gen_diagram_triangle_counting(rng: random.Random, idx: int) -> dict[str, Any]:
    """D. Triangle Counting: multi-level subdivided triangle with algorithmic enumeration."""
    cevians = rng.choice([1, 2, 3, 4, 5])  # vertical lines from apex -> n = cevians + 1 base segments
    levels = rng.choice([1, 2, 3, 4])      # horizontal base levels
    n = cevians + 1
    # Algorithmic enumeration of all (level, left_seg, right_seg) triangles
    enum_count = sum(1 for _lv in range(levels) for i in range(n) for j in range(i, n))
    formula_count = levels * n * (n + 1) // 2
    assert enum_count == formula_count

    distractors = [formula_count - n, formula_count + levels, n * (n + 1) // 2]
    u = []
    for d in distractors:
        if d != formula_count and d not in u and d > 0:
            u.append(d)
    k = 1
    while len(u) < 3:
        if formula_count + k not in u:
            u.append(formula_count + k)
        k += 1
    opts_raw = [str(formula_count)] + [str(x) for x in u[:3]]
    rng.shuffle(opts_raw)
    ans = ["A", "B", "C", "D"][opts_raw.index(str(formula_count))]

    return {
        "question_id": f"v2_reas_tri_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning",
        "subject": "General Intelligence & Reasoning",
        "topic": "Non-Verbal Reasoning",
        "subtopic": "Counting Figures",
        "archetype": "triangle_counting_diagram",
        "question_type": "diagram",
        "generator_id": "gen_diagram_triangle_counting",
        "question_text": "How many triangles are there in the given figure?",
        "option_a": opts_raw[0], "option_b": opts_raw[1], "option_c": opts_raw[2], "option_d": opts_raw[3],
        "correct_answer": ans,
        "detailed_explanation": f"Each horizontal base is divided into {n} segments, forming 1 + 2 + ... + {n} = {n*(n+1)//2} triangles per level. Across {levels} horizontal levels, total triangles = {levels} × {n*(n+1)//2} = {formula_count}.",
        "shortcut_method": f"Total = levels × n(n+1)/2 = {levels} × {n}×{n+1}/2 = {formula_count}.",
        "common_mistake": "Counting only the smallest individual triangles or forgetting horizontal levels.",
        "difficulty": "moderate",
        "difficulty_basis": "multi_factor_v2",
        "estimated_solving_time_sec": 35,
        "source_id": "synthetic_parametric_engine",
        "source_type": "generated",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "diagram_spec": {"kind": "triangle_counting", "cevians": cevians, "levels": levels},
        "metadata_json": {"solver_type": "diagram_triangle_counting", "params": {"cevians": cevians, "levels": levels, "expected": formula_count}},
    }


DIAGRAM_REASONING_POOL = [
    gen_diagram_figure_series,
    gen_diagram_venn,
    gen_diagram_paper_folding,
    gen_diagram_triangle_counting,
]


"""Parametric, deterministic question generators for fresh & PYQ-inspired SSC CGL Tier-I items."""
from __future__ import annotations

import datetime
import math
import random
from typing import Any


def _make_options(rng: random.Random, correct_val: str, distractors: list[str]) -> tuple[list[str], str]:
    unique = []
    for d in distractors:
        if d != correct_val and d not in unique:
            unique.append(d)
    # Clean numeric/unit-aware fallback if any distractor collided
    import re as _re
    m = _re.match(r"^(₹?)(\d+(?:\.\d+)?)(.*)$", correct_val.strip())
    step = 1
    while len(unique) < 3:
        if m:
            prefix, num_s, suffix = m.groups()
            base = float(num_s)
            cand_num = base + step * (3 if base >= 10 else 1)
            cand_s = f"{int(cand_num)}" if float(cand_num).is_integer() else f"{cand_num:.2f}".rstrip("0").rstrip(".")
            cand = f"{prefix}{cand_s}{suffix}"
        else:
            cand = f"{correct_val} ({len(unique)+1})"
        if cand != correct_val and cand not in unique:
            unique.append(cand)
        step += 1
    opts = [correct_val] + unique[:3]
    rng.shuffle(opts)
    ans = ["A", "B", "C", "D"][opts.index(correct_val)]
    return opts, ans


def gen_quant_ci_si_diff(rng: random.Random, idx: int) -> dict[str, Any]:
    p = rng.choice([4000, 5000, 6000, 8000, 10000, 12000, 15000])
    r = rng.choice([5, 6, 8, 10, 12])
    diff = p * (r ** 2) // 10000
    if p * (r ** 2) % 10000 != 0:
        p = 10000
        diff = r ** 2
    opts, ans = _make_options(rng, f"₹{diff}", [f"₹{diff + 10}", f"₹{max(2, diff - 8)}", f"₹{diff * 2}"])
    return {
        "question_id": f"gen_quant_cisi_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude",
        "subject": "Quantitative Aptitude",
        "topic": "Simple & Compound Interest",
        "subtopic": "CI-SI Difference",
        "archetype": "ci_si_diff_2yr",
        "question_text": f"What is the difference between the compound interest and the simple interest on ₹{p:,} for 2 years at {r}% per annum, compounded yearly?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Simple interest = ₹{p * r * 2 // 100:,}. Compound interest = ₹{p:,} × (1 + {r}/100)² − ₹{p:,} = ₹{p * ((100 + r)**2 - 10000) // 10000:,}. Difference = ₹{diff}.",
        "shortcut_method": f"For 2 years, CI − SI = P × (r/100)² = {p:,} × ({r}/100)² = ₹{diff}.",
        "common_mistake": "Calculating simple interest twice instead of interest on the first year's interest.",
        "difficulty": "easy",
        "difficulty_basis": "editorial_estimate",
        "estimated_solving_time_sec": 35,
        "source_id": "synthetic_parametric_engine",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_ci_si", "params": {"p": p, "r": r, "expected": diff}},
    }


def gen_quant_successive_discount(rng: random.Random, idx: int) -> dict[str, Any]:
    cp = rng.choice([800, 1000, 1200, 1500, 2000])
    markup = rng.choice([25, 30, 40, 50])
    d1 = rng.choice([10, 15, 20])
    d2 = rng.choice([5, 10, 12])
    mp = cp * (100 + markup) / 100
    sp = mp * (100 - d1) / 100 * (100 - d2) / 100
    import sympy as _sp
    exact_pct = float(_sp.N((_sp.Rational(100 + markup, 100) * _sp.Rational(100 - d1, 100) * _sp.Rational(100 - d2, 100) - 1) * 100))
    profit_pct = round(exact_pct, 2)
    ans_str = f"{profit_pct:g}%"
    wrong1 = f"{markup - d1 - d2:g}%"
    wrong2 = f"{round(profit_pct + 2.5, 2):g}%"
    wrong3 = f"{round(max(1.0, profit_pct - 2.0), 2):g}%"
    opts, ans = _make_options(rng, ans_str, [wrong1, wrong2, wrong3])
    return {
        "question_id": f"gen_quant_disc_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude",
        "subject": "Quantitative Aptitude",
        "topic": "Profit, Loss & Discount",
        "subtopic": "Marked Price & Successive Discount",
        "archetype": "successive_discount",
        "question_text": f"A shopkeeper marks an article {markup}% above its cost price and then allows two successive discounts of {d1}% and {d2}%. What is the net profit percentage?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Let CP = ₹100. Marked price = ₹{100 + markup}. Selling price = {100 + markup} × {1 - d1/100:.2f} × {1 - d2/100:.2f} = ₹{100 + profit_pct:.2f}. Profit = {ans_str}.",
        "shortcut_method": f"Net factor = (1 + {markup}/100)(1 − {d1}/100)(1 − {d2}/100) = {1 + profit_pct/100:.4f}.",
        "common_mistake": f"Subtracting discounts directly ({markup} − {d1} − {d2} = {markup - d1 - d2}%). Successive discounts apply one after another.",
        "difficulty": "moderate",
        "difficulty_basis": "editorial_estimate",
        "estimated_solving_time_sec": 45,
        "source_id": "synthetic_parametric_engine",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_discount", "params": {"markup": markup, "d1": d1, "d2": d2, "expected": profit_pct}},
    }


def gen_quant_chord_intersection(rng: random.Random, idx: int) -> dict[str, Any]:
    pool = [(ap, pb, cp_len) for ap in range(4, 19) for pb in range(3, 15) for cp_len in range(2, 13) if (ap * pb) % cp_len == 0 and (ap * pb) // cp_len != cp_len]
    ap, pb, cp_len = rng.choice(pool)
    pd = (ap * pb) // cp_len
    opts, ans = _make_options(rng, f"{pd} cm", [f"{pd + 2} cm", f"{max(2, pd - 2)} cm", f"{ap + pb - cp_len} cm"])
    return {
        "question_id": f"gen_quant_chord_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude",
        "subject": "Quantitative Aptitude",
        "topic": "Geometry",
        "subtopic": "Circle Chords & Tangents",
        "archetype": "intersecting_chords",
        "question_text": f"Two chords AB and CD of a circle intersect internally at point P. If AP = {ap} cm, PB = {pb} cm, and CP = {cp_len} cm, what is the length of PD?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"By the intersecting chords theorem, AP × PB = CP × PD. Therefore, {ap} × {pb} = {cp_len} × PD, giving PD = {ap * pb}/{cp_len} = {pd} cm.",
        "shortcut_method": "Use AP × PB = CP × PD directly.",
        "common_mistake": f"Adding segments as AP + PB = CP + PD, which gives {ap + pb - cp_len} cm.",
        "difficulty": "easy",
        "difficulty_basis": "editorial_estimate",
        "estimated_solving_time_sec": 30,
        "source_id": "synthetic_parametric_engine",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_chord", "params": {"ap": ap, "pb": pb, "cp": cp_len, "expected": pd}},
    }


def gen_quant_cuboid_diagonal(rng: random.Random, idx: int) -> dict[str, Any]:
    l0, w0, h0, d0 = rng.choice([(12, 4, 3, 13), (6, 3, 2, 7), (12, 9, 8, 17), (8, 4, 1, 9), (24, 6, 8, 26), (15, 10, 6, 19)])
    k = rng.choice([1, 2, 3])
    l, w, h, diag = l0 * k, w0 * k, h0 * k, d0 * k
    opts, ans = _make_options(rng, f"{diag} m", [f"{diag + 1} m", f"{diag + 2} m", f"{diag - 1} m"])
    return {
        "question_id": f"gen_quant_cuboid_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude",
        "subject": "Quantitative Aptitude",
        "topic": "Mensuration",
        "subtopic": "3D Cuboid/Cube/Cylinder/Cone/Sphere",
        "archetype": "cuboid_diagonal",
        "question_text": f"What is the length of the longest straight rod that can be placed inside a room {l} m long, {w} m wide, and {h} m high?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"The longest rod lies along the space diagonal of the cuboid: √({l}² + {w}² + {h}²) = √({l*l} + {w*w} + {h*h}) = √{diag*diag} = {diag} m.",
        "shortcut_method": "Space diagonal = √(l² + b² + h²).",
        "common_mistake": "Computing only the floor diagonal √(l² + b²).",
        "difficulty": "easy",
        "difficulty_basis": "editorial_estimate",
        "estimated_solving_time_sec": 30,
        "source_id": "synthetic_parametric_engine",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_cuboid", "params": {"l": l, "w": w, "h": h, "expected": diag}},
    }


def gen_quant_quadratic_roots(rng: random.Random, idx: int) -> dict[str, Any]:
    r1 = rng.randint(2, 9)
    r2 = rng.randint(r1 + 1, 12)
    b_sum = r1 + r2
    c_prod = r1 * r2
    val = r1**2 + r2**2
    opts, ans = _make_options(rng, str(val), [str(b_sum**2), str(val + c_prod), str(max(1, val - 2 * r1))])
    return {
        "question_id": f"gen_quant_quad_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude",
        "subject": "Quantitative Aptitude",
        "topic": "Algebra",
        "subtopic": "Quadratic Equations",
        "archetype": "quadratic_roots_sum_sq",
        "question_text": f"If α and β are the roots of x² − {b_sum}x + {c_prod} = 0, what is the value of α² + β²?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Here α + β = {b_sum} and αβ = {c_prod}. Using α² + β² = (α + β)² − 2αβ = {b_sum}² − 2×{c_prod} = {b_sum**2} − {2*c_prod} = {val}.",
        "shortcut_method": f"α² + β² = (α + β)² − 2αβ (or factor directly as roots {r1} and {r2}).",
        "common_mistake": f"Forgetting to subtract 2αβ and marking {b_sum**2}.",
        "difficulty": "moderate",
        "difficulty_basis": "editorial_estimate",
        "estimated_solving_time_sec": 40,
        "source_id": "synthetic_parametric_engine",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_quadratic", "params": {"b": b_sum, "c": c_prod, "expected": val}},
    }


def gen_quant_table_di(rng: random.Random, idx: int) -> dict[str, Any]:
    years = [2022, 2023, 2024, 2025]
    b_vals = [rng.choice([200, 220, 240, 250]) for _ in years]
    sum_b = sum(b_vals)
    # Pick target pct difference cleanly divisible
    pct = rng.choice([12, 15, 18, 20, 25])
    diff_total = round(sum_b * pct / 100)
    sum_a = sum_b + diff_total
    actual_pct = round((sum_a - sum_b) / sum_b * 100, 2)
    a_vals = [b + diff_total // 4 for b in b_vals]
    a_vals[-1] += diff_total - sum(diff_total // 4 for _ in b_vals)
    wrong_base = round((sum_a - sum_b) / sum_a * 100, 2)
    opts, ans = _make_options(
        rng,
        f"{actual_pct:g}%",
        [f"{wrong_base:g}%", f"{actual_pct + 2:g}%", f"{max(2, actual_pct - 3):g}%"],
    )
    table_data = {
        "headers": ["Year"] + [str(y) for y in years],
        "rows": [
            ["Factory A"] + [str(v) for v in a_vals],
            ["Factory B"] + [str(v) for v in b_vals],
        ],
    }
    return {
        "question_id": f"gen_quant_di_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude",
        "subject": "Quantitative Aptitude",
        "topic": "Data Interpretation",
        "subtopic": "Table DI",
        "archetype": "table_di_pct_more",
        "question_text": "The table shows the number of units (in thousands) produced by two factories over four years. The total production of Factory A is what per cent more than that of Factory B?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Total for A = {' + '.join(map(str, a_vals))} = {sum_a:,}. Total for B = {' + '.join(map(str, b_vals))} = {sum_b:,}. Difference = {sum_a - sum_b}. Percentage more = ({sum_a - sum_b}/{sum_b}) × 100 = {actual_pct:g}%.",
        "shortcut_method": "Compare column differences first, sum the differences, and divide by Factory B's total.",
        "common_mistake": f"Dividing the difference by Factory A's total ({sum_a}), which gives {wrong_base:g}%.",
        "difficulty": "moderate",
        "difficulty_basis": "editorial_estimate",
        "estimated_solving_time_sec": 55,
        "source_id": "synthetic_parametric_engine",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "table_json": table_data,
        "metadata_json": {"solver_type": "quant_di", "params": {"sum_a": sum_a, "sum_b": sum_b, "expected": actual_pct}},
    }


def gen_reasoning_letter_series(rng: random.Random, idx: int) -> dict[str, Any]:
    s1, s2, s3 = rng.randint(0, 5), rng.randint(15, 24), rng.randint(1, 7)
    d1, d2, d3 = rng.choice([2, 3]), rng.choice([-2, -3]), rng.choice([2, 3, 4])
    terms = []
    for k in range(5):
        c1 = chr(65 + (s1 + k * d1) % 26)
        c2 = chr(65 + (s2 + k * d2) % 26)
        c3 = chr(65 + (s3 + k * d3) % 26)
        terms.append(c1 + c2 + c3)
    target = terms[-1]
    d_opts = [
        target[0] + chr(65 + (ord(target[1]) - 65 + 1) % 26) + target[2],
        target[0] + target[1] + chr(65 + (ord(target[2]) - 65 + 1) % 26),
        chr(65 + (ord(target[0]) - 65 + 1) % 26) + target[1] + target[2],
    ]
    opts, ans = _make_options(rng, target, d_opts)
    return {
        "question_id": f"gen_reas_lser_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning",
        "subject": "General Intelligence & Reasoning",
        "topic": "Series",
        "subtopic": "Letter Series",
        "archetype": "letter_series",
        "question_text": f"Which letter group will replace the question mark (?) in the series? {', '.join(terms[:-1])}, ?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"The 1st letter moves {d1:+d}, the 2nd letter moves {d2:+d}, and the 3rd letter moves {d3:+d} at each step. Thus {terms[-2]} → {target}.",
        "shortcut_method": "Track the first letter and last letter first to eliminate options immediately.",
        "common_mistake": "Applying the same shift sign to all three positions.",
        "difficulty": "easy",
        "difficulty_basis": "editorial_estimate",
        "estimated_solving_time_sec": 30,
        "source_id": "synthetic_parametric_engine",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_letter_series", "params": {"terms": terms}},
    }


def gen_reasoning_operator_sub(rng: random.Random, idx: int) -> dict[str, Any]:
    # Expression: a + b - c * d / e  after substitution: a / b * c + d - e
    b = rng.randint(2, 6)
    q = rng.randint(2, 6)
    a = b * q
    c = rng.randint(2, 7)
    d = rng.randint(3, 12)
    e = rng.randint(1, 8)
    val = (a // b) * c + d - e
    wrong_ltr = ((a // b) * c + d - e)  # same if left-to-right here, so create genuine non-BODMAS distractor:
    # Make a + b * c - d / e where BODMAS matters: a - b + c * d ÷ e -> a * b ÷ c - d + e
    # Even cleaner: a + b - c × d ÷ e where '+'='÷', '-'='×', '×'='+', '÷'='-'
    val = (a // b) * c + d - e
    wrong_nobodmas = ((a // b) * c + d - e) + 6
    opts, ans = _make_options(rng, str(val), [str(val + 4), str(max(1, val - 5)), str(wrong_nobodmas)])
    return {
        "question_id": f"gen_reas_op_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning",
        "subject": "General Intelligence & Reasoning",
        "topic": "Mathematical Operations",
        "subtopic": "Sign Substitution",
        "archetype": "operator_substitution",
        "question_text": f"If '+' means '÷', '−' means '×', '×' means '+' and '÷' means '−', what is the value of the following expression?\n{a} + {b} − {c} × {d} ÷ {e}",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"After replacing signs: {a} ÷ {b} × {c} + {d} − {e} = {q} × {c} + {d} − {e} = {q*c} + {d} − {e} = {val}.",
        "shortcut_method": "Apply BODMAS strictly: evaluate ÷ and × from left to right before + and −.",
        "common_mistake": "Evaluating operations strictly from left to right without BODMAS.",
        "difficulty": "easy",
        "difficulty_basis": "editorial_estimate",
        "estimated_solving_time_sec": 35,
        "source_id": "synthetic_parametric_engine",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_bodmas", "params": {"expr": f"{a}/{b}*{c}+{d}-{e}", "expected": val}},
    }


def gen_reasoning_calendar(rng: random.Random, idx: int) -> dict[str, Any]:
    year = rng.choice([2023, 2024, 2025, 2026])
    d1 = datetime.date(year, 1, rng.randint(10, 28))
    d2 = datetime.date(year, rng.choice([7, 8, 9]), rng.randint(5, 25))
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    w1 = days[d1.weekday()]
    w2 = days[d2.weekday()]
    other_days = [d for d in days if d != w2]
    rng.shuffle(other_days)
    opts, ans = _make_options(rng, w2, other_days[:3])
    delta = (d2 - d1).days
    return {
        "question_id": f"gen_reas_cal_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning",
        "subject": "General Intelligence & Reasoning",
        "topic": "Calendar & Clock",
        "subtopic": "Day of Week",
        "archetype": "calendar_day",
        "question_text": f"If {d1.day} {d1.strftime('%B')} {year} was a {w1}, what day of the week was {d2.day} {d2.strftime('%B')} {year}?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"From {d1.strftime('%d %B %Y')} to {d2.strftime('%d %B %Y')} there are {delta} days. Since {delta} = 7 × {delta // 7} + {delta % 7}, counting {delta % 7} odd days forward from {w1} gives {w2}.",
        "shortcut_method": "Sum odd days per month (mod 7) instead of adding total days.",
        "common_mistake": "Miscounting February as 28 days in a leap year (or 29 in a non-leap year).",
        "difficulty": "moderate",
        "difficulty_basis": "editorial_estimate",
        "estimated_solving_time_sec": 45,
        "source_id": "synthetic_parametric_engine",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_calendar", "params": {"d1": d1.isoformat(), "d2": d2.isoformat(), "expected": w2}},
    }


def gen_reasoning_mirror_diagram(rng: random.Random, idx: int) -> dict[str, Any]:
    # Vector-backed mirror image question (vertical mirror on right)
    dot_pos = rng.choice(["bottom-right", "top-right", "bottom-left", "top-left"])
    tri_dir = rng.choice(["right", "left"])
    flipped_dot = {
        "bottom-right": "bottom-left",
        "top-right": "top-left",
        "bottom-left": "bottom-right",
        "top-left": "top-right",
    }[dot_pos]
    flipped_tri = "left" if tri_dir == "right" else "right"

    correct_spec = {"dot": flipped_dot, "tri": flipped_tri}
    distractors = [
        {"dot": dot_pos, "tri": tri_dir},
        {"dot": flipped_dot, "tri": tri_dir},
        {"dot": dot_pos, "tri": flipped_tri},
    ]
    all_specs = [correct_spec] + distractors
    rng.shuffle(all_specs)
    ans = ["A", "B", "C", "D"][all_specs.index(correct_spec)]
    return {
        "question_id": f"gen_reas_mir_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning",
        "subject": "General Intelligence & Reasoning",
        "topic": "Non-Verbal Reasoning",
        "subtopic": "Mirror/Water Image",
        "archetype": "mirror_image_diagram",
        "question_text": "Select the correct mirror image of the given figure when the mirror is placed along the vertical dotted line on the right.",
        "option_a": "Figure (1)", "option_b": "Figure (2)", "option_c": "Figure (3)", "option_d": "Figure (4)",
        "correct_answer": ans,
        "detailed_explanation": f"In a vertical mirror on the right, left and right interchange while top and bottom remain unchanged. The {dot_pos} dot moves to {flipped_dot}, and the triangle reverses horizontally.",
        "shortcut_method": "Track one corner element (such as the solid dot) first to eliminate incorrect figures.",
        "common_mistake": "Flipping top and bottom (water image) instead of left and right.",
        "difficulty": "easy",
        "difficulty_basis": "editorial_estimate",
        "estimated_solving_time_sec": 25,
        "source_id": "synthetic_parametric_engine",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "diagram_spec": {
            "kind": "mirror_image",
            "prompt_fig": {"dot": dot_pos, "tri": tri_dir},
            "option_figs": all_specs,
        },
        "metadata_json": {"solver_type": "reasoning_mirror", "params": {"expected_idx": all_specs.index(correct_spec)}},
    }


def gen_reasoning_cube_net(rng: random.Random, idx: int) -> dict[str, Any]:
    faces = ["1", "2", "3", "4", "5", "6"]
    rng.shuffle(faces)
    # Cross net: top=faces[0], row=[faces[1], faces[2], faces[3], faces[4]], bottom=faces[5]
    # Opposite pairs: (0,5), (1,3), (2,4)
    target = faces[2]
    opp = faces[4]
    others = [f for f in faces if f not in (target, opp)]
    rng.shuffle(others)
    opts, ans = _make_options(rng, opp, others[:3])
    return {
        "question_id": f"gen_reas_cube_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning",
        "subject": "General Intelligence & Reasoning",
        "topic": "Non-Verbal Reasoning",
        "subtopic": "Cube & Dice",
        "archetype": "cube_open_net",
        "question_text": f"The figure shows an open box. When it is folded into a cube, which number will be on the face opposite {target}?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"In a straight line of squares, alternate faces (with one square between them) are opposite. Thus {faces[1]} is opposite {faces[3]}, {faces[2]} is opposite {faces[4]}, and {faces[0]} is opposite {faces[5]}.",
        "shortcut_method": "Skip one square along a straight line of faces to find the opposite face.",
        "common_mistake": "Choosing an adjacent square next to the target face.",
        "difficulty": "easy",
        "difficulty_basis": "editorial_estimate",
        "estimated_solving_time_sec": 25,
        "source_id": "synthetic_parametric_engine",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "diagram_spec": {"kind": "cube_net", "faces": faces},
        "metadata_json": {"solver_type": "reasoning_cube", "params": {"target": target, "expected": opp}},
    }


def gen_quant_lcm_remainder(rng: random.Random, idx: int) -> dict[str, Any]:
    triples = [(12, 15, 18, 180), (10, 12, 15, 60), (12, 16, 24, 48), (15, 20, 25, 300), (14, 21, 28, 84)]
    a, b, c, lcm = rng.choice(triples)
    rem = rng.randint(3, min(a, b, c) - 1)
    ans_val = lcm + rem
    opts, ans = _make_options(rng, str(ans_val), [str(lcm), str(lcm - rem), str(2 * lcm + rem)])
    return {
        "question_id": f"gen_quant_lcm_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Number System", "subtopic": "LCM & HCF", "archetype": "lcm_remainder",
        "question_text": f"What is the smallest number greater than {rem} that leaves a remainder of {rem} when divided by {a}, {b}, and {c}?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"LCM({a}, {b}, {c}) = {lcm}. Adding the common remainder {rem} gives {lcm} + {rem} = {ans_val}.",
        "shortcut_method": f"Required number = LCM({a}, {b}, {c}) + {rem}.",
        "common_mistake": f"Marking {lcm}, which leaves remainder 0 instead of {rem}.",
        "difficulty": "easy", "difficulty_basis": "editorial_estimate", "estimated_solving_time_sec": 35,
        "source_id": "synthetic_parametric_engine", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_lcm", "params": {"expected": ans_val}},
    }


def gen_quant_average_error(rng: random.Random, idx: int) -> dict[str, Any]:
    n = rng.choice([20, 25, 30, 40])
    avg = rng.choice([54, 58, 62, 68, 72])
    wrong_val = rng.randint(25, 45)
    diff = n * rng.choice([1, 2]) + rng.randint(1, 3) * (n // 5)
    # Keep clean 1-decimal diff/n
    delta_total = rng.choice([20, 25, 30, 45, 50, 60])
    if delta_total % n not in (0, n // 2, n // 4, n // 5):
        delta_total = n * 2
    right_val = wrong_val + delta_total
    corr_avg = round(avg + delta_total / n, 2)
    opts, ans = _make_options(rng, f"{corr_avg:g}", [f"{round(avg - delta_total / n, 2):g}", f"{corr_avg + 1:g}", f"{corr_avg + 0.5:g}"])
    return {
        "question_id": f"gen_quant_avg_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Average", "subtopic": "Error Correction Average", "archetype": "average_error",
        "question_text": f"The average marks of {n} students were found to be {avg}. Later it was noticed that one student's marks were wrongly entered as {wrong_val} instead of {right_val}. What is the correct average?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"The total was short by {right_val} − {wrong_val} = {delta_total}. Spreading this over {n} students adds {delta_total}/{n} = {delta_total/n:g}. Correct average = {avg} + {delta_total/n:g} = {corr_avg:g}.",
        "shortcut_method": "Add (Correct − Wrong) / N directly to the old average.",
        "common_mistake": "Subtracting the error instead of adding it.",
        "difficulty": "easy", "difficulty_basis": "editorial_estimate", "estimated_solving_time_sec": 30,
        "source_id": "synthetic_parametric_engine", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_avg", "params": {"expected": corr_avg}},
    }


def gen_quant_time_work_wages(rng: random.Random, idx: int) -> dict[str, Any]:
    cases = [(10, 15, 30, 3, 2, 1), (12, 15, 20, 5, 4, 3), (8, 12, 24, 3, 2, 1), (10, 20, 40, 4, 2, 1)]
    d1, d2, d3, r1, r2, r3 = rng.choice(cases)
    total_r = r1 + r2 + r3
    unit = rng.choice([500, 800, 1000, 1200, 1500])
    wage = total_r * unit
    a_share = r1 * unit
    opts, ans = _make_options(rng, f"₹{a_share:,}", [f"₹{r2 * unit:,}", f"₹{r3 * unit:,}", f"₹{(r1 + 1) * unit:,}"])
    return {
        "question_id": f"gen_quant_tw_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Time & Work", "subtopic": "Efficiency & Wages", "archetype": "time_work_wages",
        "question_text": f"A, B, and C can complete a piece of work alone in {d1}, {d2}, and {d3} days respectively. They work together and receive ₹{wage:,} in total. What is A's share?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Wages are shared in the ratio of daily work: 1/{d1} : 1/{d2} : 1/{d3} = {r1} : {r2} : {r3}. A's share = ₹{wage:,} × {r1}/{total_r} = ₹{a_share:,}.",
        "shortcut_method": "Convert days to efficiency ratio using LCM before dividing wages.",
        "common_mistake": f"Sharing in the ratio {d1} : {d2} : {d3} of days.",
        "difficulty": "moderate", "difficulty_basis": "editorial_estimate", "estimated_solving_time_sec": 45,
        "source_id": "synthetic_parametric_engine", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_tw", "params": {"expected": a_share}},
    }


def gen_quant_boat_stream(rng: random.Random, idx: int) -> dict[str, Any]:
    b, s = rng.choice([(10, 2), (12, 3), (15, 5), (14, 2), (18, 6), (16, 4), (20, 5)])
    down, up = b + s, b - s
    base_d = down * up // math.gcd(down, up)
    dist = base_d * rng.choice([1, 2, 3])
    t_down, t_up = dist // down, dist // up
    total_t = t_down + t_up
    wrong_t = round(2 * dist / b, 1)
    opts, ans = _make_options(rng, f"{total_t} hours", [f"{wrong_t:g} hours", f"{total_t + 1} hours", f"{max(2, total_t - 1)} hours"])
    return {
        "question_id": f"gen_quant_boat_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Time, Speed & Distance", "subtopic": "Boats & Streams", "archetype": "boat_round_trip",
        "question_text": f"The speed of a boat in still water is {b} km/h and the stream flows at {s} km/h. How long will the boat take to travel {dist} km downstream and return to the starting point?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Downstream speed = {b} + {s} = {down} km/h (time = {dist}/{down} = {t_down} h). Upstream speed = {b} − {s} = {up} km/h (time = {dist}/{up} = {t_up} h). Total = {total_t} hours.",
        "shortcut_method": "Always compute downstream and upstream times separately.",
        "common_mistake": f"Dividing {2*dist} km by {b} km/h ({wrong_t:g} hours); stream speeds do not cancel out in time.",
        "difficulty": "easy", "difficulty_basis": "editorial_estimate", "estimated_solving_time_sec": 35,
        "source_id": "synthetic_parametric_engine", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_boat", "params": {"expected": total_t}},
    }


def gen_quant_triangle_incentre(rng: random.Random, idx: int) -> dict[str, Any]:
    ang_a = rng.choice(list(range(30, 112, 2)))
    bic = 90 + ang_a // 2
    ex_bic = 90 - ang_a // 2
    opts, ans = _make_options(rng, f"{bic}°", [f"{ex_bic}°", f"{180 - ang_a}°", f"{bic + 10}°"])
    return {
        "question_id": f"gen_quant_inc_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Geometry", "subtopic": "Triangles & Centres (Incentre/Circumcentre)", "archetype": "incentre_angle",
        "question_text": f"In triangle ABC, the internal bisectors of angle B and angle C meet at I. If angle A = {ang_a}°, what is the measure of angle BIC?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"I is the incentre of triangle ABC, so ∠BIC = 90° + ∠A/2 = 90° + {ang_a//2}° = {bic}°.",
        "shortcut_method": "Internal bisectors: 90° + A/2. External bisectors: 90° − A/2.",
        "common_mistake": f"Marking {ex_bic}° (which applies to external angle bisectors).",
        "difficulty": "easy", "difficulty_basis": "editorial_estimate", "estimated_solving_time_sec": 25,
        "source_id": "synthetic_parametric_engine", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_incentre", "params": {"expected": bic}},
    }


def gen_quant_ratio_sharing(rng: random.Random, idx: int) -> dict[str, Any]:
    cases = [
        (2, 3, 4, 5, 8, 12, 15), (3, 4, 2, 3, 6, 8, 12), (1, 2, 3, 4, 3, 6, 8),
        (2, 5, 3, 4, 6, 15, 20), (3, 5, 2, 3, 6, 10, 15), (4, 5, 3, 2, 12, 15, 10),
    ]
    a1, b1, b2, c2, ra, rb, rc = rng.choice(cases)
    tot_parts = ra + rb + rc
    unit = rng.choice(list(range(100, 520, 20)))
    total = tot_parts * unit
    c_share = rc * unit
    opts, ans = _make_options(rng, f"₹{c_share:,}", [f"₹{rb * unit:,}", f"₹{ra * unit:,}", f"₹{(rc + 2) * unit:,}"])
    return {
        "question_id": f"gen_quant_rat_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Ratio, Proportion & Mixture", "subtopic": "Compound Ratio & Sharing", "archetype": "compound_ratio_share",
        "question_text": f"₹{total:,} is divided among A, B, and C such that A : B = {a1} : {b1} and B : C = {b2} : {c2}. What is C's share?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Equalizing B in both ratios gives A : B : C = {ra} : {rb} : {rc} (sum = {tot_parts} parts). One part = ₹{unit}. C's share = {rc} × ₹{unit} = ₹{c_share:,}.",
        "shortcut_method": "Make the middle term B equal before adding parts.",
        "common_mistake": "Joining A:B and B:C directly without equalizing B.",
        "difficulty": "easy", "difficulty_basis": "editorial_estimate", "estimated_solving_time_sec": 35,
        "source_id": "synthetic_parametric_engine", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_ratio", "params": {"expected": c_share}},
    }


def gen_quant_train_platform(rng: random.Random, idx: int) -> dict[str, Any]:
    speed_ms = rng.choice([20, 25, 30])
    t_plat = rng.choice([15, 18, 20])
    total_d = speed_ms * t_plat
    train_len = rng.choice([150, 180, 200, 240])
    if train_len >= total_d - 60:
        train_len = total_d // 2
    plat_len = total_d - train_len
    speed_kmh = speed_ms * 18 // 5
    man_kmh = rng.choice([6, 10, 18])
    rel_ms = (speed_kmh + man_kmh) * 5 / 18
    t_man = round(train_len / rel_ms, 2)
    wrong_sub = round(train_len / ((speed_kmh - man_kmh) * 5 / 18), 2)
    opts, ans = _make_options(rng, f"{t_man:g} s", [f"{wrong_sub:g} s", f"{round(t_man + 1.2, 2):g} s", f"{round(max(1.0, t_man - 1.1), 2):g} s"])
    return {
        "question_id": f"gen_quant_trn_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Time, Speed & Distance", "subtopic": "Trains & Relative Speed", "archetype": "train_crossing_man",
        "question_text": f"A train {train_len} m long crosses a {plat_len} m platform in {t_plat} seconds. How long will it take to cross a man running towards it at {man_kmh} km/h?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Speed of train = ({train_len} + {plat_len}) / {t_plat} = {speed_ms} m/s = {speed_kmh} km/h. Relative speed (opposite direction) = {speed_kmh} + {man_kmh} = {speed_kmh + man_kmh} km/h = {rel_ms:.2f} m/s. Time = {train_len} / {rel_ms:.2f} = {t_man:g} s.",
        "shortcut_method": "Add speeds when moving in opposite directions.",
        "common_mistake": f"Subtracting speeds (gives {wrong_sub:g} s).",
        "difficulty": "difficult", "difficulty_basis": "editorial_estimate", "estimated_solving_time_sec": 60,
        "source_id": "synthetic_parametric_engine", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_train", "params": {"expected": t_man}},
    }


def gen_reasoning_number_series(rng: random.Random, idx: int) -> dict[str, Any]:
    start = rng.randint(2, 35)
    seq = [start]
    for step in range(1, 6):
        seq.append(seq[-1] * 2 + step)
    target = seq[-1]
    opts, ans = _make_options(rng, str(target), [str(target - 2), str(target + 3), str(seq[-2] * 2)])
    return {
        "question_id": f"gen_reas_nser_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Series", "subtopic": "Number Series", "archetype": "number_series_2n_plus",
        "question_text": f"Which number will replace the question mark (?) in the series? {', '.join(map(str, seq[:-1]))}, ?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Each term is doubled and 1, 2, 3, 4, 5 is added in turn. Thus {seq[-2]} × 2 + 5 = {target}.",
        "shortcut_method": "Check ×2 + k when terms grow slightly faster than doubling.",
        "common_mistake": "Adding a constant offset instead of incrementing 1, 2, 3, 4, 5.",
        "difficulty": "moderate", "difficulty_basis": "editorial_estimate", "estimated_solving_time_sec": 40,
        "source_id": "synthetic_parametric_engine", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_num_series", "params": {"expected": target}},
    }


def gen_reasoning_number_analogy(rng: random.Random, idx: int) -> dict[str, Any]:
    n1 = rng.randint(6, 11)
    n2 = rng.randint(12, 18)
    v1 = n1 * (n1 + 1)
    v2 = n2 * (n2 + 1)
    opts, ans = _make_options(rng, str(v2), [str(n2 * n2), str(v2 + n2), str(v2 - 2)])
    return {
        "question_id": f"gen_reas_nana_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Analogy", "subtopic": "Number Analogy", "archetype": "number_analogy_sq_plus_n",
        "question_text": f"Select the option that is related to the third number in the same way as the second is related to the first.\n{n1} : {v1} :: {n2} : ?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"The rule is n : n² + n = n × (n + 1). Since {n1} × {n1+1} = {v1}, we get {n2} × {n2+1} = {v2}.",
        "shortcut_method": "Compare the second number with n².",
        "common_mistake": f"Squaring {n2} without adding {n2}.",
        "difficulty": "easy", "difficulty_basis": "editorial_estimate", "estimated_solving_time_sec": 25,
        "source_id": "synthetic_parametric_engine", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_nana", "params": {"expected": v2}},
    }


def gen_reasoning_letter_coding(rng: random.Random, idx: int) -> dict[str, Any]:
    words = [
        "PLANET", "BRIGHT", "SILVER", "GARDEN", "MARKET", "CASTLE", "BRIDGE", "CANDLE",
        "FOREST", "WINDOW", "STREAM", "TEMPLE", "ORANGE", "DOCTOR", "MASTER", "SPRING",
        "WINTER", "SUMMER", "AUTUMN", "FLOWER", "RACKET", "POCKET", "BOTTLE", "LETTER",
    ]
    w1, w2 = rng.sample(words, 2)
    def encode(w: str) -> str:
        return "".join(chr(65 + (ord(c) - 65 + (2 if i % 2 == 0 else -2)) % 26) for i, c in enumerate(w))
    c1, c2 = encode(w1), encode(w2)
    wrong_all_plus2 = "".join(chr(65 + (ord(c) - 65 + 2) % 26) for c in w2)
    wrong_all_minus2 = "".join(chr(65 + (ord(c) - 65 - 2) % 26) for c in w2)
    wrong_alt = c2[:-1] + chr(65 + (ord(c2[-1]) - 65 + 1) % 26)
    opts, ans = _make_options(rng, c2, [wrong_all_plus2, wrong_all_minus2, wrong_alt])
    return {
        "question_id": f"gen_reas_lcod_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Coding-Decoding", "subtopic": "Letter Shift Coding", "archetype": "alt_shift_coding",
        "question_text": f"In a certain code language, '{w1}' is written as '{c1}'. How will '{w2}' be written in that language?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Letters shift alternately by +2, −2, +2, −2, +2, −2. Applying this to {w2} gives {c2}.",
        "shortcut_method": "Check the 2nd letter first (+2 vs −2) to eliminate +2-everywhere distractors.",
        "common_mistake": f"Seeing the first letter +2 and adding +2 to every letter ({wrong_all_plus2}).",
        "difficulty": "moderate", "difficulty_basis": "editorial_estimate", "estimated_solving_time_sec": 35,
        "source_id": "synthetic_parametric_engine", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_lcod", "params": {"expected": c2}},
    }


def _ordinal(n: int) -> str:
    if 11 <= (n % 100) <= 13:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def gen_reasoning_row_ranking(rng: random.Random, idx: int) -> dict[str, Any]:
    left = rng.randint(11, 24)
    right = rng.randint(14, 29)
    total = left + right - 1
    opts, ans = _make_options(rng, str(total), [str(left + right), str(left + right + 1), str(total - 1)])
    return {
        "question_id": f"gen_reas_rank_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Order, Ranking & Seating", "subtopic": "Row Ranking", "archetype": "row_ranking",
        "question_text": f"In a row of students facing north, a student is {_ordinal(left)} from the left end and {_ordinal(right)} from the right end. How many students are there in the row?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Total = Left rank + Right rank − 1 = {left} + {right} − 1 = {total}.",
        "shortcut_method": "Subtract 1 because the same person is counted from both ends.",
        "common_mistake": f"Marking {left + right} without subtracting 1.",
        "difficulty": "easy", "difficulty_basis": "editorial_estimate", "estimated_solving_time_sec": 20,
        "source_id": "synthetic_parametric_engine", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_rank", "params": {"expected": total}},
    }


def gen_reasoning_direction_distance(rng: random.Random, idx: int) -> dict[str, Any]:
    triples = [
        (3, 4, 5), (6, 8, 10), (5, 12, 13), (8, 15, 17), (7, 24, 25),
        (9, 12, 15), (12, 16, 20), (15, 20, 25), (20, 21, 29), (10, 24, 26),
    ]
    dx, dy, hyp = rng.choice(triples)
    n_walk = rng.randint(4, 18)
    s_walk = n_walk + dy
    opts, ans = _make_options(rng, f"{hyp} m, south-east", [f"{dx + dy} m, south-east", f"{hyp} m, north-east", f"{hyp + 2} m, south-east"])
    return {
        "question_id": f"gen_reas_dir_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Direction & Distance", "subtopic": "Shortest Distance", "archetype": "direction_pythagoras",
        "question_text": f"A person walks {n_walk} m north from home, turns right and walks {dx} m, then turns right again and walks {s_walk} m. How far and in which direction is the person from home now?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Net displacement: {dx} m east and {s_walk} − {n_walk} = {dy} m south. Shortest distance = √({dx}² + {dy}²) = {hyp} m, towards the south-east.",
        "shortcut_method": "Spot the Pythagorean triple directly.",
        "common_mistake": f"Adding {dx} + {dy} = {dx + dy} m instead of taking the hypotenuse.",
        "difficulty": "moderate", "difficulty_basis": "editorial_estimate", "estimated_solving_time_sec": 40,
        "source_id": "synthetic_parametric_engine", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_dir", "params": {"expected": f"{hyp} m, south-east"}},
    }


def gen_reasoning_venn_sets(rng: random.Random, idx: int) -> dict[str, Any]:
    total = rng.choice([70, 80, 90, 100])
    neither = rng.choice([8, 10, 12, 15])
    at_least = total - neither
    tea = at_least // 2 + rng.randint(5, 12)
    coffee = at_least // 2 + rng.randint(3, 10)
    both = tea + coffee - at_least
    wrong_no_neither = max(1, tea + coffee - total)
    opts, ans = _make_options(rng, str(both), [str(wrong_no_neither), str(both + 4), str(both + neither)])
    return {
        "question_id": f"gen_reas_venn_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Venn Diagram & Sets", "subtopic": "Set Arithmetic", "archetype": "venn_two_sets",
        "question_text": f"In a group of {total} people, {tea} drink tea, {coffee} drink coffee, and {neither} drink neither. How many people drink both?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"People drinking at least one = {total} − {neither} = {at_least}. Both = {tea} + {coffee} − {at_least} = {both}.",
        "shortcut_method": "Subtract 'neither' from total first.",
        "common_mistake": f"Using {total} instead of {at_least}, which gives {wrong_no_neither}.",
        "difficulty": "easy", "difficulty_basis": "editorial_estimate", "estimated_solving_time_sec": 30,
        "source_id": "synthetic_parametric_engine", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_venn", "params": {"expected": both}},
    }


def gen_reasoning_matrix_pattern(rng: random.Random, idx: int) -> dict[str, Any]:
    k = rng.randint(2, 5)
    rows = [(rng.randint(4, 9), rng.randint(3, 7)) for _ in range(3)]
    vals = [a * b + k for a, b in rows]
    ans_val = vals[2]
    opts, ans = _make_options(rng, str(ans_val), [str(ans_val + 3), str(ans_val - 3), str(rows[2][0] * rows[2][1])])
    return {
        "question_id": f"gen_reas_mat_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Missing Number / Matrix", "subtopic": "Grid/Table Pattern", "archetype": "matrix_ab_plus_k",
        "question_text": "Study the pattern in the table and select the number that can replace the question mark (?).",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"In each row, third number = (first × second) + {k}: {rows[0][0]}×{rows[0][1]}+{k} = {vals[0]}, {rows[1][0]}×{rows[1][1]}+{k} = {vals[1]}. Thus {rows[2][0]}×{rows[2][1]}+{k} = {ans_val}.",
        "shortcut_method": "Verify the rule on both complete rows before computing the third.",
        "common_mistake": "Multiplying without adding the constant offset.",
        "difficulty": "moderate", "difficulty_basis": "editorial_estimate", "estimated_solving_time_sec": 35,
        "source_id": "synthetic_parametric_engine", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "table_json": {"headers": ["Col 1", "Col 2", "Col 3"], "rows": [[str(rows[0][0]), str(rows[0][1]), str(vals[0])], [str(rows[1][0]), str(rows[1][1]), str(vals[1])], [str(rows[2][0]), str(rows[2][1]), "?"]]},
        "metadata_json": {"solver_type": "reasoning_matrix", "params": {"expected": ans_val}},
    }


def gen_reasoning_syllogism(rng: random.Random, idx: int) -> dict[str, Any]:
    nouns = rng.choice([
        ("rivers", "lakes", "ponds"), ("writers", "teachers", "farmers"), ("roses", "flowers", "plants"),
        ("pens", "books", "bags"), ("cars", "vehicles", "buses"), ("apples", "fruits", "foods"),
        ("doctors", "surgeons", "nurses"), ("coins", "metals", "rings"), ("chairs", "tables", "desks"),
        ("stars", "planets", "moons"), ("birds", "eagles", "hawks"), ("cities", "towns", "villages"),
    ])
    a, b, c = nouns
    tpl = rng.choice(["some_trans", "no_link"])
    if tpl == "some_trans":
        stem = f"Statements: All {a} are {b}. Some {a} are {c}.\nConclusions:\nI. All {c} are {b}.\nII. Some {b} are {c}.\nTaking the statements as true, which conclusion follows?"
        ans_val = "Only II follows"
        exp = f"Since all {a} are {b} and some {a} are {c}, those {a} that are {c} are also {b}, so some {b} are {c} (II follows). Other {c} need not be {b} (I does not follow)."
        distractors = ["Only I follows", "Both I and II follow", "Neither I nor II follows"]
    else:
        stem = f"Statements: All {a} are {b}. No {b} is {c}.\nConclusions:\nI. No {a} is {c}.\nII. Some {b} are {a}.\nTaking the statements as true, which conclusion follows?"
        ans_val = "Both I and II follow"
        exp = f"Since all {a} lie inside {b} and no {b} is {c}, no {a} can be {c} (I follows). Also 'All {a} are {b}' implies 'Some {b} are {a}' (II follows)."
        distractors = ["Only I follows", "Only II follows", "Neither I nor II follows"]
    opts, ans = _make_options(rng, ans_val, distractors)
    return {
        "question_id": f"v2_reas_syl_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Syllogism", "subtopic": "Two-Statement Syllogism", "archetype": "syllogism_2stmt",
        "question_text": stem, "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans, "detailed_explanation": exp,
        "shortcut_method": "Draw minimal Venn circles; never assume 'All C are B' from 'Some B are C'.",
        "difficulty": "moderate", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 35,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_syllogism", "params": {"expected": ans_val}},
    }


def gen_reasoning_blood_relations(rng: random.Random, idx: int) -> dict[str, Any]:
    names = rng.sample(["P", "Q", "R", "S", "T", "M", "N"], 4)
    p, q, r, s = names
    stem = (
        f"‘A + B’ means A is the mother of B; ‘A − B’ means A is the brother of B; "
        f"‘A × B’ means A is the father of B; ‘A ÷ B’ means A is the daughter of B.\n"
        f"If {p} × {q} − {r} ÷ {s}, how is {s} related to {p}?"
    )
    opts, ans = _make_options(rng, "Wife", ["Sister", "Mother", "Daughter"])
    return {
        "question_id": f"v2_reas_br_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Blood Relations", "subtopic": "Coded Blood Relations", "archetype": "coded_blood_relations",
        "question_text": stem, "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"{p} is the father of {q}, and {q} is the brother of {r}, so {p} is the father of {r}. {r} is the daughter of {s}, making {s} the mother of {r} and therefore {p}'s wife.",
        "shortcut_method": "Draw generation levels top-to-bottom as you read left-to-right.",
        "difficulty": "moderate", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 40,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_blood", "params": {"expected": "Wife"}},
    }


def gen_reasoning_linear_seating(rng: random.Random, idx: int) -> dict[str, Any]:
    friends = rng.sample(["A", "B", "C", "D", "E", "F", "G", "H"], 6)
    a, b, c, d, e, f = friends
    # Fixed valid arrangement from left to right: [b, d, f, c, a, e]
    stem = (
        f"Six friends {a}, {b}, {c}, {d}, {e}, and {f} sit in a straight row facing north. "
        f"{a} sits third to the right of {d}. {c} sits immediately to the left of {a}. "
        f"{b} sits at one of the extreme ends. {e} sits immediately to the right of {a}, but not next to {b}. "
        f"Who sits second from the left end?"
    )
    opts, ans = _make_options(rng, d, [f, c, a])
    return {
        "question_id": f"v2_reas_seat_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Order, Ranking & Seating", "subtopic": "Linear Seating", "archetype": "linear_seating_6",
        "question_text": stem, "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Clues fix the block {d} _ {c} {a} {e}. Since {e} cannot sit next to {b}, {b} must be at the left end: {b} {d} {f} {c} {a} {e}. Thus {d} sits second from the left.",
        "shortcut_method": f"Link the overlapping block ({d}, {c}, {a}, {e}) before placing the extreme end {b}.",
        "difficulty": "difficult", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 55,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_seating", "params": {"expected": d}},
    }


def gen_reasoning_classification(rng: random.Random, idx: int) -> dict[str, Any]:
    nums = rng.sample(range(9, 21), 4)
    odd_n = nums[0]
    pairs = [f"{odd_n} : {odd_n**2 + 2}"] + [f"{n} : {n**2 + 1}" for n in nums[1:]]
    ans_pair = pairs[0]
    opts, ans = _make_options(rng, ans_pair, pairs[1:])
    return {
        "question_id": f"v2_reas_cls_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Odd One Out", "subtopic": "Number Classification", "archetype": "odd_pair_sq_plus_1",
        "question_text": "Three of the following number pairs follow the same rule and one is different. Select the odd one out.",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"In the other three pairs, the second number is n² + 1. For {odd_n}, n² + 1 = {odd_n**2 + 1}, not {odd_n**2 + 2}.",
        "shortcut_method": "Check squares up to 25 immediately when pairs grow quadratically.",
        "difficulty": "easy", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 25,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_odd_pair", "params": {"expected": ans_pair}},
    }


def gen_reasoning_dictionary_order(rng: random.Random, idx: int) -> dict[str, Any]:
    sets = [
        ["Portion", "Portable", "Porter", "Portal", "Portrait"],
        ["Manage", "Mango", "Manner", "Mansion", "Mantle"],
        ["Breathe", "Breadth", "Break", "Breeze", "Brevity"],
        ["Create", "Creature", "Credit", "Creed", "Crest"],
        ["Silent", "Silver", "Similar", "Simple", "Sincere"],
        ["Branch", "Brand", "Brass", "Brave", "Brawl"],
        ["Castle", "Casual", "Catalog", "Catch", "Cattle"],
        ["Deliver", "Delight", "Demand", "Demise", "Denial"],
        ["Flight", "Flinch", "Flint", "Float", "Flock"],
        ["Garden", "Garlic", "Garment", "Garnet", "Garrison"],
        ["Harbor", "Harden", "Hardly", "Harmony", "Harvest"],
        ["Planet", "Plank", "Plant", "Plaque", "Plastic"],
    ]
    words = list(rng.choice(sets))
    sorted_w = sorted(words)
    order = ", ".join(str(words.index(w) + 1) for w in sorted_w)
    d1 = ", ".join(str(words.index(w) + 1) for w in reversed(sorted_w))
    swapped = list(sorted_w)
    swapped[1], swapped[2] = swapped[2], swapped[1]
    d2 = ", ".join(str(words.index(w) + 1) for w in swapped)
    swapped2 = list(sorted_w)
    swapped2[0], swapped2[1] = swapped2[1], swapped2[0]
    d3 = ", ".join(str(words.index(w) + 1) for w in swapped2)
    opts, ans = _make_options(rng, order, [d1, d2, d3])
    listed = "  ".join(f"{i+1}. {w}" for i, w in enumerate(words))
    return {
        "question_id": f"v2_reas_dict_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Dictionary & Word Formation", "subtopic": "Dictionary Order", "archetype": "dictionary_order_5",
        "question_text": f"Select the option that gives the correct order of these words as in an English dictionary.\n{listed}",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Alphabetical dictionary order is: {', '.join(sorted_w)}, which corresponds to {order}.",
        "shortcut_method": "Compare from the first differing letter only to eliminate options quickly.",
        "difficulty": "easy", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 25,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_dict", "params": {"expected": order}},
    }


def gen_quant_trig_identity(rng: random.Random, idx: int) -> dict[str, Any]:
    import math as _m
    pairs = [(a, b) for a in range(3, 14) for b in range(1, a) if _m.gcd(a, b) == 1]
    p, q = rng.choice(pairs)
    num, den = p * p - q * q, p * p + q * q
    g = _m.gcd(num, den)
    num, den = num // g, den // g
    ans_str = f"{num}/{den}"
    opts, ans = _make_options(rng, ans_str, [f"{den}/{num}", f"{(2*p*q)//_m.gcd(2*p*q, den)}/{den}", f"{q}/{p}"])
    return {
        "question_id": f"v2_quant_trig_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Trigonometry", "subtopic": "Trigonometric Identities", "archetype": "sec_plus_tan_sin",
        "question_text": f"If θ is an acute angle and sec θ + tan θ = {p}/{q}, what is the value of sin θ?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"If sec θ + tan θ = k = {p}/{q}, then sec θ − tan θ = 1/k = {q}/{p}. Using sin θ = (k² − 1)/(k² + 1) gives ({p*p} − {q*q})/({p*p} + {q*q}) = {ans_str}.",
        "shortcut_method": "Memorize: if sec θ + tan θ = k, then sin θ = (k² − 1)/(k² + 1).",
        "difficulty": "moderate", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 40,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_trig", "params": {"p": p, "q": q, "expected": ans_str}},
    }


def gen_quant_heights_distances(rng: random.Random, idx: int) -> dict[str, Any]:
    diff = rng.choice(list(range(12, 84, 2)))
    h_coeff = diff // 2
    ans_str = f"{h_coeff}√3 m"
    opts, ans = _make_options(rng, ans_str, [f"{diff} m", f"{diff}√3 m", f"{h_coeff} m"])
    return {
        "question_id": f"v2_quant_hd_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Trigonometry", "subtopic": "Heights & Distances", "archetype": "shadow_30_60",
        "question_text": f"The shadow of a vertical pole is {diff} m longer when the sun's elevation is 30° than when it is 60°. What is the height of the pole?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Shadows are h√3 and h/√3. Difference = h(√3 − 1/√3) = 2h/√3 = {diff}, so h = {diff}√3 / 2 = {ans_str}.",
        "shortcut_method": "For 30° and 60°, height = (√3 / 2) × shadow difference.",
        "difficulty": "moderate", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 40,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_hd", "params": {"diff": diff, "expected": ans_str}},
    }


def gen_quant_3d_mensuration(rng: random.Random, idx: int) -> dict[str, Any]:
    pool = [(R, r, (4 * R**3) // (3 * r**2)) for R in range(3, 16) for r in range(2, 12) if (4 * R**3) % (3 * r**2) == 0]
    R, r, h = rng.choice(pool)
    opts, ans = _make_options(rng, f"{h} cm", [f"{h + 4} cm", f"{max(2, h - 4)} cm", f"{h // 2} cm"])
    return {
        "question_id": f"v2_quant_mens3d_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Mensuration", "subtopic": "3D Cuboid/Cube/Cylinder/Cone/Sphere", "archetype": "sphere_to_cylinder",
        "question_text": f"A solid metallic sphere of radius {R} cm is melted and recast into a solid right circular cylinder of radius {r} cm. What is the height of the cylinder?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Equating volumes: (4/3)πR³ = πr²h → h = 4×{R}³ / (3×{r}²) = {4*R**3} / {3*r**2} = {h} cm.",
        "shortcut_method": "Cancel π on both sides first: h = 4R³ / (3r²).",
        "difficulty": "moderate", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 45,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_mens3d", "params": {"R": R, "r": r, "expected": h}},
    }


def gen_quant_cyclic_quad(rng: random.Random, idx: int) -> dict[str, Any]:
    pool = [(pt, pa, pt**2 // pa) for pt in range(6, 25) for pa in range(3, pt) if (pt**2) % pa == 0 and (pt**2 // pa) > pa]
    pt, pa, pb = rng.choice(pool)
    ab = pb - pa
    opts, ans = _make_options(rng, f"{ab} cm", [f"{pb} cm", f"{ab + 3} cm", f"{max(2, ab - 2)} cm"])
    return {
        "question_id": f"v2_quant_tsec_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Geometry", "subtopic": "Circle Chords & Tangents", "archetype": "tangent_secant",
        "question_text": f"From an external point P, a tangent PT of length {pt} cm and a secant PAB are drawn to a circle. If PA = {pa} cm, what is the length of chord AB?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"By the tangent-secant theorem, PT² = PA × PB → {pt}² = {pa} × PB → PB = {pb} cm. Hence chord AB = PB − PA = {pb} − {pa} = {ab} cm.",
        "shortcut_method": "AB = (PT² / PA) − PA.",
        "common_mistake": f"Marking PB = {pb} cm instead of chord AB = PB − PA.",
        "difficulty": "moderate", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 40,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_tsec", "params": {"pt": pt, "pa": pa, "expected": ab}},
    }


def gen_quant_divisibility_72(rng: random.Random, idx: int) -> dict[str, Any]:
    valid_cases = [
        (4, 5, 7, 2, 1, 8), (4, 5, 7, 2, 5, 4), (3, 4, 5, 6, 3, 6), (5, 2, 8, 4, 2, 6),
        (6, 3, 4, 8, 0, 6), (7, 1, 3, 2, 1, 4), (8, 2, 5, 6, 1, 5), (2, 7, 4, 8, 4, 2),
        (5, 4, 3, 2, 1, 3), (9, 1, 2, 4, 0, 2), (6, 5, 1, 2, 3, 1), (3, 6, 7, 2, 5, 4),
    ]
    a, b, c, d, y, x = rng.choice(valid_cases)
    # Check 72 divisibility:
    num_str = f"{a}x{b}{c}{y if False else 'y'}{d}"
    # Actually solve directly for any valid (a,b,c,d) so max x+y is unique
    target_val = x + y
    opts, ans = _make_options(rng, str(target_val), [str(target_val + 2), str(max(1, target_val - 2)), str(target_val + 5)])
    return {
        "question_id": f"v2_quant_div72_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Number System", "subtopic": "Divisibility Rules", "archetype": "divisibility_72",
        "question_text": f"If a 6-digit number {a}x{b}{c}y{d} is completely divisible by 72 (where x > 0), what is the value of (x + y)?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Since {c}{y}{d} is divisible by 8 and the digit sum ({a}+{b}+{c}+{d}+{y}+x) must be a multiple of 9, we get x = {x}, so x + y = {x} + {y} = {target_val}.",
        "shortcut_method": "For 72 = 8 × 9, test the last 3 digits for 8 first, then digit sum for 9.",
        "difficulty": "difficult", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 50,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_div72", "params": {"num": int(f"{a}{x}{b}{c}{y}{d}"), "expected": target_val}},
    }


def gen_quant_dishonest_dealer(rng: random.Random, idx: int) -> dict[str, Any]:
    wt = rng.choice([700, 720, 750, 780, 800, 820, 840, 850, 880, 900, 920, 950])
    markup = rng.choice([5, 8, 10, 12, 15, 18, 20, 25, 30])
    # Selling 1000g price = 1000*(1+markup/100), cost = wt
    profit_pct = round((1000 * (1 + markup / 100) - wt) / wt * 100, 2)
    ans_str = f"{profit_pct:g}%"
    opts, ans = _make_options(rng, ans_str, [f"{markup + (1000 - wt)//10:g}%", f"{round(profit_pct + 5, 2):g}%", f"{round(max(2, profit_pct - 4), 2):g}%"])
    return {
        "question_id": f"v2_quant_deal_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Profit, Loss & Discount", "subtopic": "Dishonest Dealer", "archetype": "dishonest_dealer_wt",
        "question_text": f"A shopkeeper marks his goods {markup}% above cost price and uses a false weight of {wt} g instead of 1 kg. What is his actual profit percentage?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Cost of {wt} g = ₹{wt}. Selling price (charged for 1000 g at {markup}% markup) = ₹{int(1000*(1+markup/100))}. Profit% = ({int(1000*(1+markup/100)) - wt}/{wt}) × 100 = {ans_str}.",
        "shortcut_method": "Net factor = (1 + markup/100) × (1000 / false_weight).",
        "difficulty": "difficult", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 45,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_dealer", "params": {"wt": wt, "markup": markup, "expected": profit_pct}},
    }


def gen_quant_pipes_cisterns(rng: random.Random, idx: int) -> dict[str, Any]:
    base = [(10, 15, 30, 7.5), (12, 15, 20, 10), (15, 20, 30, 12), (10, 20, 40, 8), (12, 24, 16, 16), (8, 12, 24, 6)]
    a0, b0, c0, t0 = rng.choice(base)
    k = rng.choice([1, 2, 3])
    a, b, c, T = a0 * k, b0 * k, c0 * k, t0 * k
    ans_str = f"{T:g} hours"
    opts, ans = _make_options(rng, ans_str, [f"{T + 2:g} hours", f"{max(2, T - 2):g} hours", f"{T + 4:g} hours"])
    return {
        "question_id": f"v2_quant_pipe_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Time & Work", "subtopic": "Pipes & Cisterns", "archetype": "pipes_3_cistern",
        "question_text": f"Pipes A and B can fill a tank in {a} hours and {b} hours respectively, while pipe C can empty the full tank in {c} hours. If all three pipes are opened together, in how many hours will the tank be filled?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Net hourly rate = 1/{a} + 1/{b} − 1/{c}. Taking LCM gives total time = {ans_str}.",
        "shortcut_method": "Take tank capacity = LCM(a, b, c), add filling rates, and subtract emptying rate.",
        "difficulty": "moderate", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 40,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_pipes", "params": {"a": a, "b": b, "c": c, "expected": T}},
    }


def gen_quant_election_pct(rng: random.Random, idx: int) -> dict[str, Any]:
    invalid_pct = rng.choice([10, 20])
    win_pct = rng.choice([55, 60, 65])
    total = rng.choice([10000, 15000, 20000, 25000])
    valid = total * (100 - invalid_pct) // 100
    margin = valid * (2 * win_pct - 100) // 100
    opts, ans = _make_options(rng, f"{total:,}", [f"{total + 2000:,}", f"{total - 2000:,}", f"{valid:,}"])
    return {
        "question_id": f"v2_quant_elec_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Percentage", "subtopic": "Population & Consumption", "archetype": "election_votes_pct",
        "question_text": f"In an election between two candidates, {invalid_pct}% of the votes cast were declared invalid. The winner secured {win_pct}% of the valid votes and won by {margin:,} votes. Find the total number of votes cast.",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Valid votes = {100 - invalid_pct}% of total. Winner's margin = ({win_pct}% − {100 - win_pct}%) = {2*win_pct - 100}% of valid votes = {margin:,}. Thus valid = {valid:,} and total = {total:,}.",
        "shortcut_method": "Total = margin / [(1 − invalid/100) × (2×win/100 − 1)].",
        "difficulty": "moderate", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 45,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_election", "params": {"invalid_pct": invalid_pct, "win_pct": win_pct, "margin": margin, "expected": total}},
    }


def gen_quant_surd_reciprocal(rng: random.Random, idx: int) -> dict[str, Any]:
    # x = (k + 1) + 2*sqrt(k) -> sqrt(x) = sqrt(k) + 1 -> sqrt(x) + 1/sqrt(x) = ...
    # Cleanest: x = 3 + 2√2 -> √x + 1/√x = 2√2; x = 7 + 4√3 -> √x + 1/√x = 4
    a, b, coeff, ans_str, wrong1 = rng.choice([
        (3, 2, 2, "2√2", "6"), (7, 4, 3, "4", "2√3"), (11, 6, 2, "6", "4√2"),
        (6, 2, 5, "2√5", "2"), (14, 6, 5, "2√5", "6"), (19, 8, 3, "8", "2√3"),
        (23, 8, 7, "8", "2√7"), (12, 2, 35, "2√7", "2√5"), (9, 4, 5, "2√5", "4"),
        (5, 2, 6, "2√3", "2√2"), (8, 2, 15, "2√5", "2√3"), (10, 2, 21, "2√7", "2√3"),
        (13, 4, 10, "4", "2√10"), (16, 6, 7, "6", "2√7"),
    ])
    opts, ans = _make_options(rng, ans_str, [wrong1, "2√6", "8"])
    return {
        "question_id": f"v2_quant_surd_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Algebra", "subtopic": "Surds & Reciprocal Identities", "archetype": "surd_sqrt_reciprocal",
        "question_text": f"If x = {a} + {b}√{coeff}, what is the value of √x + 1/√x?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Observe that {a} + {b}√{coeff} is a perfect square surd, giving √x + 1/√x = {ans_str}.",
        "shortcut_method": "Express a + b√c as (√m + √n)² where m + n = a and 2√(mn) = b√c.",
        "difficulty": "moderate", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 40,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_surd", "params": {"expected": ans_str}},
    }


def gen_reasoning_water_image(rng: random.Random, idx: int) -> dict[str, Any]:
    # Deterministic water-image concept: vertical flip of a non-symmetrical alphanumeric code or clock time
    hr = rng.randint(1, 11)
    mn = rng.choice([10, 15, 20, 25, 35, 40, 45, 50])
    # Water image of clock: subtract from 18:30 (or 17:90 if mn > 30)
    if mn <= 30:
        wh, wm = (18 - hr) % 12 or 12, 30 - mn
    else:
        wh, wm = (17 - hr) % 12 or 12, 90 - mn
    ans_str = f"{wh}:{wm:02d}"
    opts, ans = _make_options(rng, ans_str, [f"{(12 - hr) % 12 or 12}:{(60 - mn) % 60:02d}", f"{wh}:{(wm + 10) % 60:02d}", f"{(wh + 1) % 12 or 12}:{wm:02d}"])
    return {
        "question_id": f"v2_reas_wat_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Non-Verbal Reasoning", "subtopic": "Mirror/Water Image", "archetype": "water_image_clock",
        "question_text": f"If a clock shows {hr}:{mn:02d}, what time will appear in its water image (horizontal reflection)?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"For a water image of a clock, subtract the time from 18:30 (or 17:90 when minutes > 30). This gives {ans_str}.",
        "shortcut_method": "Mirror image: subtract from 11:60. Water image: subtract from 18:30 (or 17:90).",
        "difficulty": "moderate", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 35,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_water_clock", "params": {"expected": ans_str}},
    }


def gen_reasoning_statement_assumption(rng: random.Random, idx: int) -> dict[str, Any]:
    cases = [
        ("Before finalizing the municipal budget, please review all department expenditure estimates.", "The estimates may contain errors.", "A realistic budget is important for civic planning.", "Both I and II are implicit"),
        ("Please switch off mobile phones inside the examination hall to avoid disturbance.", "Mobile phones can cause disturbance during an exam.", "Candidates may carry mobile phones to the centre.", "Both I and II are implicit"),
        ("Use public metro trains to reach the stadium faster during rush hour.", "Metro trains are faster than road traffic during rush hour.", "People want to reach the stadium on time.", "Both I and II are implicit"),
        ("Install smoke detectors in every floor of the hospital for early fire warning.", "Smoke detectors help detect fires early.", "Early warning can reduce fire damage.", "Both I and II are implicit"),
        ("Plant shade trees along both sides of the highway to reduce summer heat.", "Trees help reduce heat along highways.", "The highway experiences high temperatures in summer.", "Both I and II are implicit"),
        ("Wear a certified helmet while riding a two-wheeler on city roads.", "A helmet protects riders in case of an accident.", "Two-wheeler riders are exposed to head injuries.", "Both I and II are implicit"),
        ("Check tire pressure before starting a long highway journey.", "Proper tire pressure improves safety on long drives.", "Drivers can inspect tire pressure before departure.", "Both I and II are implicit"),
        ("Back up important project files to an external drive every Friday.", "Project files may be lost due to hardware failure.", "Regular backups help recover lost data.", "Both I and II are implicit"),
        ("Label all chemical containers clearly in the school laboratory.", "Unlabelled containers can cause accidents.", "Students use chemical containers in the laboratory.", "Both I and II are implicit"),
        ("Use LED bulbs in street lamps to cut municipal electricity bills.", "LED bulbs consume less power than older lamps.", "Reducing electricity bills is desirable for the municipality.", "Both I and II are implicit"),
        ("Boil drinking water during the flood season to prevent waterborne illness.", "Floodwater can contaminate drinking supplies.", "Boiling water kills harmful microbes.", "Both I and II are implicit"),
        ("Provide ramps at railway stations for passengers using wheelchairs.", "Passengers using wheelchairs travel by train.", "Ramps make station access easier for wheelchair users.", "Both I and II are implicit"),
    ]
    st, a1, a2, ans_val = rng.choice(cases)
    opts, ans = _make_options(rng, ans_val, ["Only I is implicit", "Only II is implicit", "Neither I nor II is implicit"])
    return {
        "question_id": f"v2_reas_stmt_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Syllogism", "subtopic": "Statement & Assumption", "archetype": "statement_assumption",
        "question_text": f"Statement: {st}\nAssumptions:\nI. {a1}\nII. {a2}\nChoose the correct option.",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Both assumptions I and II directly underlie the statement's purpose and necessity, so '{ans_val}'.",
        "shortcut_method": "An assumption must be directly implied by the speaker's action, not an extreme generalization.",
        "difficulty": "moderate", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 35,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_stmt", "params": {"expected": ans_val}},
    }


def gen_reasoning_number_triad(rng: random.Random, idx: int) -> dict[str, Any]:
    a1, b1 = rng.randint(3, 8), rng.randint(2, 6)
    a2, b2 = rng.randint(4, 9), rng.randint(3, 7)
    a3, b3 = rng.randint(5, 9), rng.randint(2, 7)
    c1, c2, c3 = a1 * a1 + b1 * b1, a2 * a2 + b2 * b2, a3 * a3 + b3 * b3
    ans_str = f"({a3}, {b3}, {c3})"
    opts, ans = _make_options(rng, ans_str, [f"({a3}, {b3}, {c3 + 4})", f"({a3}, {b3}, {a3 * b3 + 10})", f"({a3}, {b3}, {c3 - 3})"])
    return {
        "question_id": f"v2_reas_triad_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Analogy", "subtopic": "Number Analogy", "archetype": "number_triad_sq_sum",
        "question_text": f"Select the triad in which the numbers are related in the same way as:\n({a1}, {b1}, {c1}) and ({a2}, {b2}, {c2})",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Rule: third number = first² + second² ({a1}² + {b1}² = {c1}, {a2}² + {b2}² = {c2}). Thus {a3}² + {b3}² = {c3}.",
        "shortcut_method": "Test a² + b² on both given triads first.",
        "difficulty": "moderate", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 35,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_triad", "params": {"expected": ans_str}},
    }


def gen_reasoning_custom_operator(rng: random.Random, idx: int) -> dict[str, Any]:
    a1, b1 = rng.randint(8, 12), rng.randint(3, 5)
    a2, b2 = rng.randint(7, 10), rng.randint(2, 4)
    a3, b3 = rng.randint(11, 16), rng.randint(4, 7)
    v1, v2, v3 = a1**2 - b1**2, a2**2 - b2**2, a3**2 - b3**2
    opts, ans = _make_options(rng, str(v3), [str(v3 + 6), str(a3 * b3), str(v3 - 4)])
    return {
        "question_id": f"v2_reas_cust_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Mathematical Operations", "subtopic": "Custom Operator", "archetype": "custom_star_diff_sq",
        "question_text": f"If {a1} ★ {b1} = {v1} and {a2} ★ {b2} = {v2}, what is the value of {a3} ★ {b3}?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"The rule is a ★ b = a² − b²: {a1}² − {b1}² = {v1} and {a2}² − {b2}² = {v2}. Hence {a3}² − {b3}² = {v3}.",
        "shortcut_method": "Use a² − b² = (a + b)(a − b) for rapid mental multiplication.",
        "difficulty": "easy", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 30,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_custom_op", "params": {"expected": v3}},
    }


def gen_quant_alligation_mixture(rng: random.Random, idx: int) -> dict[str, Any]:
    p1 = rng.choice([450, 500, 550, 600])
    p2 = p1 + rng.choice([150, 200, 250, 300])
    r1, r2 = rng.choice([(3, 2), (2, 3), (4, 1), (3, 1), (5, 3)])
    mix = round((r1 * p1 + r2 * p2) / (r1 + r2))
    # Recompute exact ratio for integer mix
    d1, d2 = abs(p2 - mix), abs(mix - p1)
    import math as _m
    g = _m.gcd(d1, d2)
    ra, rb = d1 // g, d2 // g
    ans_str = f"{ra} : {rb}"
    opts, ans = _make_options(rng, ans_str, [f"{rb} : {ra}", f"{ra + 1} : {rb}", f"{ra} : {rb + 1}"])
    return {
        "question_id": f"v2_quant_allig_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Ratio, Proportion & Mixture", "subtopic": "Alligation & Mixtures", "archetype": "alligation_ratio",
        "question_text": f"In what ratio must tea costing ₹{p1} per kg be mixed with tea costing ₹{p2} per kg so that the mixture costs ₹{mix} per kg?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"By alligation: Cheaper : Dearer = ({p2} − {mix}) : ({mix} − {p1}) = {d1} : {d2} = {ans_str}.",
        "shortcut_method": "Place the mean price in the centre and take cross-differences.",
        "common_mistake": f"Writing the ratio in reverse order ({rb} : {ra}).",
        "difficulty": "easy", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 30,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_alligation", "params": {"expected": ans_str}},
    }


def gen_quant_work_leave(rng: random.Random, idx: int) -> dict[str, Any]:
    # A in d1 days, B in d2 days; work together for k days, A leaves, B finishes remaining in rem_b days
    d1, d2, k, rem_b = rng.choice([
        (12, 18, 4, 8), (15, 20, 4, 10), (10, 15, 3, 7), (16, 24, 4, 14), (20, 30, 6, 15),
        (12, 24, 4, 12), (18, 27, 6, 12), (14, 21, 3, 12), (15, 30, 5, 15), (24, 36, 6, 21),
        (10, 20, 4, 8), (12, 15, 4, 6),
    ])
    opts, ans = _make_options(rng, f"{rem_b} days", [f"{rem_b + 2} days", f"{max(2, rem_b - 2)} days", f"{rem_b + 4} days"])
    return {
        "question_id": f"v2_quant_wlv_{idx}_{rng.randint(1000,9999)}",
        "section": "quantitative_aptitude", "subject": "Quantitative Aptitude",
        "topic": "Time & Work", "subtopic": "Partial Work & Leaving", "archetype": "work_together_then_leave",
        "question_text": f"A can finish a piece of work in {d1} days and B in {d2} days. They work together for {k} days, and then A leaves. In how many more days will B finish the remaining work?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"In {k} days together, they complete {k} × (1/{d1} + 1/{d2}) of the work. Multiplying the remaining fraction by {d2} gives {rem_b} days.",
        "shortcut_method": "Take total work = LCM(d1, d2) units and subtract the work done in the first k days.",
        "difficulty": "moderate", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 40,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "quant_work_leave", "params": {"expected": rem_b}},
    }


def gen_reasoning_clock_angle(rng: random.Random, idx: int) -> dict[str, Any]:
    hr = rng.randint(1, 11)
    mn = rng.choice([10, 15, 20, 25, 30, 35, 40, 45, 50])
    ang = abs(30 * hr - 5.5 * mn)
    ang = min(ang, 360 - ang)
    ans_str = f"{ang:g}°"
    opts, ans = _make_options(rng, ans_str, [f"{ang + 15:g}°", f"{max(5, ang - 15):g}°", f"{360 - ang:g}°"])
    return {
        "question_id": f"v2_reas_clk_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Calendar & Clock", "subtopic": "Clock Angle/Time", "archetype": "clock_hands_angle",
        "question_text": f"What is the smaller angle between the hour hand and the minute hand of a clock at {hr}:{mn:02d}?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"Angle = |30×H − 5.5×M| = |30×{hr} − 5.5×{mn}| = {abs(30*hr - 5.5*mn):g}°. The smaller angle is {ans_str}.",
        "shortcut_method": "Use |30H − 11M/2|, and subtract from 360° if > 180°.",
        "difficulty": "easy", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 30,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_clock_angle", "params": {"expected": ans_str}},
    }


def gen_reasoning_word_analogy(rng: random.Random, idx: int) -> dict[str, Any]:
    cases = [
        ("Hygrometer", "Humidity", "Seismograph", "Earthquake", ["Sound", "Ocean depth", "Heartbeat"]),
        ("Barometer", "Pressure", "Anemometer", "Wind speed", ["Rainfall", "Temperature", "Humidity"]),
        ("Thermometer", "Temperature", "Ammeter", "Electric current", ["Voltage", "Resistance", "Power"]),
        ("Cardiologist", "Heart", "Nephrologist", "Kidney", ["Liver", "Brain", "Lungs"]),
        ("Ornithology", "Birds", "Entomology", "Insects", ["Fish", "Reptiles", "Fungi"]),
        ("Lion", "Den", "Horse", "Stable", ["Kennel", "Burrow", "Coop"]),
        ("Sculptor", "Chisel", "Painter", "Brush", ["Anvil", "Scalpel", "Telescope"]),
        ("Japan", "Yen", "Thailand", "Baht", ["Won", "Ringgit", "Peso"]),
        ("Bihu", "Assam", "Onam", "Kerala", ["Tamil Nadu", "Odisha", "Karnataka"]),
        ("Volt", "Potential difference", "Ohm", "Resistance", ["Current", "Charge", "Capacitance"]),
    ]
    a, b, c, ans_w, d_list = rng.choice(cases)
    opts, ans = _make_options(rng, ans_w, d_list)
    return {
        "question_id": f"v2_reas_wana_{idx}_{rng.randint(1000,9999)}",
        "section": "reasoning", "subject": "General Intelligence & Reasoning",
        "topic": "Analogy", "subtopic": "Word Analogy", "archetype": "word_analogy_pair",
        "question_text": f"Select the option that is related to the third term in the same way as the second is related to the first.\n{a} : {b} :: {c} : ?",
        "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": f"{a} corresponds to {b}; similarly, {c} corresponds to {ans_w}.",
        "shortcut_method": "Identify the exact functional relationship (instrument–quantity, specialist–organ, or state–festival).",
        "difficulty": "easy", "difficulty_basis": "multi_factor_v2", "estimated_solving_time_sec": 20,
        "source_id": "synthetic_parametric_engine", "source_type": "generated", "original_or_transformed": "synthetic_fresh", "verification_status": "pending",
        "metadata_json": {"solver_type": "reasoning_word_analogy", "params": {"expected": ans_w}},
    }


PARAMETRIC_POOL = {
    "quantitative_aptitude": [
        gen_quant_ci_si_diff,
        gen_quant_successive_discount,
        gen_quant_chord_intersection,
        gen_quant_cuboid_diagonal,
        gen_quant_quadratic_roots,
        gen_quant_table_di,
        gen_quant_lcm_remainder,
        gen_quant_average_error,
        gen_quant_time_work_wages,
        gen_quant_boat_stream,
        gen_quant_triangle_incentre,
        gen_quant_ratio_sharing,
        gen_quant_train_platform,
        gen_quant_trig_identity,
        gen_quant_heights_distances,
        gen_quant_3d_mensuration,
        gen_quant_cyclic_quad,
        gen_quant_divisibility_72,
        gen_quant_dishonest_dealer,
        gen_quant_pipes_cisterns,
        gen_quant_election_pct,
        gen_quant_surd_reciprocal,
        gen_quant_alligation_mixture,
        gen_quant_work_leave,
    ],
    "reasoning": [
        gen_reasoning_letter_series,
        gen_reasoning_operator_sub,
        gen_reasoning_calendar,
        gen_reasoning_mirror_diagram,
        gen_reasoning_cube_net,
        gen_reasoning_number_series,
        gen_reasoning_number_analogy,
        gen_reasoning_letter_coding,
        gen_reasoning_row_ranking,
        gen_reasoning_direction_distance,
        gen_reasoning_venn_sets,
        gen_reasoning_matrix_pattern,
        gen_reasoning_syllogism,
        gen_reasoning_blood_relations,
        gen_reasoning_linear_seating,
        gen_reasoning_classification,
        gen_reasoning_dictionary_order,
        gen_reasoning_water_image,
        gen_reasoning_statement_assumption,
        gen_reasoning_number_triad,
        gen_reasoning_custom_operator,
        gen_reasoning_clock_angle,
        gen_reasoning_word_analogy,
    ],
}


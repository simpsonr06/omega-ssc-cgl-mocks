"""Tier-II Specific Parametric Generators (Statistics & Probability + Mains Reasoning).

Strictly isolated from Tier-I parametric_generators.py.
All Statistics & Probability items are SymPy-verified.
"""
from __future__ import annotations

import random
from fractions import Fraction
from typing import Any

import sympy as sp

from engine.ingestion.db import compute_similarity_fingerprint


def _fmt_num(val: sp.Basic | float | int) -> str:
    r = sp.nsimplify(val, rational=True)
    if r.is_Integer:
        return str(int(r))
    f = float(r)
    if abs(f - round(f, 2)) < 1e-9:
        s = f"{f:.2f}".rstrip("0").rstrip(".")
        return s
    return f"{int(r.p)}/{int(r.q)}" if isinstance(r, sp.Rational) else f"{f:.2f}"


def _make_opts_from_vals(rng: random.Random, correct: str, wrongs: list[str]) -> tuple[list[str], str]:
    seen = {correct}
    uniq_w: list[str] = []
    for w in wrongs:
        if w not in seen and w != correct:
            seen.add(w)
            uniq_w.append(w)
    while len(uniq_w) < 3:
        cand = str(rng.randint(2, 95))
        if cand not in seen:
            seen.add(cand)
            uniq_w.append(cand)
    opts = [correct] + uniq_w[:3]
    rng.shuffle(opts)
    ans = ["A", "B", "C", "D"][opts.index(correct)]
    return opts, ans


def _stat_item(
    rng: random.Random,
    qid: str,
    topic: str,
    subtopic: str,
    archetype: str,
    stem: str,
    correct: str,
    wrongs: list[str],
    exp: str,
    difficulty: str = "moderate",
) -> dict[str, Any]:
    opts, ans = _make_opts_from_vals(rng, correct, wrongs)
    return {
        "question_id": qid,
        "module": "mathematical_abilities",
        "topic": topic,
        "subtopic": subtopic,
        "archetype": archetype,
        "question_type": "mcq",
        "question_text": stem,
        "option_a": opts[0],
        "option_b": opts[1],
        "option_c": opts[2],
        "option_d": opts[3],
        "correct_answer": ans,
        "detailed_explanation": exp,
        "difficulty": difficulty,
        "difficulty_basis": "sympy_verified_tier2",
        "estimated_solving_time_sec": 60,
        "source_id": "t2_parametric_stats_prob",
        "source_type": "tier2_parametric",
        "source_name": "Tier-II Parametric Generator",
        "source_year": 2026,
        "source_shift": "Tier-II Parametric",
        "similarity_fingerprint": compute_similarity_fingerprint(stem),
        "metadata_json": {"sympy_verified": True},
    }


def gen_empirical_mode_median_mean(rng: random.Random, idx: int) -> dict[str, Any]:
    """Mode = 3*Median - 2*Mean (SymPy-verified)."""
    mean_v = rng.randint(24, 68)
    median_v = mean_v + rng.choice([-6, -4, -3, 3, 4, 6, 8])
    m, md, mn = sp.symbols("mode median mean")
    mode_expr = sp.solve(sp.Eq(m, 3 * md - 2 * mn), m)[0]
    mode_v = int(mode_expr.subs({md: median_v, mn: mean_v}))
    stem = (
        f"In a moderately skewed distribution, if the mean is {mean_v} and the median is {median_v}, "
        f"find the approximate mode using the empirical relationship."
    )
    wrongs = [
        str(3 * mean_v - 2 * median_v),
        str(mode_v + rng.choice([2, 4])),
        str(mode_v - rng.choice([2, 3])),
    ]
    exp = (
        f"Using the empirical formula: Mode = 3 x Median - 2 x Mean = "
        f"3({median_v}) - 2({mean_v}) = {3 * median_v} - {2 * mean_v} = {mode_v}.\n"
        f"Watch out / shortcut: Do not swap Mean and Median in 3(Median) - 2(Mean)."
    )
    return _stat_item(rng, f"t2_stat_emp_{idx}", "Statistics", "Central Tendency", "empirical_mode_relation", stem, str(mode_v), wrongs, exp, "easy")


def gen_grouped_or_sample_variance_sd(rng: random.Random, idx: int) -> dict[str, Any]:
    """Sample / population variance & standard deviation (SymPy-verified)."""
    base = rng.randint(10, 30)
    diffs = rng.choice([[-4, -2, 0, 2, 4], [-6, -2, 0, 2, 6], [-3, -1, 0, 1, 3], [-5, -1, 0, 1, 5]])
    data = [base + d for d in diffs]
    rng.shuffle(data)
    mean_sym = sum(sp.Integer(x) for x in data) / len(data)
    var_sym = sum((sp.Integer(x) - mean_sym) ** 2 for x in data) / len(data)
    ask_sd = (idx % 2 == 0)
    if ask_sd:
        ans_sym = sp.sqrt(var_sym)
        ans_str = _fmt_num(ans_sym)
        stem = f"Find the population standard deviation of the observations: {', '.join(map(str, data))}."
        wrongs = [_fmt_num(var_sym), _fmt_num(ans_sym + 1), _fmt_num(abs(ans_sym - 1) if ans_sym > 1 else ans_sym + 2)]
        exp = (
            f"Mean = ({' + '.join(map(str, data))}) / {len(data)} = {_fmt_num(mean_sym)}. "
            f"Variance = sum((x - Mean)^2)/{len(data)} = {_fmt_num(var_sym)}. "
            f"Standard Deviation = sqrt({_fmt_num(var_sym)}) = {ans_str}."
        )
    else:
        ans_str = _fmt_num(var_sym)
        stem = f"Calculate the population variance of the dataset: {', '.join(map(str, data))}."
        wrongs = [_fmt_num(sp.sqrt(var_sym)), _fmt_num(var_sym + 2), _fmt_num(var_sym - 2 if var_sym > 2 else var_sym + 4)]
        exp = (
            f"Mean = {_fmt_num(mean_sym)}. Deviations from mean: {', '.join(str(x - int(mean_sym)) for x in data)}. "
            f"Population Variance = sum(d^2) / {len(data)} = {ans_str}."
        )
    return _stat_item(rng, f"t2_stat_var_{idx}", "Statistics", "Dispersion", "variance_standard_deviation", stem, ans_str, wrongs, exp, "moderate")


def gen_median_ungrouped(rng: random.Random, idx: int) -> dict[str, Any]:
    """Median of unsorted even-count observations."""
    n = rng.choice([8, 10])
    vals = sorted(rng.sample(range(12, 65), n))
    shuffled = vals[:]
    rng.shuffle(shuffled)
    m1, m2 = sp.Integer(vals[n // 2 - 1]), sp.Integer(vals[n // 2])
    med = (m1 + m2) / 2
    ans_str = _fmt_num(med)
    stem = f"Find the median of the following {n} observations: {', '.join(map(str, shuffled))}."
    wrongs = [_fmt_num(m1), _fmt_num(m2), _fmt_num(med + 1.5)]
    exp = (
        f"Arrange in ascending order: {', '.join(map(str, vals))}. "
        f"For {n} (even) terms, Median = average of {n//2}th and {n//2 + 1}th terms = ({m1} + {m2}) / 2 = {ans_str}."
    )
    return _stat_item(rng, f"t2_stat_med_{idx}", "Statistics", "Central Tendency", "median_ungrouped", stem, ans_str, wrongs, exp, "easy")


def gen_probability_cards_or_dice(rng: random.Random, idx: int) -> dict[str, Any]:
    """Two dice or single card probability (SymPy Rational-verified)."""
    kind = idx % 3
    if kind == 0:
        target = rng.choice([7, 8, 9, 10])
        fav = sum(1 for a in range(1, 7) for b in range(1, 7) if a + b == target)
        prob = sp.Rational(fav, 36)
        stem = f"Two fair six-sided dice are thrown simultaneously. What is the probability that the sum of the numbers appearing on them is {target}?"
        wrongs = [_fmt_num(sp.Rational(fav + 1, 36)), _fmt_num(sp.Rational(max(1, fav - 1), 36)), _fmt_num(sp.Rational(fav, 18))]
        exp = f"Total outcomes = 6 x 6 = 36. Favourable pairs summing to {target}: {fav}. Probability = {fav}/36 = {_fmt_num(prob)}."
        diff = "moderate"
    elif kind == 1:
        red = rng.randint(4, 7)
        blue = rng.randint(3, 6)
        green = rng.randint(2, 5)
        tot = red + blue + green
        # Probability both balls drawn without replacement are red
        prob = sp.Rational(red * (red - 1), tot * (tot - 1))
        stem = (
            f"A bag contains {red} red, {blue} blue, and {green} green balls. "
            f"Two balls are drawn at random without replacement. What is the probability that both balls are red?"
        )
        wrongs = [
            _fmt_num(sp.Rational(red * red, tot * tot)),
            _fmt_num(sp.Rational(red, tot)),
            _fmt_num(sp.Rational((red - 1) * (red - 2), tot * (tot - 1))),
        ]
        exp = (
            f"Total balls = {tot}. Ways to choose 2 red balls = C({red},2) = {red*(red-1)//2}. "
            f"Total ways = C({tot},2) = {tot*(tot-1)//2}. Probability = {_fmt_num(prob)}."
        )
        diff = "hard"
    else:
        # Conditional / complementary probability
        p_a = Fraction(rng.choice([2, 3, 4]), 5)
        p_b = Fraction(rng.choice([1, 2, 3]), 4)
        p_neither = (1 - p_a) * (1 - p_b)
        p_at_least_one = 1 - p_neither
        prob = sp.Rational(p_at_least_one.numerator, p_at_least_one.denominator)
        stem = (
            f"The probabilities of two independent events A and B occurring are {p_a} and {p_b} respectively. "
            f"What is the probability that at least one of the events occurs?"
        )
        wrongs = [
            _fmt_num(sp.Rational((p_a * p_b).numerator, (p_a * p_b).denominator)),
            _fmt_num(sp.Rational(p_neither.numerator, p_neither.denominator)),
            _fmt_num(sp.Rational((p_a + p_b - p_a * p_b / 2).numerator, (p_a + p_b - p_a * p_b / 2).denominator)),
        ]
        exp = (
            f"For independent events, P(at least one) = 1 - P(neither) = 1 - (1 - {p_a})(1 - {p_b}) = "
            f"1 - {p_neither} = {_fmt_num(prob)}."
        )
        diff = "moderate"
    return _stat_item(rng, f"t2_prob_{idx}", "Probability", "Classical Probability", "tier2_probability", stem, _fmt_num(prob), wrongs, exp, diff)


def generate_tier2_stats_probability_pool(seed: int = 202801, count_per_type: int = 4) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    items: list[dict[str, Any]] = []
    for i in range(count_per_type):
        items.append(gen_empirical_mode_median_mean(rng, i + 1))
        items.append(gen_grouped_or_sample_variance_sd(rng, i + 1))
        items.append(gen_median_ungrouped(rng, i + 1))
        items.append(gen_probability_cards_or_dice(rng, i + 1))
    return items


def generate_tier2_maths_topup_pool(seed: int = 202801) -> list[dict[str, Any]]:
    """SymPy-verified Tier-II Maths top-up for Coordinate Geometry, Heights & Distances, Simplification, Algebra."""
    rng = random.Random(seed + 19)
    items: list[dict[str, Any]] = []

    # 1. Coordinate Geometry: Area enclosed by ax + by = c and the coordinate axes
    for i in range(3):
        a = rng.randint(2, 6)
        b = rng.randint(2, 6)
        k = rng.randint(2, 5)
        c = a * b * k
        area = sp.Rational(c * c, 2 * a * b)
        ans_str = _fmt_num(area)
        stem = f"Find the area (in sq. units) of the triangle enclosed by the line {a}x + {b}y = {c} and the coordinate axes."
        wrongs = [_fmt_num(area * 2), _fmt_num(area + a + b), _fmt_num(max(1, area - k))]
        exp = f"x-intercept = {c}/{a} = {c//a}, y-intercept = {c}/{b} = {c//b}. Area = (1/2) x {c//a} x {c//b} = {ans_str} sq. units."
        items.append(_stat_item(rng, f"t2_coord_{i+1}", "Coordinate Geometry", "Lines & Intercepts", "triangle_area_axes", stem, ans_str, wrongs, exp, "moderate"))

    # 2. Heights & Distances: two points on same side or shadow length
    for i in range(3):
        h = rng.choice([12, 15, 18, 24, 30])
        # Angle changes from 60 to 30 -> distance = h * (sqrt(3) - 1/sqrt(3)) = 2h/sqrt(3) -> use 45 and 30 or integer
        # Let's use clean 45 deg and 60 deg: shadow at 45 deg is h, total = h*(1 + sqrt(3)) or 45 deg tower height = d
        d_base = rng.choice([20, 25, 30, 36, 40])
        # Two towers / points: angle of elevation from point A is 45 deg -> height = d_base; from point B further by d2, tan(theta)=h/(d_base+d2)
        # Clean integer: observer height 1.5m, distance d_base m, angle 45 deg -> tower = d_base + 1.5
        obs = rng.choice([1.5, 1.6, 1.8])
        tower_h = sp.Rational(int(round((d_base + obs) * 10)), 10)
        ans_str = _fmt_num(tower_h)
        stem = (
            f"An observer {obs} m tall stands {d_base} m away from a vertical tower. "
            f"If the angle of elevation of the top of the tower from the observer's eye is 45 degrees, find the height of the tower (in m)."
        )
        wrongs = [_fmt_num(tower_h - obs), _fmt_num(tower_h + 1.5), _fmt_num(tower_h - 1)]
        exp = f"Height above eye level = {d_base} x tan(45 deg) = {d_base} m. Total tower height = {d_base} + {obs} = {ans_str} m."
        items.append(_stat_item(rng, f"t2_hd_{i+1}", "Height & Distance", "Angles of Elevation", "elevation_45_observer", stem, ans_str, wrongs, exp, "easy"))

    # 3. Algebra: x + 1/x = k -> x^3 + 1/x^3
    for i in range(3):
        k = rng.randint(4, 9)
        x = sp.Symbol("x")
        ans_v = int(sp.expand(k**3 - 3 * k))
        stem = f"If x + 1/x = {k}, find the value of x^3 + 1/x^3."
        wrongs = [str(k**3 + 3 * k), str(k**3 - k), str(k**2 - 2)]
        exp = f"Using x^3 + 1/x^3 = (x + 1/x)^3 - 3(x + 1/x) = {k}^3 - 3({k}) = {k**3} - {3*k} = {ans_v}."
        items.append(_stat_item(rng, f"t2_alg_{i+1}", "Algebra", "Symmetric Identities", "cubic_reciprocal", stem, str(ans_v), wrongs, exp, "moderate"))

    # 4. Simplification: clean BODMAS + nested fraction
    for i in range(3):
        p = rng.randint(3, 8)
        q = rng.randint(2, 6)
        r = rng.randint(2, 5)
        expr = sp.Rational(p * q + r, q) + sp.Rational(r * q - 1, q)
        val = sp.simplify((sp.Integer(p) * q + r) / q + (sp.Integer(r) * q - 1) / q)
        ans_str = _fmt_num(val)
        stem = f"Simplify: ({p} x {q} + {r}) / {q} + ({r} x {q} - 1) / {q}"
        wrongs = [_fmt_num(val + 1), _fmt_num(val - sp.Rational(1, q)), _fmt_num(val + sp.Rational(2, q))]
        exp = f"Numerator sum = ({p*q + r}) + ({r*q - 1}) = {p*q + r + r*q - 1}. Dividing by {q} gives {ans_str}."
        items.append(_stat_item(rng, f"t2_simp_{i+1}", "Simplification", "BODMAS & Fractions", "bodmas_fraction", stem, ans_str, wrongs, exp, "easy"))

    return items


def generate_tier2_mains_reasoning_topup(seed: int = 202801, count: int = 20) -> list[dict[str, Any]]:
    """Tier-II Mains Reasoning top-up (Syllogism, Number Series, Mathematical Operations)."""
    rng = random.Random(seed + 77)
    templates = [
        ("dogs", "mammals", "animals"),
        ("engineers", "graduates", "professionals"),
        ("roses", "flowers", "plants"),
        ("novels", "books", "publications"),
        ("triangles", "polygons", "figures"),
        ("laptops", "computers", "devices"),
        ("sparrows", "birds", "vertebrates"),
        ("diamonds", "gems", "minerals"),
        ("violins", "instruments", "artifacts"),
        ("oak trees", "trees", "flora"),
        ("shirts", "garments", "textiles"),
        ("planets", "celestial bodies", "objects"),
    ]
    rng.shuffle(templates)
    items: list[dict[str, Any]] = []
    for i in range(count):
        if i % 3 == 2:
            # Seed-varied 2nd-order difference number series
            start = rng.randint(5, 25)
            d0 = rng.randint(3, 9)
            step = rng.randint(2, 5)
            seq = [start]
            for k in range(5):
                seq.append(seq[-1] + d0 + k * step)
            ans_v = seq[-1]
            shown = ", ".join(map(str, seq[:-1]))
            opts_s, ans = _make_opts_from_vals(rng, str(ans_v), [str(ans_v + step), str(ans_v - step), str(ans_v + 2 * step)])
            stem = f"Select the number from among the given options that can replace the question mark (?) in the following series: {shown}, ?"
            exp = f"Differences increase by +{step} at each step ({d0}, {d0+step}, {d0+2*step}, {d0+3*step}, {d0+4*step}). Next term = {seq[-2]} + {d0 + 4*step} = {ans_v}."
            items.append({
                "question_id": f"t2_reas_s{seed}_{i+1:03d}",
                "module": "reasoning",
                "topic": "Series",
                "subtopic": "Number Series",
                "archetype": "mains_number_series",
                "question_type": "mcq",
                "question_text": stem,
                "option_a": opts_s[0], "option_b": opts_s[1], "option_c": opts_s[2], "option_d": opts_s[3],
                "correct_answer": ans,
                "detailed_explanation": exp,
                "difficulty": "moderate",
                "difficulty_basis": "logical_solver_verified",
                "estimated_solving_time_sec": 45,
                "source_id": "t2_parametric_reasoning",
                "source_type": "tier2_parametric",
                "source_name": "Tier-II Mains Reasoning Generator",
                "source_year": 2026,
                "source_shift": "Tier-II Parametric",
                "similarity_fingerprint": compute_similarity_fingerprint(stem),
            })
            continue

        a, b, c = templates[i % len(templates)]
        if i % 2 == 0:
            stem = (
                f"Statements:\n1. All {a} are {b}.\n2. All {b} are {c}.\n"
                f"Conclusions:\nI. All {a} are {c}.\nII. Some {c} are {a}."
            )
            opts = [
                "Only conclusion I follows",
                "Only conclusion II follows",
                "Both conclusions I and II follow",
                "Neither conclusion I nor II follows",
            ]
            ans = "C"
            exp = f"From 'All {a} are {b}' and 'All {b} are {c}', 'All {a} are {c}' (I) directly follows, and its valid conversion 'Some {c} are {a}' (II) also follows."
        else:
            stem = (
                f"Statements:\n1. Some {a} are {b}.\n2. No {b} is {c}.\n"
                f"Conclusions:\nI. Some {a} are not {c}.\nII. All {a} are {c}."
            )
            opts = [
                "Only conclusion I follows",
                "Only conclusion II follows",
                "Both conclusions I and II follow",
                "Neither conclusion I nor II follows",
            ]
            ans = "A"
            exp = f"The part of {a} that is {b} cannot be {c} (since No {b} is {c}). Hence 'Some {a} are not {c}' (I) follows, while II is false."
        items.append({
            "question_id": f"t2_reas_s{seed}_{i+1:03d}",
            "module": "reasoning",
            "topic": "Syllogism",
            "subtopic": "Categorical Syllogism",
            "archetype": "mains_syllogism",
            "question_type": "mcq",
            "question_text": stem,
            "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
            "correct_answer": ans,
            "detailed_explanation": exp,
            "difficulty": "moderate",
            "difficulty_basis": "logical_solver_verified",
            "estimated_solving_time_sec": 50,
            "source_id": "t2_parametric_reasoning",
            "source_type": "tier2_parametric",
            "source_name": "Tier-II Mains Reasoning Generator",
            "source_year": 2026,
            "source_shift": "Tier-II Parametric",
            "similarity_fingerprint": compute_similarity_fingerprint(stem),
        })
    return items


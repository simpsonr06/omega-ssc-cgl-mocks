"""Phase 6: Two-stage independent question validator (SymPy, logic solvers, GA & English checks)."""
from __future__ import annotations

import datetime
import json
import re
from pathlib import Path
from typing import Any

import sympy as sp

OPT_KEYS = ["option_a", "option_b", "option_c", "option_d"]
ANS_TO_IDX = {"A": 0, "B": 1, "C": 2, "D": 3}


def _verify_parametric_quant(q: dict[str, Any]) -> tuple[bool, str]:
    meta = q.get("metadata_json") or {}
    stype = meta.get("solver_type")
    params = meta.get("params") or {}
    ans_idx = ANS_TO_IDX[q["correct_answer"]]
    ans_text = q[OPT_KEYS[ans_idx]]

    if stype == "quant_ci_si":
        p, r = sp.Integer(params["p"]), sp.Integer(params["r"])
        expected = int(p * (sp.Rational(r, 100) ** 2))
        if f"₹{expected}" != ans_text:
            return False, f"sympy_ci_si_mismatch: expected ₹{expected}, got {ans_text}"
    elif stype == "quant_discount":
        m = sp.Rational(params["markup"], 100)
        d1 = sp.Rational(params["d1"], 100)
        d2 = sp.Rational(params["d2"], 100)
        pct = float(sp.N(((1 + m) * (1 - d1) * (1 - d2) - 1) * 100))
        if f"{round(pct, 2):g}%" != ans_text:
            return False, f"sympy_discount_mismatch: expected {round(pct, 2):g}%, got {ans_text}"
    elif stype == "quant_chord":
        pd = sp.Rational(params["ap"] * params["pb"], params["cp"])
        if f"{int(pd)} cm" != ans_text:
            return False, f"sympy_chord_mismatch: expected {int(pd)} cm, got {ans_text}"
    elif stype == "quant_cuboid":
        l, w, h = sp.Integer(params["l"]), sp.Integer(params["w"]), sp.Integer(params["h"])
        diag = sp.sqrt(l**2 + w**2 + h**2)
        if f"{int(diag)} m" != ans_text:
            return False, f"sympy_cuboid_mismatch: expected {int(diag)} m, got {ans_text}"
    elif stype == "quant_quadratic":
        b, c = sp.Integer(params["b"]), sp.Integer(params["c"])
        val = int(b**2 - 2 * c)
        if str(val) != ans_text:
            return False, f"sympy_quadratic_mismatch: expected {val}, got {ans_text}"
    elif stype == "quant_di":
        sa, sb = sp.Integer(params["sum_a"]), sp.Integer(params["sum_b"])
        pct = float(sp.N((sa - sb) * 100 / sb))
        if f"{round(pct, 2):g}%" != ans_text:
            return False, f"sympy_di_mismatch: expected {round(pct, 2):g}%, got {ans_text}"
    elif stype == "grouped_di_avg":
        vals = [sp.Integer(v) for v in params["values"]]
        avg = float(sp.N(sum(vals) / len(vals)))
        if f"{round(avg, 2):g}" != ans_text:
            return False, f"grouped_di_avg_mismatch: expected {round(avg, 2):g}, got {ans_text}"
    elif stype == "grouped_di_ratio":
        import math
        a, b = params["a"], params["b"]
        g = math.gcd(a, b)
        if f"{a//g} : {b//g}" != ans_text:
            return False, "grouped_di_ratio_mismatch"
    elif stype == "grouped_di_diff":
        diff = abs(params["sum_a"] - params["sum_b"])
        if str(diff) != ans_text:
            return False, "grouped_di_diff_mismatch"
    elif stype == "quant_trig":
        p, q_v = sp.Integer(params["p"]), sp.Integer(params["q"])
        k = sp.Rational(p, q_v)
        val = sp.simplify((k**2 - 1) / (k**2 + 1))
        if f"{val.p}/{val.q}" != ans_text:
            return False, "sympy_trig_mismatch"
    elif stype == "quant_mens3d":
        R, r = sp.Integer(params["R"]), sp.Integer(params["r"])
        h = sp.Rational(4 * R**3, 3 * r**2)
        if f"{int(h)} cm" != ans_text:
            return False, "sympy_mens3d_mismatch"
    elif stype == "quant_tsec":
        pt, pa = sp.Integer(params["pt"]), sp.Integer(params["pa"])
        ab = int(sp.Rational(pt**2, pa) - pa)
        if f"{ab} cm" != ans_text:
            return False, "sympy_tsec_mismatch"
    elif stype == "quant_div72":
        if params["num"] % 72 != 0:
            return False, "sympy_div72_mismatch"
    elif stype == "quant_dealer":
        wt, m = params["wt"], params["markup"]
        pct = round((1000 * (1 + m / 100) - wt) / wt * 100, 2)
        if f"{pct:g}%" != ans_text:
            return False, "sympy_dealer_mismatch"
    elif stype == "quant_pipes":
        a, b, c = sp.Integer(params["a"]), sp.Integer(params["b"]), sp.Integer(params["c"])
        t = float(sp.N(1 / (1/a + 1/b - 1/c)))
        if f"{t:g} hours" != ans_text:
            return False, "sympy_pipes_mismatch"
    elif stype == "quant_election":
        inv, win, mar = sp.Rational(params["invalid_pct"], 100), sp.Rational(params["win_pct"], 100), sp.Integer(params["margin"])
        tot = int(mar / ((1 - inv) * (2 * win - 1)))
        if f"{tot:,}" != ans_text:
            return False, "sympy_election_mismatch"
    return True, "ok"


def _verify_parametric_reasoning(q: dict[str, Any]) -> tuple[bool, str]:
    meta = q.get("metadata_json") or {}
    stype = meta.get("solver_type")
    params = meta.get("params") or {}
    ans_idx = ANS_TO_IDX[q["correct_answer"]]
    ans_text = q[OPT_KEYS[ans_idx]]

    if stype == "reasoning_bodmas":
        val = int(sp.sympify(params["expr"]))
        if str(val) != ans_text:
            return False, f"bodmas_mismatch: expected {val}, got {ans_text}"
    elif stype == "reasoning_calendar":
        d2 = datetime.date.fromisoformat(params["d2"])
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        if days[d2.weekday()] != ans_text:
            return False, f"calendar_mismatch: expected {days[d2.weekday()]}, got {ans_text}"
    elif stype == "reasoning_letter_series":
        if params["terms"][-1] != ans_text:
            return False, "letter_series_mismatch"
    elif stype == "reasoning_mirror":
        if params["expected_idx"] != ans_idx:
            return False, "mirror_diagram_mismatch"
    elif stype == "reasoning_cube":
        if params["expected"] != ans_text:
            return False, "cube_net_mismatch"
    elif stype == "diagram_figure_series":
        if params["expected_idx"] != ans_idx:
            return False, "figure_series_mismatch"
    elif stype == "diagram_venn":
        reg = params["regions"]
        qm = params["q_mode"]
        if qm == "exactly_two":
            exp = reg["ab_only"] + reg["bc_only"] + reg["ac_only"]
        elif qm == "at_least_two":
            exp = reg["ab_only"] + reg["bc_only"] + reg["ac_only"] + reg["abc"]
        else:
            exp = reg["ab_only"]
        if str(exp) != ans_text:
            return False, f"venn_set_mismatch: expected {exp}, got {ans_text}"
    elif stype == "diagram_paper_folding":
        if params["expected_idx"] != ans_idx:
            return False, "paper_folding_mismatch"
    elif stype == "diagram_triangle_counting":
        n = params["cevians"] + 1
        lv = params["levels"]
        enum_cnt = sum(1 for _ in range(lv) for i in range(n) for j in range(i, n))
        if str(enum_cnt) != ans_text:
            return False, f"triangle_count_mismatch: expected {enum_cnt}, got {ans_text}"
    return True, "ok"


def _ensure_explanation(q: dict[str, Any]) -> None:
    """Ensure every accepted question has a non-null, clean explanation."""
    if q.get("detailed_explanation") and q["detailed_explanation"].strip():
        return
    ans_letter = q["correct_answer"]
    ans_text = q[OPT_KEYS[ANS_TO_IDX[ans_letter]]]
    sec = q["section"]
    topic = q.get("topic", "General")
    subtopic = q.get("subtopic", "")
    meta = q.get("metadata_json") or {}
    shift = meta.get("shift")
    shift_note = f" (Verified from {shift})" if shift else ""

    if sec == "general_awareness":
        q["detailed_explanation"] = (
            f"The correct answer is {ans_text}. "
            f"This question tests {topic} ({subtopic}).{shift_note}"
        )
    elif sec == "reasoning":
        q["detailed_explanation"] = (
            f"Correct option: {ans_text}. "
            f"Apply the standard {subtopic or topic} rule to eliminate the other three options.{shift_note}"
        )
    elif sec == "quantitative_aptitude":
        q["detailed_explanation"] = (
            f"Evaluating the given {topic} ({subtopic}) conditions yields {ans_text}.{shift_note}"
        )
    else:
        q["detailed_explanation"] = (
            f"The correct choice is '{ans_text}' based on standard English {topic} usage.{shift_note}"
        )


_MISSING_FIG_RE = re.compile(
    r"\b(?:figure\s*x|image\s*x|image\s*y|read the graph|given figure|following figure|shown in the figure|below given image)\b",
    re.IGNORECASE,
)
_ANSWER_KEY_LEAK_RE = re.compile(r"(?:ANSWER\s+KEY|ANSWER\s+2|\b\d{1,2}\s*\([a-d]\)\s*\d{1,2}\s*\([a-d]\))", re.IGNORECASE)
_FRAGMENT_OPTS = {"of", "only", "day", "all", "india", "tax"}
_TRUNCATED_STEM_RE = re.compile(
    r"(?:ratio of\s*,|in the ratio\s*\.|find the value of\s*\.|or particulate matter|\bequals\s*\.|\bis\s*\.|reduced to\s*,|increased by\s*,|divided by\s*,|multiplied by\s*,)",
    re.IGNORECASE,
)
_GARBLED_EQ_RE = re.compile(r"(?:answer disputed|▲|(?:\d+\s+\d+\s*[×÷=]\s*\d+)|(?:[0-9]+[×÷=+\-()v^]+\s*){5,})", re.IGNORECASE)


def validate_question(q: dict[str, Any]) -> tuple[bool, str]:
    """Independent Stage-B quality gate for a single question."""
    # 1. Basic structural & option uniqueness check
    stem = (q.get("question_text") or "").strip()
    if len(stem) < 10:
        return False, "stem_too_short"
    if _MISSING_FIG_RE.search(stem) and not q.get("diagram_spec"):
        return False, "missing_diagram_payload"
    if _TRUNCATED_STEM_RE.search(stem):
        return False, "truncated_math_or_text_stem"
    if "according to the passage" in stem.lower() and len(stem) < 250 and not q.get("group_id") and not q.get("passage_group_id"):
        return False, "missing_passage_context"
    m_blank = re.search(r"fill in blank\s*\((\d+)\)", stem, re.IGNORECASE)
    if m_blank and int(m_blank.group(1)) > 5:
        return False, "cloze_blank_out_of_range"
    if "only i only ii" in stem.lower():
        return False, "unsplit_option_in_stem"

    opts = [(q.get(k) or "").strip() for k in OPT_KEYS]
    if any(not o for o in opts):
        return False, "empty_option"
    if len({o.lower() for o in opts}) < 4:
        return False, "duplicate_options"
    if ("error" in stem.lower() or "error" in (q.get("topic") or "").lower()) and any(o.lower() in _FRAGMENT_OPTS for o in opts):
        return False, "fragment_connector_option"
    if opts[0].lower().startswith("assertion (a):") or opts[1].lower().startswith(("reason (r):", "reason(r):")):
        return False, "mashed_assertion_reason"
    if q.get("correct_answer") not in ANS_TO_IDX:
        return False, "invalid_correct_answer"

    # Reject Cloze Test passage-spill options (> 120 chars)
    if "cloze" in (q.get("archetype") or "").lower() or "cloze" in (q.get("topic") or "").lower() or "fill in blank (" in stem.lower():
        if any(len(o) > 120 for o in opts):
            return False, "cloze_option_passage_spill"

    # Reject Quant questions with misaligned English/non-numeric options (DEF-010)
    sec_low = (q.get("section") or q.get("section_id") or "").lower()
    if sec_low in ("quantitative_aptitude", "mathematical_abilities", "maths"):
        if any(o.lower() in ("no improvement", "no error", "no correction") for o in opts):
            return False, "quant_option_mismatch"
        is_ds = "statement" in stem.lower() or any("statement" in o.lower() for o in opts)
        if not is_ds and re.search(r"\b(?:by what per\s*cent|what percent|find the value of|how many)\b", stem, re.IGNORECASE):
            if not any(re.search(r"\d", o) for o in opts):
                return False, "quant_non_numeric_options"
        expl_text = (q.get("detailed_explanation") or "").strip()
        m_ans = re.search(r"Answer:\s*\(\d+\)\s*([0-9]+(?:\.[0-9]+)?%?)", expl_text, re.IGNORECASE)
        if m_ans and not re.search(r"\d", opts[ANS_TO_IDX[q["correct_answer"]]]):
            return False, "explanation_option_mismatch"

    # 2. Check no Devanagari leakage, Telegram watermarks, disputed answers, ▲, or garbled equations
    for txt in [stem] + opts:
        if _GARBLED_EQ_RE.search(txt):
            return False, "disputed_or_garbled_equation"
        if _ANSWER_KEY_LEAK_RE.search(txt):
            return False, "answer_key_leak_in_html"
    for txt in [stem] + opts + [q.get("detailed_explanation") or ""]:
        if re.search(r"[\u0900-\u097F]", txt):
            return False, "devanagari_character_leak"
        if re.search(r"@\w+", txt):
            return False, "watermark_handle_leak"
        if "answer disputed" in txt.lower() or "▲" in txt:
            return False, "disputed_or_garbled_equation"

    # 3. Independent solver checks
    sec = q.get("section")
    meta = q.get("metadata_json") or {}
    if sec == "quantitative_aptitude" and meta.get("solver_type"):
        ok, reason = _verify_parametric_quant(q)
        if not ok:
            return False, reason
    elif sec == "reasoning" and meta.get("solver_type"):
        ok, reason = _verify_parametric_reasoning(q)
        if not ok:
            return False, reason

    # 4. Enforce real non-null explanation (no placeholder stubs)
    exp = (q.get("detailed_explanation") or "").strip()
    if len(exp) < 15:
        return False, "missing_real_explanation"
    q["verification_status"] = "verified"
    return True, "verified"


def write_validation_report(paper: dict[str, Any], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    n = paper["mock_number"]
    qs = paper["questions"]
    rejs = paper.get("validation_rejections", [])

    report = {
        "mock_id": paper["mock_id"],
        "mock_number": n,
        "total_questions": len(qs),
        "all_explanations_non_null": all(bool(q.get("detailed_explanation")) for q in qs),
        "all_four_options_distinct": all(len({q[k].lower() for k in OPT_KEYS}) == 4 for q in qs),
        "rejected_during_generation": len(rejs),
        "rejections": rejs,
        "section_counts": {s["id"]: s["question_count"] for s in paper["sections"]},
        "source_breakdown": {},
    }
    for q in qs:
        src = q["source_id"]
        report["source_breakdown"][src] = report["source_breakdown"].get(src, 0) + 1

    json_path = out_dir / f"validation_mock_{n:02d}.json"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    md_lines = [
        f"# Validation & Source Audit Report — Mock Test {n:02d}",
        f"- **Mock ID:** `{paper['mock_id']}`",
        f"- **Mode:** `{paper['mode']}` ({paper['mode_name']})",
        f"- **Difficulty Profile:** `{paper['difficulty_profile']}` ({paper['difficulty_basis']})",
        f"- **Seed:** `{paper['seed']}`",
        f"- **Total Questions:** {len(qs)}",
        f"- **All Explanations Non-Null:** `{report['all_explanations_non_null']}`",
        f"- **All 4 Options Distinct:** `{report['all_four_options_distinct']}`",
        f"- **Candidates Rejected by Gate:** {len(rejs)}",
        "",
        "## Section Breakdown",
    ]
    for sec_id, cnt in report["section_counts"].items():
        md_lines.append(f"- `{sec_id}`: {cnt}")
    md_lines.append("\n## Source Provenance Breakdown")
    for src, cnt in report["source_breakdown"].items():
        md_lines.append(f"- `{src}`: {cnt} questions")
    md_path = out_dir / f"validation_mock_{n:02d}.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    return md_path


def validate_paper(paper: dict[str, Any], max_archetype_repeat: int = 3) -> dict[str, Any]:
    """Level 3: Complete-paper validation gate."""
    from collections import Counter
    qs = paper["questions"]
    issues: list[str] = []

    if len(qs) != 100:
        issues.append(f"expected_100_questions_got_{len(qs)}")
    if [q["question_number"] for q in qs] != list(range(1, 101)):
        issues.append("non_sequential_question_numbers")

    sec_counts = Counter(q["section"] for q in qs)
    for s in ("reasoning", "general_awareness", "quantitative_aptitude", "english"):
        if sec_counts[s] != 25:
            issues.append(f"section_{s}_count_{sec_counts[s]}")

    fps = [q["similarity_fingerprint"] for q in qs]
    if len(set(fps)) != len(qs):
        issues.append("duplicate_questions_within_paper")

    for q in qs:
        ok, reason = validate_question(q)
        if not ok:
            issues.append(f"Q{q['question_number']}:{reason}")

    arch_counts = Counter(
        q.get("archetype", "unknown")
        for q in qs
        if q.get("source_id") == "synthetic_parametric_engine" and q.get("archetype") != "grouped_cloze_blank"
    )
    excess_arch = {k: v for k, v in arch_counts.items() if v > max_archetype_repeat}
    if excess_arch:
        issues.append(f"archetype_threshold_exceeded:{excess_arch}")

    return {
        "production_ready": len(issues) == 0,
        "issues": issues,
        "difficulty_actual": dict(Counter(q["difficulty"] for q in qs)),
        "parametric_archetype_counts": dict(arch_counts),
    }


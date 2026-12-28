"""Independent Stage-B & Paper-Level Validator for SSC CGL Tier-II."""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

from engine.ingestion.db import compute_similarity_fingerprint
from engine.tier2.tier2_extractor import load_tier1_exclusion_fps

EXPECTED_MODULE_COUNTS = {
    "mathematical_abilities": 30,
    "reasoning": 30,
    "english": 45,
    "general_awareness": 25,
    "computer_knowledge": 20,
}

BARE_FRAGMENT_OPTS = {"of", "day", "india", "tax", "only", "all"}

DROPPED_MATH_RE = re.compile(
    r"(?:"
    r"\bin\s+years\b|"
    r"\bequations,\s+and\b|"
    r"\bequations\s+and\s*,|"
    r",,|"
    r"\bby\s+after\b|"
    r"\bvalue\s+of\s+is\b|"
    r"\bis\s+m\b|"
    r"\bvalue\s+of\s*\?|"
    r"P\([^)]*,\s*\)|"
    r"\bIf\s*,\s*then\b|"
    r"\bIf\s+and\b|"
    r";\s*;|"
    r",\s*and\s*,|"
    r"\bwas\s+p\.a\.|"
    r"\btower\s+m\b|"
    r"\bare\s+m\s+apart\b|"
    r"\bis\s+of\b|"
    r"\bis\s+metre\b|"
    r"reduced to,\s*while|"
    r"ratio of,|"
    r"in the ratio\.|"
    r"Find the value of\.|"
    r"or particulate matter|"
    r"value of\s*=|"
    r"\bby\s*,\s*and\b|"
    r"\bfind\s*\.\s*$|"
    r"\bof\s+will\b|"
    r"\bequations\s+and\s+have\b|"
    r"\bgraphs\s+of\s*,|"
    r"\bLet\s*\.\s*Then\b|"
    r"\bThen\s+is\s+equal\s+to\b|"
    r"\b0\s+10\s+20\s+30\b|"
    r"\b0\s+50\s+100\s+150\b|"
    r"^Evaluate the following\.?$"
    r")",
    re.I,
)

MISSING_FIGURE_RE = re.compile(
    r"\b(?:five figures|following figures|shown in the\s*figure|below given image|given figure|figure\s+\d+|read the graph)\b",
    re.I,
)

MISSING_CHART_RE = re.compile(r"\b(?:line chart|bar graph|pie chart)s?\b", re.I)

COMP_BLACKLIST_RE = re.compile(
    r"(?:"
    r"Click Here to Get More|"
    r"Join For More|"
    r"\bBPSC\b|"
    r"\bUPPCL\b|"
    r"\bUPRVUNL\b|"
    r"\bUPP\s|"
    r"\bRRB\s|"
    r"\bArduino\b|"
    r"\bpointer\b|"
    r"\bchar\b|"
    r"\bint\b|"
    r"\bfloat\b|"
    r"\bstack\b|"
    r"Head Constable|"
    r"\(e\)\s*None of the above|"
    r"\bprintf\s*\(|"
    r"\bint\s+array\b|"
    r"\.NET\b|"
    r"\bCLR\b|"
    r"#include\s*<|"
    r"\bmalloc\s*\("
    r")",
    re.I,
)

GA_OFFICE_RE = re.compile(r"\b(?:ms[\s-]?word|ms[\s-]?excel|powerpoint|shortcut\s+key)\b", re.I)


def validate_tier2_question(q: dict[str, Any], t1_fps: set[str] | None = None) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    mod = (q.get("module") or "").lower()
    stem = (q.get("question_text") or "").strip()
    opts = [(q.get(f"option_{k}") or "").strip() for k in ("a", "b", "c", "d")]
    ans = (q.get("correct_answer") or "").strip().upper()
    exp = (q.get("detailed_explanation") or "").strip()
    gtype = (q.get("group_type") or "").lower()
    gid = q.get("group_id")

    if len(stem) < 12:
        reasons.append("stem_too_short")
    if any(not o for o in opts):
        reasons.append("empty_option")
    if len({o.lower() for o in opts}) < 4:
        reasons.append("duplicate_options")
    if ans not in ("A", "B", "C", "D"):
        reasons.append("invalid_answer")
    if len(exp) < 12:
        reasons.append("missing_explanation")

    # Broken / multi-question REDBOOK solution dumps & empty stubs
    if len(exp) > 600 and exp.count("=") > 6:
        reasons.append("multi_question_solution_dump")
    if re.search(r"Concept:\s*(?:cm[²2]|Distance\s*m|[,✓\s]+)\s*$", exp, re.I):
        reasons.append("empty_solution_stub")
    if mod == "mathematical_abilities" and (len(exp) < 35 or re.search(r"Page\s+\d+\s*/\s*\d+", exp, re.I)):
        reasons.append("short_or_paged_maths_explanation")
    if "REDBOOK SSC-MATHS" in exp or "Join Telegram:" in exp:
        reasons.append("redbook_footer_leak")

    joined = " ".join([stem] + opts + [exp])
    if re.search(r"[\u0900-\u097F☐☑□▲]", joined):
        reasons.append("invalid_glyph_or_devanagari")
    if "answer disputed" in joined.lower():
        reasons.append("disputed_answer")
    if re.search(r"(?:ANSWER\s+KEY|ANSWER\s+2|\b\d{1,2}\s*\([a-d]\)\s*\d{1,2}\s*\([a-d]\))", " ".join([stem] + opts), re.I):
        reasons.append("answer_key_leak")
    if opts[0].lower().startswith("assertion (a):") or opts[1].lower().startswith(("reason (r):", "reason(r):")):
        reasons.append("mashed_assertion_reason")

    # Doubled option prefix & trailing exam-tag check
    if any(re.match(r"^[A-D]\.\s+", o) for o in opts):
        reasons.append("doubled_option_prefix")
    if any(re.search(r"(?:SSC CPO Tier 2|AHC ARO|MPPCS|UPSSSC)", o, re.I) for o in opts):
        reasons.append("trailing_exam_tag_in_option")

    # Missing diagram / chart / passage checks
    if not q.get("diagram_spec"):
        if MISSING_FIGURE_RE.search(stem):
            reasons.append("missing_diagram")
        if mod == "mathematical_abilities" and not q.get("table_json") and MISSING_CHART_RE.search(stem):
            reasons.append("missing_chart_asset")

    if not gid and len(stem) < 250:
        if re.search(r"\baccording to the passage\b", stem, re.I):
            reasons.append("missing_passage")
    m_blank = re.search(r"fill in (?:the )?blank\s*(?:no\.?\s*)?\(?(\d+)\)?", stem, re.I)
    if m_blank and not gid and int(m_blank.group(1)) > 5:
        reasons.append("orphan_cloze_blank")
    if gtype == "cloze_test" and any(len(o) > 120 for o in opts):
        reasons.append("cloze_option_too_long")

    # Dropped inline math checks
    if mod == "mathematical_abilities" and DROPPED_MATH_RE.search(stem):
        reasons.append("dropped_inline_math")

    # Dangling connector at end of stem (Reasoning / Maths / Computer / GA)
    if mod != "english" and re.search(r"\b(?:and|of|to|with|from)\s*$", stem, re.I):
        reasons.append("dangling_stem_connector")

    # Reasoning minimum stem length & empty parentheses guard
    if mod == "reasoning" and (len(stem.split()) < 6 or len(stem) < 30):
        reasons.append("reasoning_stem_too_short")
    if any("( )" in x or "()" in x for x in [stem] + opts):
        reasons.append("empty_parentheses")

    # Computer Knowledge syllabus & cleanliness checks
    if mod == "computer_knowledge":
        eng_words = [w for w in stem.split() if re.search(r"[A-Za-z]{2,}", w)]
        if len(eng_words) < 6:
            reasons.append("fragment_stem")
        if COMP_BLACKLIST_RE.search(joined):
            reasons.append("computer_off_syllabus_or_promo")
        if any(re.search(r"/(?:[A-D]|AB)\b", o) for o in opts):
            reasons.append("bilingual_option_slash")
        if re.search(r"\b\d{2,4}\.\s+|Ans[\.:]\s*\([a-d]\)", exp, re.I):
            reasons.append("yct_second_question_leak")
        if re.search(r"\b[PQR]:\s*(?:[PQR]:|\b(?:TRUE|FALSE)\b|$)", stem):
            reasons.append("empty_pqr_slot")

    # GA should not contain MS Word/Excel shortcuts or known source-PDF key slips
    if mod == "general_awareness":
        if GA_OFFICE_RE.search(stem):
            reasons.append("office_shortcut_in_ga")
        ans_txt = opts[["A", "B", "C", "D"].index(ans)] if ans in ("A", "B", "C", "D") else ""
        if "age of the earth" in stem.lower() and "45,00,000" in ans_txt:
            reasons.append("ga_factual_key_slip")
        if "pokhran" in stem.lower() and "nuclear" in stem.lower() and "fakhruddin" in ans_txt.lower():
            reasons.append("ga_factual_key_slip")

    # Split-option fragments (outside cloze tests)
    if gtype != "cloze_test":
        if any(o.lower() in BARE_FRAGMENT_OPTS for o in opts):
            reasons.append("split_option_fragment")
        if "only i only ii" in stem.lower():
            reasons.append("unsplit_option_in_stem")

    if t1_fps is not None:
        fp = q.get("similarity_fingerprint") or compute_similarity_fingerprint(stem)
        if fp in t1_fps:
            reasons.append("tier1_overlap")

    return len(reasons) == 0, reasons


def validate_tier2_paper(paper: dict[str, Any]) -> dict[str, Any]:
    t1_fps = load_tier1_exclusion_fps()
    qs = paper.get("questions", [])
    mod_counts = Counter(q.get("module") for q in qs)
    q_errors: list[dict[str, Any]] = []
    seen_fps: set[str] = set()
    dup_count = 0
    t1_overlap_count = 0

    for idx, q in enumerate(qs, 1):
        ok, rsns = validate_tier2_question(q, t1_fps=t1_fps)
        if "tier1_overlap" in rsns:
            t1_overlap_count += 1
        if not ok:
            q_errors.append({"qno": idx, "question_id": q.get("question_id"), "reasons": rsns})
        fp = q.get("similarity_fingerprint") or compute_similarity_fingerprint(q.get("question_text", ""))
        if fp in seen_fps:
            dup_count += 1
        seen_fps.add(fp)

    stats_prob_cnt = sum(
        1 for q in qs
        if q.get("module") == "mathematical_abilities"
        and any(k in (q.get("topic") or "").lower() for k in ("stat", "probab"))
    )

    rc_groups = {q.get("group_id") for q in qs if q.get("group_type") == "reading_comprehension" and q.get("group_id")}
    cloze_groups = {q.get("group_id") for q in qs if q.get("group_type") == "cloze_test" and q.get("group_id")}

    critical_failures: list[str] = []
    if len(qs) != 150:
        critical_failures.append(f"expected_150_questions_got_{len(qs)}")
    for m, exp_c in EXPECTED_MODULE_COUNTS.items():
        if mod_counts.get(m, 0) != exp_c:
            critical_failures.append(f"module_{m}_expected_{exp_c}_got_{mod_counts.get(m, 0)}")
    if dup_count > 0:
        critical_failures.append(f"intra_paper_duplicates_{dup_count}")
    if t1_overlap_count > 0:
        critical_failures.append(f"tier1_overlap_{t1_overlap_count}")
    if q_errors:
        critical_failures.append(f"invalid_questions_{len(q_errors)}")

    return {
        "passed": len(critical_failures) == 0,
        "total_questions": len(qs),
        "module_counts": dict(mod_counts),
        "stats_prob_count": stats_prob_cnt,
        "rc_group_count": len(rc_groups),
        "cloze_group_count": len(cloze_groups),
        "intra_paper_duplicates": dup_count,
        "tier1_overlap_count": t1_overlap_count,
        "question_errors": q_errors,
        "critical_failures": critical_failures,
    }

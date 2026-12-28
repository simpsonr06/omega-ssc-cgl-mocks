"""Specialized PDF extractors for the SSC CGL Tier-I starter corpus."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pymupdf

from engine.classification.classifier import classify_question

NUM_TO_OPT = {"1": "A", "2": "B", "3": "C", "4": "D"}


def _clean(text: str) -> str:
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _has_garbled_or_empty_options(opts: list[str]) -> bool:
    for o in opts:
        s = o.strip()
        if not s or len(s) == 0:
            return True
    return False


# ---------------------------------------------------------------------------
# 1. Reference Mock PDF (sample/ssc-cgl-mock-test1-en.pdf)
# ---------------------------------------------------------------------------
def extract_reference_mock(pdf_path: Path, source_id: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    doc = pymupdf.open(str(pdf_path))

    # Answer key on page 13 (0-indexed 12)
    ak_text = doc[12].get_text("text")
    ans_map: dict[int, str] = {}
    for m in re.finditer(r"\b(\d{1,3})\.\s*\(([1-4])\)", ak_text):
        ans_map[int(m.group(1))] = NUM_TO_OPT[m.group(2)]

    # Explanations on pages 14-21 (0-indexed 13..20)
    exp_raw = "\n".join(
        re.sub(r"(?m)^(?:SSC CGL:|@abhishek_explained).*$", "", doc[i].get_text("text"))
        for i in range(13, len(doc))
    )
    exp_raw = re.sub(r"(?m)^Reasons:.*$", "", exp_raw)
    exp_raw = re.sub(r"(?m)^End of the free sample.*$", "", exp_raw)

    exp_map: dict[int, dict[str, str]] = {}
    exp_parts = re.split(r"(?m)^(\d{1,3})\s+(?=\([1-4]\))", exp_raw)
    for i in range(1, len(exp_parts) - 1, 2):
        qno = int(exp_parts[i])
        body = exp_parts[i + 1].strip()
        trick = None
        mistake = None
        m_tr = re.search(r"(?m)^Trick:\s*(.+)$", body)
        if m_tr:
            trick = m_tr.group(1).strip()
        m_cm = re.search(r"(?m)^Common mistake:\s*(.+)$", body)
        if m_cm:
            mistake = m_cm.group(1).strip()
        exp_map[qno] = {
            "explanation": _clean(body),
            "trick": trick,
            "common_mistake": mistake,
        }

    # Questions on pages 3-12 (0-indexed 2..11)
    q_pages = []
    passage_text = None
    for i in range(2, 12):
        t = doc[i].get_text("text")
        t = re.sub(r"(?m)^SSC CGL:.*$", "", t)
        t = re.sub(r"(?m)^Test 1\s*$", "", t)
        t = re.sub(r"(?m)^100 questions.*$", "", t)
        t = re.sub(r"(?m)^(Reasoning|General Awareness|Maths|English)\s+Questions\s+\d+.*$", "", t)
        if i == 11:
            pm = re.search(r"(?s)(Read the passage and answer questions 96 to 100\..*?)(?=\n96\s)", t)
            if pm:
                passage_text = _clean(pm.group(1))
                t = t.replace(pm.group(1), "")
        q_pages.append(t)

    full_q = "\n".join(q_pages)
    chunks = re.split(r"(?m)^(\d{1,3})\s+", full_q)

    parsed: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for i in range(1, len(chunks) - 1, 2):
        qno = int(chunks[i])
        if not (1 <= qno <= 100):
            continue
        blk = chunks[i + 1].strip()
        section = (
            "reasoning" if qno <= 25 else
            "general_awareness" if qno <= 50 else
            "quantitative_aptitude" if qno <= 75 else
            "english"
        )

        # Split options (1) (2) (3) (4)
        om = re.search(r"(?s)^(.*?)\(1\)\s*(.*?)\(2\)\s*(.*?)\(3\)\s*(.*?)\(4\)\s*(.*)$", blk)
        if not om:
            rejected.append({"source_id": source_id, "raw_ref": f"Q{qno}", "section": section, "reason": "option_parse_failed", "raw_snippet": blk[:250]})
            continue

        stem = _clean(om.group(1))
        opts = [_clean(om.group(k)) for k in range(2, 6)]
        if _has_garbled_or_empty_options(opts):
            rejected.append({"source_id": source_id, "raw_ref": f"Q{qno}", "section": section, "reason": "visual_or_empty_option", "raw_snippet": blk[:250]})
            continue

        ans = ans_map.get(qno)
        if not ans:
            rejected.append({"source_id": source_id, "raw_ref": f"Q{qno}", "section": section, "reason": "missing_answer_key", "raw_snippet": blk[:250]})
            continue

        cls = classify_question(section, stem)
        exp_info = exp_map.get(qno, {})
        parsed.append({
            **cls,
            "question_id": f"{source_id}_q{qno:03d}",
            "section": section,
            "question_text": stem,
            "option_a": opts[0],
            "option_b": opts[1],
            "option_c": opts[2],
            "option_d": opts[3],
            "correct_answer": ans,
            "detailed_explanation": exp_info.get("explanation"),
            "shortcut_method": exp_info.get("trick"),
            "common_mistake": exp_info.get("common_mistake"),
            "source_id": source_id,
            "original_or_transformed": "reference_mock",
            "verification_status": "verified",
            "passage_group_id": f"{source_id}_cloze_96_100" if qno >= 96 else None,
            "passage_text": passage_text if qno >= 96 else None,
            "metadata_json": {"ref_qno": qno},
        })

    doc.close()
    return parsed, rejected


# ---------------------------------------------------------------------------
# 2. SSC CGL 2026 Tier-1 PYQ Books
# ---------------------------------------------------------------------------
def extract_2026_pyq(pdf_path: Path, source_id: str, section: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    doc = pymupdf.open(str(pdf_path))
    pages_text: list[str] = []
    for p in doc:
        t = p.get_text("text")
        t = re.sub(r"(?m)^SSC CGL 2026 Tier-1.*$", "", t)
        t = re.sub(r"(?m)^Telegram.*$", "", t)
        pages_text.append(t)
    doc.close()

    full_text = "\n".join(pages_text)

    # Also collect any chapter-end Answer Keys (used in Quant & Reasoning)
    # Format may be "1. (A)", "Q1: (A)", "1. A", or "1  A"
    ak_blocks = re.findall(r"(?s)Answer Key\s*[–-].*?(?=§§c|Solutions|\Z)", full_text)
    chapter_ans: dict[int, str] = {}
    for blk in ak_blocks:
        for m in re.finditer(r"(?m)\bQ?\s*(\d{1,4})[.:)\s]+\(?([A-D])\)?\b", blk):
            chapter_ans[int(m.group(1))] = m.group(2)

    # Strip Solutions sections so solution Q-numbers don't get double-parsed as questions
    q_only_text = re.sub(r"(?s)Answer Key\s*[–-].*?(?=§§c|\Z)", "", full_text)

    # Split by question header: Q 1. or Q1.
    parts = re.split(r"(?m)^Q\s*(\d{1,4})\.\s+", q_only_text)
    parsed: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    current_chapter = "General"
    for i in range(1, len(parts) - 1, 2):
        qno = int(parts[i])
        blk = parts[i + 1]

        # Check if chapter marker appeared in previous chunk
        prev_tail = parts[i - 1][-400:]
        cm = re.findall(r"§§c\s+([^\n§]+)", prev_tail)
        if cm:
            current_chapter = cm[-1].strip().title()

        # Trim at next chapter/topic marker if present
        blk = re.split(r"§§[ct]\s+", blk)[0]

        # Detect inline Answer: (X) or Correct answer: (X)
        ans = None
        m_ans = re.search(r"(?:Answer|Correct answer)\s*:\s*\(([A-D])\)", blk, flags=re.IGNORECASE)
        if m_ans:
            ans = m_ans.group(1).upper()
        elif qno in chapter_ans:
            ans = chapter_ans[qno]

        # Extract Explanation & Concept if present
        explanation = None
        m_exp = re.search(r"(?s)(?:Explanation|Correct answer)\s*:\s*(.*?)(?=\n(?:Answer:|Vocab:|📌)|\Z)", blk)
        if m_exp:
            explanation = _clean(m_exp.group(1))

        # Extract metadata tag [SSC CGL 2026 Tier-1 · ...]
        shift_meta = None
        m_meta = re.search(r"\[(SSC CGL[^\]]+)\]", blk)
        if m_meta:
            shift_meta = m_meta.group(1).strip()

        # Extract stem + options (A) (B) (C) (D)
        q_region = re.split(r"(?m)^(?:Concept|Explanation|Correct answer|Answer)\s*:", blk)[0]
        om = re.search(
            r"(?s)^(.*?)\(A\)\s*(.*?)\(B\)\s*(.*?)\(C\)\s*(.*?)\(D\)\s*(.*)$",
            q_region,
        )
        if not om:
            rejected.append({"source_id": source_id, "raw_ref": f"Q{qno}", "section": section, "reason": "option_parse_failed", "raw_snippet": q_region[:250]})
            continue

        stem = _clean(re.sub(r"\[SSC CGL[^\]]+\]", "", om.group(1)))
        opts = [_clean(om.group(k)) for k in range(2, 6)]

        if "image x:" in stem.lower() or "image y:" in stem.lower():
            rejected.append({"source_id": source_id, "raw_ref": f"Q{qno}", "section": section, "reason": "missing_diagram_image", "raw_snippet": stem[:250]})
            continue

        if _has_garbled_or_empty_options(opts) or len(stem) < 8:
            rejected.append({"source_id": source_id, "raw_ref": f"Q{qno}", "section": section, "reason": "missing_or_vector_option_text", "raw_snippet": q_region[:250]})
            continue

        if not ans:
            rejected.append({"source_id": source_id, "raw_ref": f"Q{qno}", "section": section, "reason": "missing_answer_key", "raw_snippet": stem[:250]})
            continue

        cls = classify_question(section, stem, chapter_hint=current_chapter)
        parsed.append({
            **cls,
            "question_id": f"{source_id}_q{qno:04d}",
            "section": section,
            "question_text": stem,
            "option_a": opts[0],
            "option_b": opts[1],
            "option_c": opts[2],
            "option_d": opts[3],
            "correct_answer": ans,
            "detailed_explanation": explanation,
            "source_id": source_id,
            "original_or_transformed": "original_pyq",
            "verification_status": "verified",
            "metadata_json": {"shift": shift_meta, "chapter": current_chapter, "raw_qno": qno},
        })

    return parsed, rejected


# ---------------------------------------------------------------------------
# 3. RankiQSSC 2024 Hard-to-Easy PDFs (Green highlight = correct answer)
# ---------------------------------------------------------------------------
def _is_green_fill(fill: tuple[float, ...] | None) -> bool:
    if not fill or len(fill) < 3:
        return False
    r, g, b = fill[0], fill[1], fill[2]
    return g > 0.72 and r < 0.65 and b > 0.50


def extract_rankiq_2024(pdf_path: Path, source_id: str, section: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    doc = pymupdf.open(str(pdf_path))
    full_pages: list[str] = []
    # Map (qno_guess or page_idx) -> green option letter via bbox overlap
    page_green_opts: list[list[tuple[float, str]]] = []

    for pno, page in enumerate(doc):
        txt = page.get_text("text")
        txt = re.sub(r"(?m)^Click To Join Telegram.*$", "", txt)
        txt = re.sub(r"(?m)^SSC CGL PRE 2024.*$", "", txt)
        txt = re.sub(r"(?m)^By RankiQSSC\s*$", "", txt)
        full_pages.append(txt)

    # Walk spans in reading order across all pages to match each Q<num> with its green option even across page breaks
    q_to_ans: dict[int, str] = {}
    current_qno: int | None = None
    for pno, page in enumerate(doc):
        green_rects = [
            pymupdf.Rect(d["rect"])
            for d in page.get_drawings()
            if _is_green_fill(d.get("fill"))
        ]
        for b in page.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                line_text = "".join(s["text"] for s in l.get("spans", [])).strip()
                qm = re.match(r"^Q(\d{1,4})\.", line_text)
                if qm:
                    current_qno = int(qm.group(1))
                if green_rects and current_qno is not None:
                    for s in l.get("spans", []):
                        st = s["text"].strip()
                        om = re.match(r"^([A-D])\)", st)
                        if om:
                            sr = pymupdf.Rect(s["bbox"])
                            if any(gr.intersects(sr) for gr in green_rects):
                                q_to_ans[current_qno] = om.group(1)

    doc.close()

    parsed: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    all_text = "\n".join(full_pages)

    parts = re.split(r"(?m)^Q(\d{1,4})\.\s+", all_text)
    for i in range(1, len(parts) - 1, 2):
        qno = int(parts[i])
        blk = parts[i + 1]

        # Extract % Attempted Right and shift metadata
        right_pct = None
        shift_meta = None
        m_stat = re.search(r"([\d.]+)%\s*Attempted Right\s*([\d.]+)%\s*Wrong\s*\{([^}]+)\}", blk)
        if m_stat:
            right_pct = float(m_stat.group(1))
            shift_meta = m_stat.group(3).strip()
            blk = blk[:m_stat.start()]

        om = re.search(r"(?s)^(.*?)\bA\)\s*(.*?)\bB\)\s*(.*?)\bC\)\s*(.*?)\bD\)\s*(.*)$", blk)
        if not om:
            rejected.append({"source_id": source_id, "raw_ref": f"Q{qno}", "section": section, "reason": "option_parse_failed", "raw_snippet": blk[:250]})
            continue

        stem = _clean(om.group(1))
        opts = [_clean(om.group(k)) for k in range(2, 6)]
        if _has_garbled_or_empty_options(opts) or len(stem) < 8:
            rejected.append({"source_id": source_id, "raw_ref": f"Q{qno}", "section": section, "reason": "missing_or_image_option_text", "raw_snippet": blk[:250]})
            continue

        ans = q_to_ans.get(qno)
        if not ans:
            rejected.append({"source_id": source_id, "raw_ref": f"Q{qno}", "section": section, "reason": "unmatched_green_answer_highlight", "raw_snippet": stem[:250]})
            continue

        cls = classify_question(section, stem, right_pct=right_pct)
        parsed.append({
            **cls,
            "question_id": f"{source_id}_q{qno:04d}",
            "section": section,
            "question_text": stem,
            "option_a": opts[0],
            "option_b": opts[1],
            "option_c": opts[2],
            "option_d": opts[3],
            "correct_answer": ans,
            "source_id": source_id,
            "original_or_transformed": "original_pyq",
            "verification_status": "verified",
            "metadata_json": {"shift": shift_meta, "attempted_right_pct": right_pct, "raw_qno": qno},
        })

    return parsed, rejected


"""Phase 7: Editable DOCX publisher matching the SSC CGL Mock Test structure."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from docx import Document
from docx.shared import Pt, RGBColor

NAVY_RGB = RGBColor(0x0D, 0x21, 0x47)
INK_RGB = RGBColor(0x16, 0x22, 0x3B)
SLATE_RGB = RGBColor(0x5B, 0x67, 0x80)
ANS_TO_NUM = {"A": "1", "B": "2", "C": "3", "D": "4"}
OPT_KEYS = ["option_a", "option_b", "option_c", "option_d"]


def publish_docx(paper: dict[str, Any], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    n = paper["mock_number"]

    # Cover / Header
    h = doc.add_heading(f"SSC CGL — FULL MOCK TEST {n:02d}", level=0)
    h.runs[0].font.color.rgb = NAVY_RGB
    p_meta = doc.add_paragraph(
        f"100 Questions · 200 Marks · 60 Minutes (15 min/section) · Mode: {paper['mode_name']} · Seed: {paper['seed']}"
    )
    p_meta.runs[0].font.color.rgb = SLATE_RGB

    # Instructions & Pattern Table
    doc.add_heading("Before you start", level=1).runs[0].font.color.rgb = NAVY_RGB
    doc.add_paragraph("Marking: Right +2, Wrong −0.50, Blank 0. Practice material — not an official SSC publication.")
    tbl = doc.add_table(rows=1, cols=4)
    tbl.style = "Table Grid"
    hdr = tbl.rows[0].cells
    for i, col in enumerate(["Section", "Questions", "Marks", "Time"]):
        hdr[i].text = col
    for sec in paper["exam_pattern"]["sections"]:
        row = tbl.add_row().cells
        row[0].text = sec["display_name"]
        row[1].text = str(sec["question_count"])
        row[2].text = str(sec["marks"])
        row[3].text = f"{sec['duration_minutes']} min"
    doc.add_page_break()

    # Questions
    for sec in paper["sections"]:
        sh = doc.add_heading(f"{sec['display_name']} (Questions {sec['question_range'][0]}–{sec['question_range'][1]})", level=1)
        sh.runs[0].font.color.rgb = NAVY_RGB
        for q in [x for x in paper["questions"] if x["section"] == sec["id"]]:
            qp = doc.add_paragraph()
            r_num = qp.add_run(f"{q['question_number']}. ")
            r_num.bold = True
            r_num.font.color.rgb = NAVY_RGB
            r_stem = qp.add_run(q["question_text"])
            r_stem.bold = True
            r_stem.font.color.rgb = INK_RGB

            if q.get("table_json"):
                tj = q["table_json"]
                dt = doc.add_table(rows=1, cols=len(tj["headers"]))
                dt.style = "Table Grid"
                for i, col in enumerate(tj["headers"]):
                    dt.rows[0].cells[i].text = str(col)
                for rdata in tj["rows"]:
                    rc = dt.add_row().cells
                    for i, val in enumerate(rdata):
                        rc[i].text = str(val)

            op = doc.add_paragraph(
                f"(1) {q['option_a']}    (2) {q['option_b']}    (3) {q['option_c']}    (4) {q['option_d']}"
            )
            op.paragraph_format.space_after = Pt(6)

    # Answer Key
    doc.add_page_break()
    doc.add_heading(f"Test {n}: Answer Key", level=1).runs[0].font.color.rgb = NAVY_RGB
    ak_tbl = doc.add_table(rows=1, cols=5)
    ak_tbl.style = "Table Grid"
    for i in range(5):
        ak_tbl.rows[0].cells[i].text = f"Q / Ans"
    for idx in range(0, len(paper["questions"]), 5):
        rc = ak_tbl.add_row().cells
        for c in range(5):
            if idx + c < len(paper["questions"]):
                q = paper["questions"][idx + c]
                rc[c].text = f"{q['question_number']}. ({ANS_TO_NUM[q['correct_answer']]})"

    # Explanations
    doc.add_page_break()
    doc.add_heading("Detailed Explanations", level=1).runs[0].font.color.rgb = NAVY_RGB
    for q in paper["questions"]:
        ans_num = ANS_TO_NUM[q["correct_answer"]]
        ans_val = q[OPT_KEYS[["A", "B", "C", "D"].index(q["correct_answer"])]]
        ep = doc.add_paragraph()
        r1 = ep.add_run(f"{q['question_number']}. ({ans_num}) {ans_val}\n")
        r1.bold = True
        r1.font.color.rgb = NAVY_RGB
        ep.add_run(q["detailed_explanation"] or "")
        if q.get("shortcut_method"):
            ep.add_run(f"\nTrick: {q['shortcut_method']}")
        if q.get("common_mistake"):
            ep.add_run(f"\nCommon mistake: {q['common_mistake']}")

    doc.save(str(out_path))


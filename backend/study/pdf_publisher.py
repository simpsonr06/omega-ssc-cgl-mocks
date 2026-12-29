"""OMEGA Editorial Spine PDF Publisher for Personalized Study Packages."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from engine.publishing.omega_publisher import OMEGA_THEMES, _fmt, _register_fonts

PAGE_W, PAGE_H = A4
MARGIN = 16 * mm
CONTENT_W = PAGE_W - 2 * MARGIN


def publish_study_package_pdf(pkg: dict[str, Any], out_path: Path, theme_key: str = "omega_forest_ochre") -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    f_reg, f_bold = _register_fonts()
    pal = OMEGA_THEMES[theme_key]

    st_eyebrow = ParagraphStyle("sp_eye", fontName=f_bold, fontSize=9, textColor=pal["accent"], spaceAfter=4)
    st_title = ParagraphStyle("sp_tit", fontName=f_bold, fontSize=18, leading=22, textColor=pal["primary"], spaceAfter=6)
    st_h2 = ParagraphStyle("sp_h2", fontName=f_bold, fontSize=12, leading=15, textColor=pal["primary"], spaceBefore=8, spaceAfter=4)
    st_body = ParagraphStyle("sp_body", fontName=f_reg, fontSize=9.2, leading=13, textColor=pal["ink"])
    st_bold = ParagraphStyle("sp_bold", fontName=f_bold, fontSize=9.2, leading=13, textColor=pal["ink"])
    st_mut = ParagraphStyle("sp_mut", fontName=f_reg, fontSize=8.0, leading=11, textColor=pal["slate"])

    doc = SimpleDocTemplate(str(out_path), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=MARGIN, bottomMargin=MARGIN)
    story: list[Any] = []

    # Editorial Spine Header Banner
    story.append(Paragraph(f"OMEGA SRI V3 · PERSONALIZED STUDY PACKAGE (v{pkg['version']})", st_eyebrow))
    story.append(Paragraph(f"{pkg['topic']} — Targeted Mastery Guide", st_title))

    diag_box = Table([[
        Paragraph(
            f"<b>Diagnosis:</b> {_fmt(pkg['diagnosis_label'])} (Confidence: {pkg['diagnosis_confidence']})<br/>"
            f"<b>Evidence:</b> {_fmt(pkg['diagnosis_evidence'])}<br/>"
            f"<b>Overview:</b> {_fmt(pkg['topic_overview'])}",
            st_body,
        )
    ]], colWidths=[CONTENT_W])
    diag_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), pal["tint"]),
        ("LINEBEFORE", (0, 0), (0, -1), 3.5, pal["accent"]),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.extend([diag_box, Spacer(1, 8)])

    # Concepts, Shortcuts & Common Mistakes
    story.append(Paragraph("KEY CONCEPTS, SHORTCUTS &amp; COMMON MISTAKES", st_h2))
    for c in pkg.get("important_concepts", []):
        story.append(Paragraph(f"• {_fmt(c)}", st_body))
    story.append(Spacer(1, 4))
    for s in pkg.get("shortcuts", []):
        story.append(Paragraph(f"<b>Shortcut:</b> {_fmt(s)}", st_body))
    for m in pkg.get("common_mistakes", []):
        story.append(Paragraph(f"<b>Watch out:</b> {_fmt(m)}", st_body))

    # Solved Examples with Provenance (hide if neither verified nor curated examples exist)
    solved_ex = pkg.get("solved_examples") or []
    curated_ex = pkg.get("curated_examples") or []
    if solved_ex:
        story.append(Paragraph("VERIFIED SOLVED EXAMPLES", st_h2))
        for i, ex in enumerate(solved_ex, 1):
            story.append(Paragraph(f"<b>Example {i}</b> [{_fmt(ex['provenance'])}] ({ex['difficulty']})", st_mut))
            story.append(Paragraph(_fmt(ex["question_text"]), st_bold))
            opts = ex["options"]
            story.append(Paragraph(f"A. {_fmt(opts['A'])} &nbsp;&nbsp; B. {_fmt(opts['B'])} &nbsp;&nbsp; C. {_fmt(opts['C'])} &nbsp;&nbsp; D. {_fmt(opts['D'])}", st_body))
            story.append(Paragraph(f"<b>Ans: ({ex['correct_answer']})</b> — {_fmt(ex['detailed_explanation'])}", st_body))
            story.append(Spacer(1, 6))
    elif curated_ex:
        story.append(Paragraph("CURATED LESSON WORKED EXAMPLES", st_h2))
        for i, ex_text in enumerate(curated_ex, 1):
            story.append(Paragraph(f"<b>Example {i}</b> [Curated Curriculum Example — Practice Reference, Not a Bank PYQ]", st_mut))
            story.append(Paragraph(_fmt(ex_text), st_body))
            story.append(Spacer(1, 5))

    # Practice Questions (Easy / Moderate / Difficult) — only render if practice items exist
    all_practice: list[dict[str, Any]] = []
    for tier_lbl, key in [("Level 1 — Easy", "easy"), ("Level 2 — Moderate", "moderate"), ("Level 3 — Difficult", "difficult")]:
        for pq in pkg.get("practice_questions", {}).get(key, []):
            all_practice.append(pq)
    if all_practice:
        story.append(PageBreak())
        story.append(Paragraph("TIERED PRACTICE QUESTIONS", st_h2))
        for tier_lbl, key in [("Level 1 — Easy", "easy"), ("Level 2 — Moderate", "moderate"), ("Level 3 — Difficult", "difficult")]:
            items = pkg.get("practice_questions", {}).get(key, [])
            if not items:
                continue
            story.append(Paragraph(tier_lbl, st_bold))
            for pq in items:
                story.append(Paragraph(f"<b>Q.{pq['pno']}</b> [{_fmt(pq['provenance'])}]: {_fmt(pq['question_text'])}", st_bold))
                o = pq["options"]
                story.append(Paragraph(f"A. {_fmt(o['A'])} &nbsp;&nbsp; B. {_fmt(o['B'])} &nbsp;&nbsp; C. {_fmt(o['C'])} &nbsp;&nbsp; D. {_fmt(o['D'])}", st_body))
                story.append(Spacer(1, 4))

        # Answer Key & Detailed Solutions
        story.append(Paragraph("ANSWER KEY &amp; DETAILED SOLUTIONS", st_h2))
        for pq in all_practice:
            story.append(Paragraph(f"<b>Q.{pq['pno']} — Ans: ({pq['correct_answer']})</b>: {_fmt(pq['detailed_explanation'])}", st_body))
            story.append(Spacer(1, 3))

    # Revision Checklist
    story.append(Paragraph("REVISION CHECKLIST", st_h2))
    for chk in pkg.get("revision_checklist", []):
        story.append(Paragraph(f"[ ] {_fmt(chk)}", st_body))

    doc.build(story)
    return out_path


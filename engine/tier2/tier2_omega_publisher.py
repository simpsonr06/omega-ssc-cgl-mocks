"""OMEGA Publisher for SSC CGL Tier-II (Paper-I, 150 Qs, +3 / -1, Merit 390 + Qualifying 60)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ENGINE_ROOT = Path(__file__).resolve().parents[2]
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from engine.publishing.omega_publisher import OMEGA_THEMES, _fmt, _register_fonts

PAGE_W, PAGE_H = A4
MARGIN_L = 16 * mm
MARGIN_R = 16 * mm
MARGIN_T = 18 * mm
MARGIN_B = 16 * mm
CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R

MODULE_META = [
    ("mathematical_abilities", "SECTION I · MODULE I: MATHEMATICAL ABILITIES", "Mathematical Abilities", "30 Qs · 90 Marks · 30 Min"),
    ("reasoning", "SECTION I · MODULE II: REASONING & GENERAL INTELLIGENCE", "Reasoning & GI", "30 Qs · 90 Marks · 30 Min"),
    ("english", "SECTION II · MODULE I: ENGLISH LANGUAGE & COMPREHENSION", "English Comprehension", "45 Qs · 135 Marks · 40 Min"),
    ("general_awareness", "SECTION II · MODULE II: GENERAL AWARENESS", "General Awareness", "25 Qs · 75 Marks · 20 Min"),
    ("computer_knowledge", "SECTION III · COMPUTER KNOWLEDGE (QUALIFYING)", "Computer Knowledge", "20 Qs · 60 Marks · 15 Min"),
]


class _HeaderMarker(Flowable):
    def __init__(self, label: str):
        super().__init__()
        self.label = label
        self.width = 0
        self.height = 0

    def draw(self) -> None:
        pass


class _Tier2DocTemplate(BaseDocTemplate):
    def __init__(self, filename: str, pal: dict[str, Any], mock_num: int, f_reg: str, f_bold: str, **kwargs: Any):
        super().__init__(filename, **kwargs)
        self.pal = pal
        self.mock_num = mock_num
        self.f_reg = f_reg
        self.f_bold = f_bold
        self.current_header = "INSTRUCTIONS & SCHEME"

    def afterFlowable(self, flowable: Flowable) -> None:
        if isinstance(flowable, _HeaderMarker):
            self.current_header = flowable.label


def _draw_cover_bg(canvas: Any, doc: _Tier2DocTemplate) -> None:
    canvas.saveState()
    canvas.setFillColor(doc.pal["primary"])
    canvas.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
    canvas.setFillColor(doc.pal["accent"])
    canvas.rect(0, PAGE_H - 6 * mm, PAGE_W, 6 * mm, stroke=0, fill=1)
    canvas.restoreState()


def _draw_interior_chrome(canvas: Any, doc: _Tier2DocTemplate) -> None:
    canvas.saveState()
    pri = doc.pal["primary"]
    acc = doc.pal["accent"]
    slate = doc.pal["slate"]
    div = doc.pal["divider"]

    # Top running header
    y_hdr = PAGE_H - 12 * mm
    canvas.setFont(doc.f_bold, 7.8)
    canvas.setFillColor(pri)
    canvas.drawString(MARGIN_L, y_hdr, doc.current_header)
    canvas.setFont(doc.f_bold, 7.8)
    canvas.setFillColor(acc)
    canvas.drawRightString(PAGE_W - MARGIN_R, y_hdr, f"OMEGA SSC CGL TIER-II  ·  MOCK {doc.mock_num:02d}")
    canvas.setStrokeColor(div)
    canvas.setLineWidth(0.6)
    canvas.line(MARGIN_L, y_hdr - 3, PAGE_W - MARGIN_R, y_hdr - 3)

    # Bottom footer
    y_ftr = 10 * mm
    canvas.setStrokeColor(div)
    canvas.line(MARGIN_L, y_ftr + 9, PAGE_W - MARGIN_R, y_ftr + 9)
    canvas.setFont(doc.f_reg, 7.5)
    canvas.setFillColor(slate)
    canvas.drawString(MARGIN_L, y_ftr, "SSC CGL Tier-II (Paper-I) · +3 / -1 Marking · Practice Material")
    canvas.setFont(doc.f_bold, 7.8)
    canvas.setFillColor(pri)
    canvas.drawRightString(PAGE_W - MARGIN_R, y_ftr, f"Page {doc.page}")
    canvas.restoreState()


class _Tier2CoverGraphic(Flowable):
    """5-module dot-matrix + 4-stat summary bar on OMEGA dark cover."""

    def __init__(self, width: float, pal: dict[str, Any], f_reg: str, f_bold: str):
        super().__init__()
        self.width = width
        self.height = 108 * mm
        self.pal = pal
        self.f_reg = f_reg
        self.f_bold = f_bold

    def draw(self) -> None:
        c = self.canv
        c.saveState()
        accent = self.pal["accent"]
        soft = colors.HexColor("#DCE5E1")
        dim = colors.HexColor("#5E746C")

        mods = [
            ("MATHS", 30, 6),
            ("REASONING", 30, 6),
            ("ENGLISH", 45, 9),
            ("GA", 25, 5),
            ("COMPUTER", 20, 4),
        ]
        x_cur = 0.0
        gap_x = 8 * mm
        dot_step = 4.2 * mm
        y_top = self.height - 14 * mm

        for label, cnt, cols in mods:
            c.setFont(self.f_bold, 7.5)
            c.setFillColor(accent)
            c.drawString(x_cur, y_top + 6 * mm, f"{label} ({cnt})")
            for idx in range(cnt):
                r = idx // cols
                col = idx % cols
                cx = x_cur + col * dot_step + 1.5 * mm
                cy = y_top - r * dot_step
                c.setFillColor(accent if (idx % 5 == 0) else soft)
                c.circle(cx, cy, 1.35 * mm, stroke=0, fill=1)
            x_cur += cols * dot_step + gap_x

        bar_y = 6 * mm
        bar_h = 22 * mm
        c.setFillColor(colors.Color(1, 1, 1, alpha=0.07))
        c.setStrokeColor(dim)
        c.setLineWidth(0.6)
        c.roundRect(0, bar_y, self.width, bar_h, 3 * mm, stroke=1, fill=1)

        stats = [
            ("150", "QUESTIONS"),
            ("450 (390+60)", "TOTAL MARKS"),
            ("135 MIN + DEST", "PAPER-I + II"),
            ("+3 / -1", "MARKING SCHEME"),
        ]
        col_w = self.width / 4.0
        for i, (val, lbl) in enumerate(stats):
            cx = i * col_w + col_w / 2.0
            c.setFont(self.f_bold, 11.5)
            c.setFillColor(colors.white)
            c.drawCentredString(cx, bar_y + 11.5 * mm, val)
            c.setFont(self.f_reg, 7)
            c.setFillColor(accent)
            c.drawCentredString(cx, bar_y + 4.5 * mm, lbl)
            if i > 0:
                c.setStrokeColor(dim)
                c.line(i * col_w, bar_y + 4 * mm, i * col_w, bar_y + bar_h - 4 * mm)
        c.restoreState()


class _QuestionBadge(Flowable):
    def __init__(self, qno: int, pal: dict[str, Any], f_bold: str):
        super().__init__()
        self.qno = qno
        self.pal = pal
        self.f_bold = f_bold
        self.width = 24
        self.height = 16

    def draw(self) -> None:
        c = self.canv
        c.saveState()
        c.setFillColor(self.pal["primary"])
        c.roundRect(0, 1, 23, 14, 3, stroke=0, fill=1)
        c.setFont(self.f_bold, 8.2)
        c.setFillColor(colors.white)
        c.drawCentredString(11.5, 4.8, f"{self.qno:02d}")
        c.restoreState()


def _styles(pal: dict[str, Any], f_reg: str, f_bold: str) -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    pri = pal["primary"]
    acc = pal["accent"]
    txt = pal["ink"]
    mut = pal["slate"]
    return {
        "cover_eyebrow": ParagraphStyle("t2_ce", parent=base["Normal"], fontName=f_bold, fontSize=10, textColor=acc, spaceAfter=6),
        "cover_title": ParagraphStyle("t2_ct", parent=base["Normal"], fontName=f_bold, fontSize=36, leading=40, textColor=colors.white, spaceAfter=6),
        "cover_sub": ParagraphStyle("t2_cs", parent=base["Normal"], fontName=f_bold, fontSize=15, leading=20, textColor=acc, spaceAfter=14),
        "cover_disc": ParagraphStyle("t2_cd", parent=base["Normal"], fontName=f_reg, fontSize=8.5, leading=12, textColor=colors.HexColor("#B8C7C0")),
        "h1": ParagraphStyle("t2_h1", parent=base["Normal"], fontName=f_bold, fontSize=13, leading=17, textColor=pri, spaceBefore=4, spaceAfter=6),
        "h2": ParagraphStyle("t2_h2", parent=base["Normal"], fontName=f_bold, fontSize=10.5, leading=14, textColor=pri, spaceBefore=6, spaceAfter=4),
        "body": ParagraphStyle("t2_body", parent=base["Normal"], fontName=f_reg, fontSize=9.2, leading=13, textColor=txt),
        "passage": ParagraphStyle("t2_pass", parent=base["Normal"], fontName=f_reg, fontSize=8.9, leading=12.6, textColor=txt),
        "q_stem": ParagraphStyle("t2_qs", parent=base["Normal"], fontName=f_bold, fontSize=9.2, leading=12.8, textColor=txt),
        "opt": ParagraphStyle("t2_opt", parent=base["Normal"], fontName=f_reg, fontSize=8.9, leading=12.0, textColor=txt),
        "exp": ParagraphStyle("t2_exp", parent=base["Normal"], fontName=f_reg, fontSize=8.5, leading=11.6, textColor=txt),
        "muted": ParagraphStyle("t2_mut", parent=base["Normal"], fontName=f_reg, fontSize=8.2, leading=11, textColor=mut),
    }


def _render_question_block(q: dict[str, Any], st: dict[str, ParagraphStyle], pal: dict[str, Any], f_bold: str) -> KeepTogether:
    qno = q["qno"]
    badge = _QuestionBadge(qno, pal, f_bold)
    stem_p = Paragraph(_fmt(q["question_text"]), st["q_stem"])
    hdr = Table([[badge, stem_p]], colWidths=[28, CONTENT_W - 28])
    hdr.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))

    opts = [q["option_a"], q["option_b"], q["option_c"], q["option_d"]]
    max_opt = max(len(o) for o in opts)
    lbls = ["A", "B", "C", "D"]
    opt_ps = [Paragraph(f"<b>{lbls[i]}.</b> {_fmt(opts[i])}", st["opt"]) for i in range(4)]

    if max_opt <= 38:
        opt_tbl = Table([[opt_ps[0], opt_ps[1]], [opt_ps[2], opt_ps[3]]], colWidths=[(CONTENT_W - 28) / 2.0] * 2)
    else:
        opt_tbl = Table([[p] for p in opt_ps], colWidths=[CONTENT_W - 28])

    opt_tbl.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))

    outer = Table([[hdr], [opt_tbl]], colWidths=[CONTENT_W])
    outer.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return KeepTogether([outer, Spacer(1, 3)])


def _build_answer_key_story(paper: dict[str, Any], st: dict[str, ParagraphStyle], pal: dict[str, Any], f_bold: str) -> list[Any]:
    story: list[Any] = []
    pri = pal["primary"]
    tint = pal["tint"]

    banner = Table([[Paragraph(f"<font color='#FFFFFF'><b>STOP — ANSWER KEY · {paper['mock_id'].replace('_', ' ')}</b></font>", st["body"])]], colWidths=[CONTENT_W])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), pri),
        ("LINEBEFORE", (0, 0), (0, -1), 4, pal["accent"]),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([banner, Spacer(1, 8)])

    qs = paper["questions"]
    by_mod: dict[str, list[dict[str, Any]]] = {m[0]: [] for m in MODULE_META}
    for q in qs:
        by_mod[q["module"]].append(q)

    for mod_key, _, short_title, meta_str in MODULE_META:
        story.append(Paragraph(f"{short_title} ({meta_str})", st["h2"]))
        mqs = by_mod[mod_key]
        rows = []
        cols = 10
        for r_start in range(0, len(mqs), cols):
            chunk = mqs[r_start:r_start + cols]
            row = [f"{q['qno']}. {q['correct_answer']}" for q in chunk]
            while len(row) < cols:
                row.append("")
            rows.append(row)
        t = Table(rows, colWidths=[CONTENT_W / cols] * cols)
        t.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), f_bold),
            ("FONTSIZE", (0, 0), (-1, -1), 8.2),
            ("TEXTCOLOR", (0, 0), (-1, -1), pal["ink"]),
            ("BACKGROUND", (0, 0), (-1, -1), tint),
            ("GRID", (0, 0), (-1, -1), 0.4, pal["border"]),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.extend([t, Spacer(1, 6)])

    story.append(Paragraph(
        "<b>Scoring Formula:</b> Total Merit Score = (Merit Correct x 3) - (Merit Wrong x 1) out of 390 (Sections I &amp; II). "
        "Computer Knowledge (Section III, 20 Qs) is Qualifying out of 60 marks (+3 / -1).",
        st["muted"],
    ))
    return story


def publish_tier2_omega(paper: dict[str, Any], theme_key: str, out_root: Path) -> dict[str, Path]:
    f_reg, f_bold = _register_fonts()
    pal = OMEGA_THEMES[theme_key]
    st = _styles(pal, f_reg, f_bold)
    mock_num = paper["mock_number"]

    for sub in ("mock_papers", "answer_keys", "audit_reports"):
        (out_root / sub).mkdir(parents=True, exist_ok=True)

    pdf_path = out_root / "mock_papers" / f"OMEGA_TIER2_MOCK_TEST_{mock_num:02d}.pdf"
    ak_path = out_root / "answer_keys" / f"OMEGA_TIER2_MOCK_TEST_{mock_num:02d}_ANSWER_KEY.pdf"
    json_path = out_root / "mock_papers" / f"OMEGA_TIER2_MOCK_TEST_{mock_num:02d}.json"
    val_path = out_root / "audit_reports" / f"OMEGA_TIER2_MOCK_TEST_{mock_num:02d}_VALIDATION.json"

    json_path.write_text(json.dumps(paper, indent=2, ensure_ascii=False), encoding="utf-8")
    val_path.write_text(json.dumps(paper["validation_report"], indent=2, ensure_ascii=False), encoding="utf-8")

    doc = _Tier2DocTemplate(
        str(pdf_path),
        pal=pal,
        mock_num=mock_num,
        f_reg=f_reg,
        f_bold=f_bold,
        pagesize=A4,
        leftMargin=MARGIN_L,
        rightMargin=MARGIN_R,
        topMargin=MARGIN_T,
        bottomMargin=MARGIN_B,
    )
    frame_cover = Frame(MARGIN_L, MARGIN_B, CONTENT_W, PAGE_H - MARGIN_T - MARGIN_B, id="cover_f")
    frame_body = Frame(MARGIN_L, MARGIN_B, CONTENT_W, PAGE_H - MARGIN_T - MARGIN_B, id="body_f")
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[frame_cover], onPage=_draw_cover_bg),
        PageTemplate(id="interior", frames=[frame_body], onPage=_draw_interior_chrome),
    ])

    story: list[Any] = []

    # Cover Page
    story.append(Spacer(1, 20 * mm))
    story.append(Paragraph("OMEGA  ·  TIER-II ENGLISH EDITION", st["cover_eyebrow"]))
    story.append(Paragraph("SSC CGL", st["cover_title"]))
    story.append(Paragraph(f"TIER-II (PAPER-I)  ·  MOCK TEST {mock_num:02d}", st["cover_sub"]))
    story.append(Spacer(1, 10 * mm))
    story.append(_Tier2CoverGraphic(CONTENT_W, pal, f_reg, f_bold))
    story.append(Spacer(1, 18 * mm))
    story.append(Paragraph(
        "Practice examination booklet strictly aligned to the 2026 SSC CGL Tier-II Paper-I scheme "
        "(150 MCQs · 450 Marks = 390 Merit + 60 Qualifying · +3 / -1 marking). "
        "Zero Tier-I question overlap; independently validated.",
        st["cover_disc"],
    ))
    story.append(NextPageTemplate("interior"))
    story.append(_HeaderMarker("INSTRUCTIONS & SCHEME"))
    story.append(PageBreak())

    # Page 2: Instructions & Scheme
    story.append(Paragraph("EXAMINATION STRUCTURE & CANDIDATE INSTRUCTIONS", st["h1"]))
    scheme_rows = [
        ["Session", "Section / Module", "Questions", "Max Marks", "Duration", "Nature"],
        ["Session I", "Sec I · Mod I: Mathematical Abilities", "30", "90", "30 Min", "Merit"],
        ["Session I", "Sec I · Mod II: Reasoning & GI", "30", "90", "30 Min", "Merit"],
        ["Session I", "Sec II · Mod I: English Language & Comp.", "45", "135", "40 Min", "Merit"],
        ["Session I", "Sec II · Mod II: General Awareness", "25", "75", "20 Min", "Merit"],
        ["Session I", "Sec III · Mod I: Computer Knowledge", "20", "60", "15 Min", "Qualifying"],
        ["Session II", "Sec III · Mod II: Data Entry Speed Test (DEST)", "1 Task", "—", "15 Min", "Qualifying"],
    ]
    stbl = Table(scheme_rows, colWidths=[22 * mm, 66 * mm, 22 * mm, 22 * mm, 22 * mm, 24 * mm])
    stbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), pal["primary"]),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), f_bold),
        ("FONTNAME", (0, 1), (-1, -1), f_reg),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("GRID", (0, 0), (-1, -1), 0.4, pal["border"]),
        ("ALIGN", (2, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.extend([stbl, Spacer(1, 8)])
    story.append(Paragraph(
        "<b>Marking Scheme:</b> Each correct answer awards <b>+3 marks</b>; each incorrect answer deducts <b>1 mark (-1)</b> "
        "across all 150 MCQs in Paper-I. Unanswered questions carry 0 marks. Merit is determined out of <b>390 marks</b> "
        "(Sections I &amp; II). Section III Computer Knowledge (60 marks) and Session II DEST (15 minutes) are qualifying in nature.",
        st["body"],
    ))

    # Modules
    by_mod: dict[str, list[dict[str, Any]]] = {m[0]: [] for m in MODULE_META}
    for q in paper["questions"]:
        by_mod[q["module"]].append(q)

    tint = pal["tint"]
    acc = pal["accent"]
    for mod_key, header_lbl, short_title, meta_str in MODULE_META:
        story.append(_HeaderMarker(header_lbl))
        story.append(PageBreak())
        story.append(Paragraph(f"{short_title} <font size='9' color='#5A6B66'>({meta_str})</font>", st["h1"]))

        rendered_groups: set[str] = set()
        mqs = by_mod[mod_key]
        for q in mqs:
            gid = q.get("group_id")
            if gid and gid not in rendered_groups and q.get("passage_text"):
                rendered_groups.add(gid)
                group_qnos = [x["qno"] for x in mqs if x.get("group_id") == gid]
                q_range = f"Q.{min(group_qnos)}–Q.{max(group_qnos)}" if len(group_qnos) > 1 else f"Q.{q['qno']}"
                g_lbl = "CLOZE TEST PASSAGE" if q.get("group_type") == "cloze_test" else "READING COMPREHENSION PASSAGE"
                p_html = f"<b>{g_lbl} ({q_range}):</b><br/>{_fmt(q['passage_text'])}"
                p_box = Table([[Paragraph(p_html, st["passage"])]], colWidths=[CONTENT_W])
                p_box.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), tint),
                    ("LINEBEFORE", (0, 0), (0, -1), 3, acc),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]))
                story.extend([p_box, Spacer(1, 6)])
            story.append(_render_question_block(q, st, pal, f_bold))

    # Answer Key Page
    story.append(_HeaderMarker("ANSWER KEY"))
    story.append(PageBreak())
    story.extend(_build_answer_key_story(paper, st, pal, f_bold))

    # Candidate Scorecard Page
    story.append(_HeaderMarker("CANDIDATE SCORECARD"))
    story.append(PageBreak())
    story.append(Paragraph("CANDIDATE SCORECARD (+3 / -1 MARKING)", st["h1"]))
    sc_rows = [
        ["Module", "Qs", "Right (+3)", "Wrong (-1)", "Blank", "Score"],
        ["Sec I · Mathematical Abilities", "30", "", "", "", "/ 90"],
        ["Sec I · Reasoning & GI", "30", "", "", "", "/ 90"],
        ["Sec II · English Language & Comp.", "45", "", "", "", "/ 135"],
        ["Sec II · General Awareness", "25", "", "", "", "/ 75"],
        ["MERIT SUBTOTAL (Sections I & II)", "130", "", "", "", "/ 390"],
        ["Sec III · Computer Knowledge (Qualifying)", "20", "", "", "", "/ 60"],
        ["GRAND TOTAL (Paper-I)", "150", "", "", "", "/ 450"],
    ]
    sc_tbl = Table(sc_rows, colWidths=[68 * mm, 16 * mm, 22 * mm, 22 * mm, 20 * mm, 30 * mm])
    sc_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), pal["primary"]),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), f_bold),
        ("FONTNAME", (0, 1), (-1, -1), f_reg),
        ("BACKGROUND", (0, 5), (-1, 5), tint),
        ("FONTNAME", (0, 5), (-1, 5), f_bold),
        ("BACKGROUND", (0, 7), (-1, 7), tint),
        ("FONTNAME", (0, 7), (-1, 7), f_bold),
        ("FONTSIZE", (0, 0), (-1, -1), 8.6),
        ("GRID", (0, 0), (-1, -1), 0.5, pal["border"]),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([sc_tbl, Spacer(1, 10)])
    story.append(Paragraph(
        "<b>Note:</b> Final merit is prepared strictly on Sections I &amp; II (out of 390 marks). "
        "Section III Computer Knowledge (20 Qs, 60 marks) and Session II DEST (15 min) are qualifying.",
        st["body"],
    ))

    # Detailed Explanations
    for mod_key, _, short_title, _ in MODULE_META:
        story.append(_HeaderMarker(f"EXPLANATIONS · {short_title.upper()}"))
        story.append(PageBreak())
        story.append(Paragraph(f"DETAILED EXPLANATIONS — {short_title.upper()}", st["h1"]))
        for q in by_mod[mod_key]:
            ans_l = q["correct_answer"]
            ans_txt = q[f"option_{ans_l.lower()}"]
            exp_txt = _fmt(q.get("detailed_explanation") or "")
            blk = Paragraph(
                f"<b>Q.{q['qno']:02d}</b> [{escape(q.get('topic') or 'General')}] — "
                f"<b>Ans: ({ans_l}) {_fmt(ans_txt)}</b><br/>{exp_txt}",
                st["exp"],
            )
            story.extend([blk, Spacer(1, 4)])

    doc.build(story)

    ak_doc = SimpleDocTemplate(str(ak_path), pagesize=A4, leftMargin=MARGIN_L, rightMargin=MARGIN_R, topMargin=MARGIN_T, bottomMargin=MARGIN_B)
    ak_doc.build(_build_answer_key_story(paper, st, pal, f_bold))

    return {"pdf": pdf_path, "answer_key_pdf": ak_path, "json": json_path, "validation": val_path}


if __name__ == "__main__":
    from engine.tier2.tier2_db import Tier2DB
    from engine.tier2.tier2_generator import generate_tier2_mock

    for mock_num, seed in [(1, 202801), (2, 202802)]:
        paper = generate_tier2_mock(mock_number=mock_num, seed=seed)
        assert paper["validation_report"]["passed"], f"Mock {mock_num} validation failed: {paper['validation_report']}"
        db = Tier2DB(ENGINE_ROOT / "data" / "tier2_question_bank.db")
        db.record_mock_paper(paper)
        db.close()

        for tkey, sub in [("omega_forest_ochre", "forest_ochre"), ("omega_navy_bronze", "navy_bronze")]:
            out_dir = ENGINE_ROOT / "output" / "omega_tier2" / sub
            res = publish_tier2_omega(paper, tkey, out_dir)
            print(f"Mock {mock_num:02d} ({sub}):", res["pdf"].name, paper["validation_report"]["module_counts"])

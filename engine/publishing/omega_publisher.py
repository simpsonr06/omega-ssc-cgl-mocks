"""OMEGA Series PDF Publisher supporting omega_forest_ochre and omega_navy_bronze themes."""
from __future__ import annotations

from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import matplotlib
from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

OMEGA_THEMES: dict[str, dict[str, Any]] = {
    "omega_forest_ochre": {
        "primary": colors.HexColor("#16382B"),
        "accent": colors.HexColor("#B37D3B"),
        "ink": colors.HexColor("#1E2220"),
        "slate": colors.HexColor("#5A6B66"),
        "tint": colors.HexColor("#F2F6F4"),
        "border": colors.HexColor("#C4CCDA"),
        "divider": colors.HexColor("#E4E6EB"),
    },
    "omega_navy_bronze": {
        "primary": colors.HexColor("#0F233A"),
        "accent": colors.HexColor("#A67C52"),
        "ink": colors.HexColor("#22252A"),
        "slate": colors.HexColor("#626974"),
        "tint": colors.HexColor("#F4F6F9"),
        "border": colors.HexColor("#C4CCDA"),
        "divider": colors.HexColor("#E4E6EB"),
    },
}

WHITE = colors.white
OPT_KEYS = ["option_a", "option_b", "option_c", "option_d"]
ANS_LETTERS = ["A", "B", "C", "D"]
_FONTS_REGISTERED = False


def _register_fonts() -> tuple[str, str]:
    global _FONTS_REGISTERED
    ttf_dir = Path(matplotlib.__file__).parent / "mpl-data" / "fonts" / "ttf"
    reg_path = ttf_dir / "DejaVuSans.ttf"
    bold_path = ttf_dir / "DejaVuSans-Bold.ttf"
    if not _FONTS_REGISTERED and reg_path.exists() and bold_path.exists():
        pdfmetrics.registerFont(TTFont("BodyFont", str(reg_path)))
        pdfmetrics.registerFont(TTFont("BodyFont-Bold", str(bold_path)))
        pdfmetrics.registerFont(TTFont("DejaVuSans", str(reg_path)))
        _FONTS_REGISTERED = True
    if _FONTS_REGISTERED:
        return "BodyFont", "BodyFont-Bold"
    return "Helvetica", "Helvetica-Bold"


def _fmt(text: str) -> str:
    safe = escape(text or "").replace("\n", "<br/>")
    if _FONTS_REGISTERED:
        safe = safe.replace("÷", '<font name="DejaVuSans">÷</font>')
    else:
        safe = safe.replace("÷", "/")
    return safe


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(_fmt(text), style)


def _draw_mirror_diagram(spec: dict[str, Any], pal: dict[str, Any]) -> Drawing:
    ink = pal["ink"]
    d = Drawing(360, 70)

    def draw_box(ox: float, oy: float, size: float, fig: dict[str, str], label: str | None = None) -> None:
        if label:
            d.add(String(ox - 16, oy + size / 2 - 3, label, fontName="BodyFont", fontSize=8.5, fillColor=ink))
        d.add(Rect(ox, oy, size, size, strokeColor=ink, strokeWidth=1.0, fillColor=WHITE))
        m = size * 0.22
        if fig["tri"] == "right":
            pts = [ox + m, oy + size - m, ox + size - m, oy + size * 0.62, ox + m, oy + size * 0.45]
        else:
            pts = [ox + size - m, oy + size - m, ox + m, oy + size * 0.62, ox + size - m, oy + size * 0.45]
        d.add(Polygon(pts, strokeColor=ink, strokeWidth=1.0, fillColor=None))
        cx = ox + (size * 0.72 if "right" in fig["dot"] else size * 0.28)
        cy = oy + (size * 0.75 if "top" in fig["dot"] else size * 0.25)
        d.add(Circle(cx, cy, 3.2, strokeColor=ink, fillColor=ink))

    draw_box(8, 11, 46, spec["prompt_fig"])
    d.add(Line(62, 7, 62, 62, strokeColor=ink, strokeWidth=1.1, strokeDashArray=[3, 3]))
    for idx, opt_fig in enumerate(spec["option_figs"]):
        draw_box(96 + idx * 66, 13, 42, opt_fig, label=f"{ANS_LETTERS[idx]}.")
    return d


def _draw_cube_net(spec: dict[str, Any], pal: dict[str, Any]) -> Drawing:
    ink = pal["ink"]
    faces = spec["faces"]
    s = 21
    d = Drawing(155, 70)
    coords = [
        (1 * s, 2 * s, faces[0]),
        (0 * s, 1 * s, faces[1]),
        (1 * s, 1 * s, faces[2]),
        (2 * s, 1 * s, faces[3]),
        (3 * s, 1 * s, faces[4]),
        (1 * s, 0 * s, faces[5]),
    ]
    for x, y, val in coords:
        d.add(Rect(10 + x, 4 + y, s, s, strokeColor=ink, strokeWidth=0.9, fillColor=WHITE))
        d.add(String(10 + x + s / 2 - 3, 4 + y + s / 2 - 3, str(val), fontName="BodyFont-Bold", fontSize=9.5, fillColor=ink))
    return d


def _draw_figure_series(spec: dict[str, Any], pal: dict[str, Any]) -> Drawing:
    import math
    ink, prim = pal["ink"], pal["primary"]
    d = Drawing(430, 106)

    def draw_cell(ox: float, oy: float, size: float, fig: dict[str, Any], label: str | None = None) -> None:
        if label:
            d.add(String(ox - 16, oy + size / 2 - 3, label, fontName="BodyFont", fontSize=8.5, fillColor=ink))
        d.add(Rect(ox, oy, size, size, strokeColor=ink, strokeWidth=0.9, fillColor=WHITE))
        cx, cy = ox + size / 2, oy + size / 2
        rad = math.radians(90 - fig["angle"])
        r_len = size * 0.30
        ex, ey = cx + r_len * math.cos(rad), cy + r_len * math.sin(rad)
        d.add(Line(cx, cy, ex, ey, strokeColor=prim, strokeWidth=1.5))
        d.add(Circle(ex, ey, 2.0, strokeColor=prim, fillColor=prim))
        for k in range(fig["dots"]):
            d.add(Circle(ox + 6 + (k % 4) * 7, oy + 6 + (k // 4) * 7, 1.8, strokeColor=ink, fillColor=ink))

    for idx, fr in enumerate(spec["frames"]):
        draw_cell(8 + idx * 52, 58, 42, fr)
    d.add(Rect(8 + 4 * 52, 58, 42, 42, strokeColor=ink, strokeWidth=0.9, strokeDashArray=[2, 2], fillColor=WHITE))
    d.add(String(8 + 4 * 52 + 17, 74, "?", fontName="BodyFont-Bold", fontSize=14, fillColor=prim))

    for idx, opt_f in enumerate(spec["option_figs"]):
        draw_cell(24 + idx * 72, 6, 42, opt_f, label=f"{ANS_LETTERS[idx]}.")
    return d


def _draw_venn_3set(spec: dict[str, Any], pal: dict[str, Any]) -> Drawing:
    prim, slate, ink = pal["primary"], pal["slate"], pal["ink"]
    d = Drawing(300, 146)
    labels = spec["labels"]
    reg = spec["regions"]
    for cx, cy, r, col in [(115, 86, 41, prim), (165, 86, 41, slate), (140, 47, 41, ink)]:
        d.add(Circle(cx, cy, r, strokeColor=col, strokeWidth=1.2, fillColor=None))
    d.add(String(18, 123, labels[0], fontName="BodyFont-Bold", fontSize=8.5, fillColor=prim))
    d.add(String(204, 123, labels[1], fontName="BodyFont-Bold", fontSize=8.5, fillColor=slate))
    d.add(String(124, 134, labels[2], fontName="BodyFont-Bold", fontSize=8.5, fillColor=ink))
    for x, y, val in [
        (96, 96, reg["a_only"]), (184, 96, reg["b_only"]), (140, 25, reg["c_only"]),
        (140, 98, reg["ab_only"]), (116, 59, reg["ac_only"]), (164, 59, reg["bc_only"]), (140, 72, reg["abc"]),
    ]:
        d.add(String(x - 4, y, str(val), fontName="BodyFont-Bold", fontSize=8.5, fillColor=ink))
    return d


def _draw_paper_folding(spec: dict[str, Any], pal: dict[str, Any]) -> Drawing:
    ink, prim, slate, border = pal["ink"], pal["primary"], pal["slate"], pal["border"]
    d = Drawing(420, 68)
    ox, oy, s = 8, 10, 46
    d.add(Rect(ox, oy, s, s, strokeColor=ink, strokeWidth=1.0, fillColor=WHITE))
    d.add(Line(ox + s / 2, oy, ox + s / 2, oy + s, strokeColor=slate, strokeWidth=0.6, strokeDashArray=[2, 2]))
    d.add(Line(ox, oy + s / 2, ox + s, oy + s / 2, strokeColor=slate, strokeWidth=0.6, strokeDashArray=[2, 2]))
    for px, py in spec["punches"]:
        d.add(Circle(ox + px * s / 100.0, oy + py * s / 100.0, 2.5, strokeColor=prim, fillColor=prim))

    for idx, pts in enumerate(spec["option_figs"]):
        bx = 84 + idx * 78
        d.add(String(bx - 16, oy + s / 2 - 3, f"{ANS_LETTERS[idx]}.", fontName="BodyFont", fontSize=8.5, fillColor=ink))
        d.add(Rect(bx, oy, s, s, strokeColor=ink, strokeWidth=0.9, fillColor=WHITE))
        d.add(Line(bx + s / 2, oy, bx + s / 2, oy + s, strokeColor=border, strokeWidth=0.5, strokeDashArray=[2, 2]))
        d.add(Line(bx, oy + s / 2, bx + s, oy + s / 2, strokeColor=border, strokeWidth=0.5, strokeDashArray=[2, 2]))
        for px, py in pts:
            d.add(Circle(bx + px * s / 100.0, oy + py * s / 100.0, 2.2, strokeColor=ink, fillColor=ink))
    return d


def _draw_triangle_counting(spec: dict[str, Any], pal: dict[str, Any]) -> Drawing:
    ink = pal["ink"]
    cevians, levels = spec["cevians"], spec["levels"]
    d = Drawing(180, 94)
    ax, ay, bx, by, cx, cy = 90, 86, 18, 10, 162, 10
    d.add(Polygon([ax, ay, bx, by, cx, cy], strokeColor=ink, strokeWidth=1.2, fillColor=None))
    n = cevians + 1
    for i in range(1, n):
        t = i / n
        d.add(Line(ax, ay, bx + t * (cx - bx), by, strokeColor=ink, strokeWidth=0.9))
    for lv in range(1, levels):
        t = lv / levels
        ly = by + t * (ay - by)
        d.add(Line(bx + t * (ax - bx), ly, cx + t * (ax - cx), ly, strokeColor=ink, strokeWidth=0.9))
    return d


def _draw_di_chart(spec: dict[str, Any], pal: dict[str, Any]) -> Drawing:
    prim, acc, ink, slate = pal["primary"], pal["accent"], pal["ink"], pal["slate"]
    d = Drawing(360, 122)
    cats = spec["categories"]
    s1, s2 = spec["series"][0]["values"], spec["series"][1]["values"]
    max_v = max(max(s1), max(s2), 1)
    ox, oy, w, h = 34, 22, 290, 80
    d.add(Line(ox, oy, ox, oy + h, strokeColor=ink, strokeWidth=0.9))
    d.add(Line(ox, oy, ox + w, oy, strokeColor=ink, strokeWidth=0.9))
    d.add(Rect(ox + 10, oy + h + 8, 8, 8, fillColor=prim, strokeColor=prim))
    d.add(String(ox + 22, oy + h + 9, spec["series"][0]["name"], fontName="BodyFont", fontSize=7.5, fillColor=ink))
    d.add(Rect(ox + 95, oy + h + 8, 8, 8, fillColor=acc, strokeColor=acc))
    d.add(String(ox + 107, oy + h + 9, spec["series"][1]["name"], fontName="BodyFont", fontSize=7.5, fillColor=ink))

    step = w / len(cats)
    if spec["kind"] == "di_bar":
        bw = step * 0.28
        for i, cat in enumerate(cats):
            x0 = ox + i * step + step * 0.18
            h1 = (s1[i] / max_v) * (h - 10)
            h2 = (s2[i] / max_v) * (h - 10)
            d.add(Rect(x0, oy, bw, h1, fillColor=prim, strokeColor=prim))
            d.add(String(x0, oy + h1 + 2, str(s1[i]), fontName="BodyFont", fontSize=6.5, fillColor=prim))
            d.add(Rect(x0 + bw + 2, oy, bw, h2, fillColor=acc, strokeColor=acc))
            d.add(String(x0 + bw + 2, oy + h2 + 2, str(s2[i]), fontName="BodyFont", fontSize=6.5, fillColor=ink))
            d.add(String(x0 + bw * 0.4, oy - 11, cat, fontName="BodyFont", fontSize=7.5, fillColor=ink))
    else:
        pts1, pts2 = [], []
        for i, cat in enumerate(cats):
            px = ox + i * step + step * 0.5
            py1 = oy + (s1[i] / max_v) * (h - 10)
            py2 = oy + (s2[i] / max_v) * (h - 10)
            pts1.append((px, py1))
            pts2.append((px, py2))
            d.add(Circle(px, py1, 2.5, fillColor=prim, strokeColor=prim))
            d.add(Circle(px, py2, 2.5, fillColor=acc, strokeColor=acc))
            # Always place the higher value above its dot and lower value below its dot to prevent collision
            dy1 = 5 if py1 >= py2 else -10
            dy2 = -10 if py1 >= py2 else 5
            d.add(String(px - 6, py1 + dy1, str(s1[i]), fontName="BodyFont", fontSize=6.5, fillColor=prim))
            d.add(String(px - 6, py2 + dy2, str(s2[i]), fontName="BodyFont", fontSize=6.5, fillColor=ink))
            d.add(String(px - 10, oy - 11, cat, fontName="BodyFont", fontSize=7.5, fillColor=ink))
        for i in range(len(pts1) - 1):
            d.add(Line(pts1[i][0], pts1[i][1], pts1[i+1][0], pts1[i+1][1], strokeColor=prim, strokeWidth=1.3))
            d.add(Line(pts2[i][0], pts2[i][1], pts2[i+1][0], pts2[i+1][1], strokeColor=slate, strokeWidth=1.3, strokeDashArray=[3, 2]))
    return d


def _section_banner(sec: dict[str, Any], f_reg: str, f_bold: str, width: float, pal: dict[str, Any]) -> Table:
    q_start, q_end = sec["question_range"]
    st_t = ParagraphStyle("om_st", fontName=f_bold, fontSize=14.5, leading=18, textColor=pal["primary"])
    st_sub = ParagraphStyle("om_sub", fontName=f_reg, fontSize=8.5, leading=11, textColor=pal["slate"])
    st_pill = ParagraphStyle("om_pill", fontName=f_bold, fontSize=7.8, leading=10, textColor=pal["ink"], alignment=1)

    left = [_p(sec["official_name"], st_t), _p(f"Questions {q_start} to {q_end}", st_sub)]
    pills = Table(
        [[_p("25 Questions", st_pill), _p("50 Marks", st_pill), _p(f"{sec['duration_minutes']} Min", st_pill)]],
        colWidths=[58, 48, 44],
    )
    pills.setStyle(TableStyle([
        ("BOX", (0, 0), (0, 0), 0.6, pal["border"]),
        ("BOX", (1, 0), (1, 0), 0.6, pal["border"]),
        ("BOX", (2, 0), (2, 0), 0.6, pal["border"]),
        ("BACKGROUND", (0, 0), (-1, -1), WHITE),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    banner = Table([[left, pills]], colWidths=[width - 160, 160])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), pal["tint"]),
        ("LINEBEFORE", (0, 0), (0, -1), 3.5, pal["accent"]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (0, -1), 10),
        ("RIGHTPADDING", (-1, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return banner


def _option_grid(q: dict[str, Any], st_opt: ParagraphStyle, content_w: float) -> Table:
    opts = [f"<b>{ANS_LETTERS[i]}.</b> {_fmt(q[k])}" for i, k in enumerate(OPT_KEYS)]
    tbl = Table(
        [
            [Paragraph(opts[0], st_opt), Paragraph(opts[1], st_opt)],
            [Paragraph(opts[2], st_opt), Paragraph(opts[3], st_opt)],
        ],
        colWidths=[content_w / 2, content_w / 2],
    )
    tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    return tbl


def _build_answer_key_flows(paper: dict[str, Any], f_reg: str, f_bold: str, width: float, pal: dict[str, Any]) -> list[Any]:
    flows: list[Any] = []
    st_stop = ParagraphStyle("stop_h", fontName=f_bold, fontSize=14, leading=18, textColor=WHITE)
    st_stop_sub = ParagraphStyle("stop_s", fontName=f_reg, fontSize=9.5, leading=13, textColor=WHITE)
    stop_box = Table([[ [_p("STOP", st_stop), _p("Finish all four sections before you read this page.", st_stop_sub)] ]], colWidths=[width])
    stop_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), pal["primary"]),
        ("LINEBEFORE", (0, 0), (0, -1), 4.0, pal["accent"]),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    flows.append(stop_box)
    flows.append(Spacer(1, 10))

    st_sec = ParagraphStyle("ak_s", fontName=f_bold, fontSize=11, leading=14, textColor=pal["primary"])
    st_cell = ParagraphStyle("ak_c", fontName=f_reg, fontSize=9, leading=12, textColor=pal["ink"])

    for sec in paper["sections"]:
        flows.append(_p(sec["official_name"], st_sec))
        flows.append(Spacer(1, 3))
        sec_qs = [q for q in paper["questions"] if q["section"] == sec["id"]]
        rows = []
        for r in range(5):
            row = []
            for c in range(5):
                idx = r * 5 + c
                if idx < len(sec_qs):
                    q = sec_qs[idx]
                    row.append(Paragraph(f"<b>{q['question_number']}.</b> {q['correct_answer']}", st_cell))
                else:
                    row.append("")
            rows.append(row)
        t = Table(rows, colWidths=[width / 5] * 5)
        t.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, pal["border"]),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ]))
        flows.append(t)
        flows.append(Spacer(1, 8))
    return flows


def _build_scorecard_flows(paper: dict[str, Any], f_reg: str, f_bold: str, width: float, pal: dict[str, Any]) -> list[Any]:
    st_h = ParagraphStyle("sc_h", fontName=f_bold, fontSize=16, leading=20, textColor=pal["primary"])
    st_b = ParagraphStyle("sc_b", fontName=f_reg, fontSize=9.5, leading=13, textColor=pal["slate"])
    flows: list[Any] = [
        _p("Candidate Scorecard", st_h),
        Spacer(1, 4),
        _p("Score = (Correct × 2.0) − (Wrong × 0.50). Unattempted questions carry 0 marks.", st_b),
        Spacer(1, 10),
    ]
    rows = [["Section", "Correct", "Wrong", "Blank", "Score / 50", "Time used"]]
    for sec in paper["sections"]:
        rows.append([sec["official_name"], "", "", "", "", ""])
    rows.append(["Total", "", "", "", "", ""])
    cw = [width * 0.34, width * 0.12, width * 0.12, width * 0.12, width * 0.15, width * 0.15]
    tbl = Table(rows, colWidths=cw)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), pal["tint"]),
        ("FONTNAME", (0, 0), (-1, 0), f_bold),
        ("FONTNAME", (0, -1), (-1, -1), f_bold),
        ("FONTNAME", (0, 1), (-1, -2), f_reg),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (-1, -1), pal["ink"]),
        ("GRID", (0, 0), (-1, -1), 0.6, pal["border"]),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    flows.append(tbl)
    return flows


class _HeaderMarker(Flowable):
    """Zero-height flowable that updates the active running header label at render time."""

    def __init__(self, state: dict[str, str], label: str):
        super().__init__()
        self.state = state
        self.label = label
        self.width = 0
        self.height = 0

    def draw(self) -> None:
        self.state["label"] = self.label


def publish_omega_pdf(
    paper: dict[str, Any],
    full_pdf_path: Path,
    ak_pdf_path: Path,
    theme: str = "omega_forest_ochre",
) -> None:
    pal = OMEGA_THEMES[theme]
    f_reg, f_bold = _register_fonts()
    page_w, page_h = A4
    margin_lr = 16 * mm
    printable_w = page_w - 2 * margin_lr
    n = paper["mock_number"]
    s_num = paper.get("series_number", 1)
    header_label = {"label": "BEFORE YOU START"}

    def draw_cover(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(pal["primary"])
        canvas.rect(0, 0, page_w, page_h, stroke=0, fill=1)

        # Top brand bar
        canvas.setFillColor(pal["accent"])
        canvas.setFont(f_bold, 10)
        canvas.drawString(margin_lr, page_h - 20 * mm, "O M E G A")
        canvas.setFillColor(WHITE)
        canvas.setFont(f_reg, 8.5)
        canvas.drawRightString(page_w - margin_lr, page_h - 20 * mm, "TIER-I · ENGLISH EDITION")
        canvas.setStrokeColor(pal["accent"])
        canvas.setLineWidth(0.7)
        canvas.line(margin_lr, page_h - 24 * mm, page_w - margin_lr, page_h - 24 * mm)

        # Hero title
        canvas.setFillColor(WHITE)
        canvas.setFont(f_bold, 72)
        canvas.drawString(margin_lr, page_h - 68 * mm, "SSC CGL")
        canvas.setFillColor(pal["accent"])
        canvas.setFont(f_bold, 26)
        canvas.drawString(margin_lr, page_h - 84 * mm, f"SERIES {s_num} · MOCK TEST {n:02d}")

        # 4 x (5x5) section dot-matrix
        sec_meta = [
            ("REASONING", "Q 1–25", pal["accent"]),
            ("GENERAL AWARENESS", "Q 26–50", WHITE),
            ("QUANT", "Q 51–75", pal["accent"]),
            ("ENGLISH", "Q 76–100", WHITE),
        ]
        block_w = printable_w / 4.0
        start_y = page_h - 115 * mm
        for s_idx, (s_title, s_range, dot_col) in enumerate(sec_meta):
            bx = margin_lr + s_idx * block_w
            canvas.setFillColor(dot_col)
            for dr in range(5):
                for dc in range(5):
                    canvas.circle(bx + dc * 6.5 * mm + 2 * mm, start_y - dr * 6.5 * mm, 1.5 * mm, stroke=0, fill=1)
            canvas.setFillColor(WHITE)
            canvas.setFont(f_bold, 7.2)
            canvas.drawString(bx, start_y - 36 * mm, s_title)
            canvas.setFont(f_reg, 7.2)
            canvas.drawString(bx, start_y - 41 * mm, s_range)

        # 4-stat summary bar
        bar_top = 68 * mm
        bar_bot = 42 * mm
        canvas.setStrokeColor(pal["accent"])
        canvas.setLineWidth(0.7)
        canvas.line(margin_lr, bar_top, page_w - margin_lr, bar_top)
        canvas.line(margin_lr, bar_bot, page_w - margin_lr, bar_bot)
        stats = [("100", "QUESTIONS"), ("200", "MARKS"), ("60", "MINUTES"), ("−0.50", "NEGATIVE")]
        col_w = printable_w / 4.0
        for i, (val, lbl) in enumerate(stats):
            cx = margin_lr + i * col_w + col_w / 2.0
            if i > 0:
                canvas.line(margin_lr + i * col_w, bar_bot + 4 * mm, margin_lr + i * col_w, bar_top - 4 * mm)
            canvas.setFillColor(WHITE)
            canvas.setFont(f_bold, 22)
            canvas.drawCentredString(cx, bar_bot + 13 * mm, val)
            canvas.setFillColor(pal["accent"])
            canvas.setFont(f_reg, 7.5)
            canvas.drawCentredString(cx, bar_bot + 6 * mm, lbl)

        # Disclaimer
        canvas.setFillColor(WHITE)
        canvas.setFont(f_reg, 8)
        canvas.drawString(margin_lr, 16 * mm, "Independent practice paper. Not an official Staff Selection Commission publication.")
        canvas.restoreState()

    def draw_interior(canvas, doc):
        canvas.saveState()
        # Running top header
        canvas.setFillColor(pal["primary"])
        canvas.setFont(f_bold, 8)
        canvas.drawString(margin_lr, page_h - 12 * mm, header_label["label"])
        canvas.setFillColor(pal["accent"])
        canvas.setFont(f_bold, 8)
        canvas.drawRightString(page_w - margin_lr, page_h - 12 * mm, f"OMEGA SSC CGL · SERIES {s_num}")
        canvas.setStrokeColor(pal["ink"])
        canvas.setLineWidth(0.6)
        canvas.line(margin_lr, page_h - 14.5 * mm, page_w - margin_lr, page_h - 14.5 * mm)

        # Running bottom footer
        canvas.setFillColor(pal["slate"])
        canvas.setFont(f_reg, 7.8)
        canvas.drawString(margin_lr, 10.5 * mm, "Practice material, not an SSC publication")
        canvas.setFillColor(pal["ink"])
        canvas.setFont(f_bold, 8.5)
        canvas.drawRightString(page_w - margin_lr, 10.5 * mm, str(doc.page))
        canvas.restoreState()

    full_pdf_path.parent.mkdir(parents=True, exist_ok=True)
    doc = BaseDocTemplate(
        str(full_pdf_path),
        pagesize=A4,
        leftMargin=margin_lr,
        rightMargin=margin_lr,
        topMargin=19 * mm,
        bottomMargin=16 * mm,
        title=f"OMEGA {paper['title']}",
    )
    doc.addPageTemplates([
        PageTemplate(id="Cover", frames=[Frame(margin_lr, 16 * mm, printable_w, page_h - 32 * mm, id="cf")], onPage=draw_cover),
        PageTemplate(id="Interior", frames=[Frame(margin_lr, 16 * mm, printable_w, page_h - 35 * mm, id="bf")], onPage=draw_interior),
    ])

    st_h1 = ParagraphStyle("om_h1", fontName=f_bold, fontSize=22, leading=26, textColor=pal["primary"])
    st_h2 = ParagraphStyle("om_h2", fontName=f_bold, fontSize=12, leading=16, textColor=pal["primary"])
    st_body = ParagraphStyle("om_b", fontName=f_reg, fontSize=9.5, leading=13.5, textColor=pal["ink"])
    st_badge = ParagraphStyle("om_bg", fontName=f_bold, fontSize=8.5, leading=11, textColor=WHITE, alignment=1)
    st_stem = ParagraphStyle("om_q", fontName=f_bold, fontSize=9.4, leading=13, textColor=pal["ink"])
    st_opt = ParagraphStyle("om_o", fontName=f_reg, fontSize=9.2, leading=12.6, textColor=pal["ink"])
    st_exp_h = ParagraphStyle("om_eh", fontName=f_bold, fontSize=9.5, leading=13, textColor=pal["primary"])
    st_exp_b = ParagraphStyle("om_eb", fontName=f_reg, fontSize=9.0, leading=12.6, textColor=pal["ink"])

    story: list[Any] = [NextPageTemplate("Interior"), PageBreak()]

    # Page 2: Before you start
    story.append(_p("Before you start", st_h1))
    story.append(Spacer(1, 4))
    bar = Table([[""]], colWidths=[34], rowHeights=[3])
    bar.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), pal["accent"])]))
    story.append(bar)
    story.append(Spacer(1, 8))

    pat_rows = [["Section", "Questions", "Marks", "Time"]]
    for sec in paper["exam_pattern"]["sections"]:
        pat_rows.append([sec["official_name"], str(sec["question_count"]), str(sec["marks"]), f"{sec['duration_minutes']} min"])
    pat_rows.append(["Total", "100", "200", "60 min"])
    pat_tbl = Table(pat_rows, colWidths=[printable_w * 0.48, printable_w * 0.17, printable_w * 0.17, printable_w * 0.18])
    pat_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), pal["tint"]),
        ("FONTNAME", (0, 0), (-1, 0), f_bold),
        ("FONTNAME", (0, 1), (-1, -2), f_reg),
        ("FONTNAME", (0, -1), (-1, -1), f_bold),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, pal["border"]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(pat_tbl)
    story.append(Spacer(1, 12))
    story.append(_p("Instructions", st_h2))
    story.append(Spacer(1, 4))
    story.append(_p(
        "1. Each correct answer earns 2 marks. Each wrong answer costs 0.50. A blank scores 0.\n"
        "2. Run a separate 15-minute timer for each section.\n"
        "3. Finish all four sections before turning to the answer key.\n"
        f"4. Mode: {paper['mode_name']} ({paper['mode']}) · Profile: {paper['difficulty_profile']} · Seed: {paper['seed']}",
        st_body,
    ))
    story.append(_HeaderMarker(header_label, paper["sections"][0]["display_name"].upper()))
    story.append(PageBreak())

    # Questions
    badge_w = 24
    content_w = printable_w - badge_w - 8

    for s_idx, sec in enumerate(paper["sections"]):
        story.append(_HeaderMarker(header_label, sec["display_name"].upper()))
        if s_idx > 0:
            story.append(Spacer(1, 6))
        story.append(_section_banner(sec, f_reg, f_bold, printable_w, pal))
        story.append(Spacer(1, 8))

        sec_qs = [q for q in paper["questions"] if q["section"] == sec["id"]]
        for q in sec_qs:
            if q.get("passage_text"):
                p_box = Table([[_p(q["passage_text"], st_opt)]], colWidths=[printable_w])
                p_box.setStyle(TableStyle([
                    ("BOX", (0, 0), (-1, -1), 0.8, pal["border"]),
                    ("BACKGROUND", (0, 0), (-1, -1), pal["tint"]),
                    ("LINEBEFORE", (0, 0), (0, -1), 3.0, pal["accent"]),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]))
                story.append(p_box)
                story.append(Spacer(1, 6))

            q_blocks: list[Any] = [_p(q["question_text"], st_stem)]
            if q.get("table_json"):
                tj = q["table_json"]
                dtbl = Table([tj["headers"]] + tj["rows"], colWidths=[content_w / len(tj["headers"])] * len(tj["headers"]))
                dtbl.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), pal["tint"]),
                    ("FONTNAME", (0, 0), (-1, 0), f_bold),
                    ("FONTNAME", (0, 1), (-1, -1), f_reg),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, pal["border"]),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]))
                q_blocks.append(Spacer(1, 4))
                q_blocks.append(dtbl)
            if q.get("diagram_spec"):
                ds = q["diagram_spec"]
                kind = ds.get("kind")
                q_blocks.append(Spacer(1, 4))
                if kind == "mirror_image":
                    q_blocks.append(_draw_mirror_diagram(ds, pal))
                elif kind == "cube_net":
                    q_blocks.append(_draw_cube_net(ds, pal))
                elif kind == "figure_series":
                    q_blocks.append(_draw_figure_series(ds, pal))
                elif kind == "venn_3set":
                    q_blocks.append(_draw_venn_3set(ds, pal))
                elif kind == "paper_folding":
                    q_blocks.append(_draw_paper_folding(ds, pal))
                elif kind == "triangle_counting":
                    q_blocks.append(_draw_triangle_counting(ds, pal))
                elif kind in ("di_bar", "di_line"):
                    q_blocks.append(_draw_di_chart(ds, pal))
            q_blocks.append(Spacer(1, 4))
            q_blocks.append(_option_grid(q, st_opt, content_w))

            badge_tbl = Table([[_p(f"{q['question_number']:02d}", st_badge)]], colWidths=[badge_w])
            badge_tbl.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), pal["primary"]),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
            ]))
            row_tbl = Table([[badge_tbl, "", q_blocks]], colWidths=[badge_w, 8, content_w])
            row_tbl.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, pal["divider"]),
            ]))
            story.append(KeepTogether(row_tbl))

    # Answer Key Page
    story.append(_HeaderMarker(header_label, "ANSWER KEY"))
    story.append(PageBreak())
    story.extend(_build_answer_key_flows(paper, f_reg, f_bold, printable_w, pal))

    # Separate Candidate Scorecard Page
    story.append(_HeaderMarker(header_label, "CANDIDATE SCORECARD"))
    story.append(PageBreak())
    story.extend(_build_scorecard_flows(paper, f_reg, f_bold, printable_w, pal))

    # Detailed Explanations
    story.append(_HeaderMarker(header_label, f"EXPLANATIONS · {paper['sections'][0]['display_name'].upper()}"))
    story.append(PageBreak())
    for sec in paper["sections"]:
        story.append(_HeaderMarker(header_label, f"EXPLANATIONS · {sec['display_name'].upper()}"))
        for q in [x for x in paper["questions"] if x["section"] == sec["id"]]:
            ans_val = q[OPT_KEYS[ANS_LETTERS.index(q["correct_answer"])]]
            hdr_bar = Table([[Paragraph(f"<b>{q['question_number']:02d} &nbsp; Answer: {q['correct_answer']} &nbsp; {_fmt(ans_val)}</b>", st_exp_h)]], colWidths=[printable_w])
            hdr_bar.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), pal["tint"]),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            blocks: list[Any] = [
                hdr_bar,
                Spacer(1, 3),
                Paragraph(f"<b>Concept:</b> {_fmt(q.get('topic', 'General'))} ({_fmt(q.get('subtopic', ''))})", st_exp_b),
                Paragraph(f"<b>Reasoning:</b> {_fmt(q.get('detailed_explanation') or '')}", st_exp_b),
            ]
            callout = q.get("shortcut_method") or q.get("common_mistake")
            if callout:
                c_tbl = Table([[Paragraph(f"<b>Watch out / shortcut:</b> {_fmt(callout)}", st_exp_b)]], colWidths=[printable_w - 14])
                c_tbl.setStyle(TableStyle([
                    ("LINEBEFORE", (0, 0), (0, -1), 2.0, pal["accent"]),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]))
                blocks.append(Spacer(1, 3))
                blocks.append(c_tbl)
            blocks.append(Spacer(1, 8))
            story.append(KeepTogether(blocks))

    doc.build(story)

    # Standalone Answer Key + Scorecard PDF
    ak_state = {"label": "ANSWER KEY"}
    def draw_ak_interior(canvas, doc):
        header_label["label"] = ak_state["label"]
        draw_interior(canvas, doc)

    ak_pdf_path.parent.mkdir(parents=True, exist_ok=True)
    ak_doc = BaseDocTemplate(str(ak_pdf_path), pagesize=A4, leftMargin=margin_lr, rightMargin=margin_lr, topMargin=19 * mm, bottomMargin=16 * mm)
    ak_doc.addPageTemplates([PageTemplate(id="AK", frames=[Frame(margin_lr, 16 * mm, printable_w, page_h - 35 * mm)], onPage=draw_ak_interior)])
    ak_story = _build_answer_key_flows(paper, f_reg, f_bold, printable_w, pal) + [_HeaderMarker(ak_state, "CANDIDATE SCORECARD"), PageBreak()] + _build_scorecard_flows(paper, f_reg, f_bold, printable_w, pal)
    ak_doc.build(ak_story)

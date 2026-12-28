"""Phase 7: ReportLab PDF publisher reproducing the Navy/Yellow/White Reference Design Spec."""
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

# Color Palette from docs/REFERENCE_DESIGN_SPEC.md
NAVY = colors.HexColor("#0D2147")
INK = colors.HexColor("#16223B")
SLATE = colors.HexColor("#5B6780")
MUTED_DOT = colors.HexColor("#3C5687")
YELLOW = colors.HexColor("#FACC15")
BORDER = colors.HexColor("#D8DFE9")
WHITE = colors.white

ANS_TO_NUM = {"A": "1", "B": "2", "C": "3", "D": "4"}
OPT_KEYS = ["option_a", "option_b", "option_c", "option_d"]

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


def _format_rich(text: str) -> str:
    safe = escape(text or "").replace("\n", "<br/>")
    if _FONTS_REGISTERED:
        safe = safe.replace("÷", '<font name="DejaVuSans">÷</font>')
    else:
        safe = safe.replace("÷", "/")
    return safe


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(_format_rich(text), style)


def _draw_mirror_diagram(spec: dict[str, Any]) -> Drawing:
    d = Drawing(360, 72)

    def draw_box(ox: float, oy: float, size: float, fig: dict[str, str], label: str | None = None) -> None:
        if label:
            d.add(String(ox - 16, oy + size / 2 - 3, label, fontName="BodyFont", fontSize=8.5, fillColor=INK))
        d.add(Rect(ox, oy, size, size, strokeColor=INK, strokeWidth=1.0, fillColor=WHITE))
        # Triangle
        m = size * 0.22
        if fig["tri"] == "right":
            pts = [ox + m, oy + size - m, ox + size - m, oy + size * 0.62, ox + m, oy + size * 0.45]
        else:
            pts = [ox + size - m, oy + size - m, ox + m, oy + size * 0.62, ox + size - m, oy + size * 0.45]
        d.add(Polygon(pts, strokeColor=INK, strokeWidth=1.0, fillColor=None))
        # Dot
        cx = ox + (size * 0.72 if "right" in fig["dot"] else size * 0.28)
        cy = oy + (size * 0.75 if "top" in fig["dot"] else size * 0.25)
        d.add(Circle(cx, cy, 3.2, strokeColor=INK, fillColor=INK))

    # Prompt figure + dashed mirror line
    draw_box(8, 12, 48, spec["prompt_fig"])
    d.add(Line(64, 8, 64, 64, strokeColor=INK, strokeWidth=1.1, strokeDashArray=[3, 3]))

    # 4 option figures
    for idx, opt_fig in enumerate(spec["option_figs"]):
        draw_box(98 + idx * 66, 14, 42, opt_fig, label=f"({idx+1})")
    return d


def _draw_cube_net(spec: dict[str, Any]) -> Drawing:
    faces = spec["faces"]
    s = 22
    d = Drawing(160, 74)
    coords = [
        (1 * s, 2 * s, faces[0]),
        (0 * s, 1 * s, faces[1]),
        (1 * s, 1 * s, faces[2]),
        (2 * s, 1 * s, faces[3]),
        (3 * s, 1 * s, faces[4]),
        (1 * s, 0 * s, faces[5]),
    ]
    for x, y, val in coords:
        d.add(Rect(10 + x, 4 + y, s, s, strokeColor=INK, strokeWidth=0.9, fillColor=WHITE))
        d.add(String(10 + x + s / 2 - 3, 4 + y + s / 2 - 3, str(val), fontName="BodyFont-Bold", fontSize=9.5, fillColor=INK))
    return d


def _draw_figure_series(spec: dict[str, Any]) -> Drawing:
    import math
    d = Drawing(440, 108)

    def draw_cell(ox: float, oy: float, size: float, fig: dict[str, Any], label: str | None = None) -> None:
        if label:
            d.add(String(ox - 16, oy + size / 2 - 3, label, fontName="BodyFont", fontSize=8.5, fillColor=INK))
        d.add(Rect(ox, oy, size, size, strokeColor=INK, strokeWidth=0.9, fillColor=WHITE))
        cx, cy = ox + size / 2, oy + size / 2
        rad = math.radians(90 - fig["angle"])
        r_len = size * 0.30
        ex, ey = cx + r_len * math.cos(rad), cy + r_len * math.sin(rad)
        d.add(Line(cx, cy, ex, ey, strokeColor=NAVY, strokeWidth=1.5))
        d.add(Circle(ex, ey, 2.0, strokeColor=NAVY, fillColor=NAVY))
        for k in range(fig["dots"]):
            d.add(Circle(ox + 6 + (k % 4) * 7, oy + 6 + (k // 4) * 7, 1.8, strokeColor=INK, fillColor=INK))

    # Top row: 4 prompt frames + '?'
    for idx, fr in enumerate(spec["frames"]):
        draw_cell(8 + idx * 52, 60, 42, fr)
    d.add(Rect(8 + 4 * 52, 60, 42, 42, strokeColor=INK, strokeWidth=0.9, strokeDashArray=[2, 2], fillColor=WHITE))
    d.add(String(8 + 4 * 52 + 17, 76, "?", fontName="BodyFont-Bold", fontSize=14, fillColor=NAVY))

    # Bottom row: 4 option frames
    for idx, opt_f in enumerate(spec["option_figs"]):
        draw_cell(24 + idx * 72, 6, 42, opt_f, label=f"({idx+1})")
    return d


def _draw_venn_3set(spec: dict[str, Any]) -> Drawing:
    d = Drawing(260, 145)
    labels = spec["labels"]
    reg = spec["regions"]
    c1 = (95, 88, 42)
    c2 = (145, 88, 42)
    c3 = (120, 48, 42)
    for cx, cy, r, col in [(c1[0], c1[1], c1[2], NAVY), (c2[0], c2[1], c2[2], SLATE), (c3[0], c3[1], c3[2], INK)]:
        d.add(Circle(cx, cy, r, strokeColor=col, strokeWidth=1.2, fillColor=None))
    d.add(String(28, 125, labels[0], fontName="BodyFont-Bold", fontSize=8.5, fillColor=NAVY))
    d.add(String(182, 125, labels[1], fontName="BodyFont-Bold", fontSize=8.5, fillColor=SLATE))
    d.add(String(104, 134, labels[2], fontName="BodyFont-Bold", fontSize=8.5, fillColor=INK))
    # Place region counts cleanly
    coords = [
        (76, 98, reg["a_only"]),
        (164, 98, reg["b_only"]),
        (120, 26, reg["c_only"]),
        (120, 100, reg["ab_only"]),
        (96, 60, reg["ac_only"]),
        (144, 60, reg["bc_only"]),
        (120, 74, reg["abc"]),
    ]
    for x, y, val in coords:
        d.add(String(x - 4, y, str(val), fontName="BodyFont-Bold", fontSize=8.5, fillColor=INK))
    return d


def _draw_paper_folding(spec: dict[str, Any]) -> Drawing:
    d = Drawing(420, 68)
    # Prompt folded square
    ox, oy, s = 8, 10, 46
    d.add(Rect(ox, oy, s, s, strokeColor=INK, strokeWidth=1.0, fillColor=WHITE))
    d.add(Line(ox + s / 2, oy, ox + s / 2, oy + s, strokeColor=SLATE, strokeWidth=0.6, strokeDashArray=[2, 2]))
    d.add(Line(ox, oy + s / 2, ox + s, oy + s / 2, strokeColor=SLATE, strokeWidth=0.6, strokeDashArray=[2, 2]))
    for px, py in spec["punches"]:
        d.add(Circle(ox + px * s / 100.0, oy + py * s / 100.0, 2.5, strokeColor=NAVY, fillColor=NAVY))

    # 4 option squares
    for idx, pts in enumerate(spec["option_figs"]):
        bx = 84 + idx * 78
        d.add(String(bx - 16, oy + s / 2 - 3, f"({idx+1})", fontName="BodyFont", fontSize=8.5, fillColor=INK))
        d.add(Rect(bx, oy, s, s, strokeColor=INK, strokeWidth=0.9, fillColor=WHITE))
        d.add(Line(bx + s / 2, oy, bx + s / 2, oy + s, strokeColor=BORDER, strokeWidth=0.5, strokeDashArray=[2, 2]))
        d.add(Line(bx, oy + s / 2, bx + s, oy + s / 2, strokeColor=BORDER, strokeWidth=0.5, strokeDashArray=[2, 2]))
        for px, py in pts:
            d.add(Circle(bx + px * s / 100.0, oy + py * s / 100.0, 2.2, strokeColor=INK, fillColor=INK))
    return d


def _draw_triangle_counting(spec: dict[str, Any]) -> Drawing:
    cevians = spec["cevians"]
    levels = spec["levels"]
    d = Drawing(180, 96)
    ax, ay = 90, 88
    bx, by = 18, 10
    cx, cy = 162, 10
    d.add(Polygon([ax, ay, bx, by, cx, cy], strokeColor=INK, strokeWidth=1.2, fillColor=None))
    n = cevians + 1
    for i in range(1, n):
        t = i / n
        px = bx + t * (cx - bx)
        d.add(Line(ax, ay, px, by, strokeColor=INK, strokeWidth=0.9))
    for lv in range(1, levels):
        t = lv / levels
        lx = bx + t * (ax - bx)
        rx = cx + t * (ax - cx)
        ly = by + t * (ay - by)
        d.add(Line(lx, ly, rx, ly, strokeColor=INK, strokeWidth=0.9))
    return d


def _draw_di_chart(spec: dict[str, Any]) -> Drawing:
    d = Drawing(360, 125)
    cats = spec["categories"]
    s1 = spec["series"][0]["values"]
    s2 = spec["series"][1]["values"]
    max_v = max(max(s1), max(s2), 1)
    ox, oy, w, h = 34, 22, 290, 82
    d.add(Line(ox, oy, ox, oy + h, strokeColor=INK, strokeWidth=0.9))
    d.add(Line(ox, oy, ox + w, oy, strokeColor=INK, strokeWidth=0.9))
    # Legend
    d.add(Rect(ox + 10, oy + h + 8, 8, 8, fillColor=NAVY, strokeColor=NAVY))
    d.add(String(ox + 22, oy + h + 9, spec["series"][0]["name"], fontName="BodyFont", fontSize=7.5, fillColor=INK))
    d.add(Rect(ox + 95, oy + h + 8, 8, 8, fillColor=YELLOW, strokeColor=INK, strokeWidth=0.4))
    d.add(String(ox + 107, oy + h + 9, spec["series"][1]["name"], fontName="BodyFont", fontSize=7.5, fillColor=INK))

    step = w / len(cats)
    if spec["kind"] == "di_bar":
        bw = step * 0.28
        for i, cat in enumerate(cats):
            x0 = ox + i * step + step * 0.18
            h1 = (s1[i] / max_v) * (h - 10)
            h2 = (s2[i] / max_v) * (h - 10)
            d.add(Rect(x0, oy, bw, h1, fillColor=NAVY, strokeColor=NAVY))
            d.add(String(x0, oy + h1 + 2, str(s1[i]), fontName="BodyFont", fontSize=6.5, fillColor=NAVY))
            d.add(Rect(x0 + bw + 2, oy, bw, h2, fillColor=YELLOW, strokeColor=INK, strokeWidth=0.4))
            d.add(String(x0 + bw + 2, oy + h2 + 2, str(s2[i]), fontName="BodyFont", fontSize=6.5, fillColor=INK))
            d.add(String(x0 + bw * 0.4, oy - 11, cat, fontName="BodyFont", fontSize=7.5, fillColor=INK))
    else:
        pts1 = []
        pts2 = []
        for i, cat in enumerate(cats):
            px = ox + i * step + step * 0.5
            py1 = oy + (s1[i] / max_v) * (h - 10)
            py2 = oy + (s2[i] / max_v) * (h - 10)
            pts1.append((px, py1))
            pts2.append((px, py2))
            d.add(Circle(px, py1, 2.5, fillColor=NAVY, strokeColor=NAVY))
            d.add(String(px - 6, py1 + 4, str(s1[i]), fontName="BodyFont", fontSize=6.5, fillColor=NAVY))
            d.add(Circle(px, py2, 2.5, fillColor=YELLOW, strokeColor=INK))
            d.add(String(px - 6, py2 - 9, str(s2[i]), fontName="BodyFont", fontSize=6.5, fillColor=INK))
            d.add(String(px - 10, oy - 11, cat, fontName="BodyFont", fontSize=7.5, fillColor=INK))
        for i in range(len(pts1) - 1):
            d.add(Line(pts1[i][0], pts1[i][1], pts1[i+1][0], pts1[i+1][1], strokeColor=NAVY, strokeWidth=1.3))
            d.add(Line(pts2[i][0], pts2[i][1], pts2[i+1][0], pts2[i+1][1], strokeColor=SLATE, strokeWidth=1.3, strokeDashArray=[3, 2]))
    return d


def _section_banner(title: str, meta_text: str, f_reg: str, f_bold: str, width: float) -> Table:
    st_t = ParagraphStyle("sec_t", fontName=f_bold, fontSize=16, leading=20, textColor=NAVY)
    st_m = ParagraphStyle("sec_m", fontName=f_reg, fontSize=9, leading=12, textColor=SLATE, alignment=2)
    tbl = Table([[_p(title, st_t), _p(meta_text, st_m)]], colWidths=[width * 0.58, width * 0.42])
    tbl.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LINEBELOW", (0, 0), (-1, 0), 2.0, YELLOW),
        ])
    )
    return tbl


def _build_option_grid(q: dict[str, Any], st_opt: ParagraphStyle, content_w: float) -> Table:
    opts = [f"({i+1}) {q[k]}" for i, k in enumerate(OPT_KEYS)]
    max_len = max(len(o) for o in opts)
    if max_len <= 18:
        rows = [[_p(opts[0], st_opt), _p(opts[1], st_opt), _p(opts[2], st_opt), _p(opts[3], st_opt)]]
        widths = [content_w / 4] * 4
    elif max_len <= 42:
        rows = [
            [_p(opts[0], st_opt), _p(opts[1], st_opt)],
            [_p(opts[2], st_opt), _p(opts[3], st_opt)],
        ]
        widths = [content_w / 2] * 2
    else:
        rows = [[_p(o, st_opt)] for o in opts]
        widths = [content_w]

    tbl = Table(rows, colWidths=widths)
    tbl.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ])
    )
    return tbl


def _build_answer_key_flowables(paper: dict[str, Any], f_reg: str, f_bold: str, width: float) -> list[Any]:
    st_h1 = ParagraphStyle("ak_h1", fontName=f_bold, fontSize=22, leading=26, textColor=NAVY)
    st_lead = ParagraphStyle("ak_lead", fontName=f_reg, fontSize=10, leading=14, textColor=SLATE)
    st_sec = ParagraphStyle("ak_sec", fontName=f_bold, fontSize=11, leading=14, textColor=NAVY)
    st_cell = ParagraphStyle("ak_cell", fontName=f_reg, fontSize=9, leading=12, textColor=INK)

    n = paper["mock_number"]
    qs = paper["questions"]
    flows: list[Any] = [
        _p(f"Test {n}: answer key", st_h1),
        Spacer(1, 4),
        _p("Check only after you finish all 100 questions.", st_lead),
        Spacer(1, 10),
    ]

    # 2x2 grid of 25-question section key tables
    sec_tables = []
    for sec in paper["sections"]:
        sec_qs = [q for q in qs if q["section"] == sec["id"]]
        grid_rows = []
        for r in range(5):
            row = []
            for c in range(5):
                idx = r * 5 + c
                if idx < len(sec_qs):
                    q = sec_qs[idx]
                    num_opt = ANS_TO_NUM[q["correct_answer"]]
                    row.append(_p(f"{q['question_number']}. ({num_opt})", st_cell))
                else:
                    row.append("")
            grid_rows.append(row)
        t = Table(grid_rows, colWidths=[(width * 0.47) / 5] * 5)
        t.setStyle(
            TableStyle([
                ("LINEABOVE", (0, 0), (-1, 0), 1.5, YELLOW),
                ("LINEBELOW", (0, -1), (-1, -1), 0.6, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
            ])
        )
        sec_tables.append([_p(sec["display_name"], st_sec), t])

    outer = Table(
        [
            [sec_tables[0][0], "", sec_tables[1][0]],
            [sec_tables[0][1], "", sec_tables[1][1]],
            [Spacer(1, 10), "", Spacer(1, 10)],
            [sec_tables[2][0], "", sec_tables[3][0]],
            [sec_tables[2][1], "", sec_tables[3][1]],
        ],
        colWidths=[width * 0.47, width * 0.06, width * 0.47],
    )
    outer.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    flows.append(outer)
    flows.append(Spacer(1, 16))

    # Scorecard
    st_sc_h = ParagraphStyle("sc_h", fontName=f_bold, fontSize=14, leading=18, textColor=NAVY)
    flows.append(_p("Your score in this test", st_sc_h))
    flows.append(Spacer(1, 6))
    sc_rows = [["Section", "Right", "Wrong", "Blank", "Score out of 50"]]
    for sec in paper["sections"]:
        sc_rows.append([sec["display_name"], "", "", "", ""])
    sc_rows.append(["Total", "", "", "", ""])
    sc_tbl = Table(sc_rows, colWidths=[width * 0.32, width * 0.15, width * 0.15, width * 0.15, width * 0.23])
    sc_tbl.setStyle(
        TableStyle([
            ("FONTNAME", (0, 0), (-1, 0), f_bold),
            ("FONTNAME", (0, -1), (-1, -1), f_bold),
            ("FONTNAME", (0, 1), (-1, -2), f_reg),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("TEXTCOLOR", (0, 0), (-1, -1), INK),
            ("GRID", (0, 0), (-1, -1), 0.6, SLATE),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    flows.append(sc_tbl)
    flows.append(Spacer(1, 6))
    flows.append(_p("Score = right × 2 − wrong × 0.50", st_lead))
    return flows


def publish_pdf(paper: dict[str, Any], full_pdf_path: Path, ak_pdf_path: Path) -> None:
    f_reg, f_bold = _register_fonts()
    page_w, page_h = A4
    margin_lr = 18 * mm
    printable_w = page_w - 2 * margin_lr
    n = paper["mock_number"]

    def draw_cover(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(NAVY)
        canvas.rect(0, 0, page_w, page_h, stroke=0, fill=1)

        # Top bar
        canvas.setFillColor(YELLOW)
        canvas.setFont(f_bold, 10.5)
        canvas.drawString(margin_lr, page_h - 22 * mm, "SSC CGL MOCK SERIES")
        canvas.setFillColor(WHITE)
        canvas.setFont(f_reg, 9.5)
        canvas.drawRightString(page_w - margin_lr, page_h - 22 * mm, "English edition")

        # Hero Titles
        canvas.setFillColor(WHITE)
        canvas.setFont(f_bold, 76)
        canvas.drawString(margin_lr, page_h - 68 * mm, "SSC CGL")
        canvas.setFillColor(YELLOW)
        canvas.setFont(f_bold, 36)
        canvas.drawString(margin_lr, page_h - 86 * mm, f"FULL MOCK TEST {n:02d}")

        canvas.setFillColor(WHITE)
        canvas.setFont(f_bold, 18)
        canvas.drawString(margin_lr, page_h - 103 * mm, "100 QUESTIONS · 200 MARKS")
        canvas.setFont(f_reg, 10.5)
        canvas.drawString(margin_lr, page_h - 112 * mm, "Tier-I pattern: Reasoning, General Awareness, Maths and English, with full explanations")

        # 10x100 dot-matrix grid
        start_y = page_h - 135 * mm
        block_w = printable_w / 5.0
        for b_idx in range(10):
            col = b_idx % 5
            row = b_idx // 5
            bx = margin_lr + col * block_w
            by = start_y - row * 40 * mm
            active = (b_idx + 1) == ((n - 1) % 10 + 1)
            canvas.setFillColor(YELLOW if active else WHITE)
            canvas.setFont(f_bold, 9)
            canvas.drawString(bx, by + 4 * mm, str(b_idx + 1))
            canvas.setFillColor(YELLOW if active else MUTED_DOT)
            for dr in range(10):
                for dc in range(10):
                    canvas.circle(bx + dc * 2.8 * mm + 1.2 * mm, by - dr * 2.8 * mm, 1.0 * mm, stroke=0, fill=1)

        # Pill badge (dynamic width so text never clips)
        pill_y = 40 * mm
        pill_text = f"Mock Test {n:02d} · {paper['mode_name']}"
        pill_w = max(78 * mm, canvas.stringWidth(pill_text, f_bold, 10.5) + 10 * mm)
        canvas.setFillColor(YELLOW)
        canvas.roundRect(margin_lr, pill_y, pill_w, 9 * mm, 2.5 * mm, stroke=0, fill=1)
        canvas.setFillColor(NAVY)
        canvas.setFont(f_bold, 10.5)
        canvas.drawString(margin_lr + 4 * mm, pill_y + 3 * mm, pill_text)

        # Disclaimer footer
        canvas.setFillColor(WHITE)
        canvas.setFont(f_reg, 8.5)
        canvas.drawString(margin_lr, 16 * mm, "Practice material. Not an official SSC publication.")
        canvas.drawRightString(page_w - margin_lr, 16 * mm, f"Seed {paper['seed']}")
        canvas.restoreState()

    def draw_interior(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(SLATE)
        canvas.setFont(f_reg, 8.5)
        canvas.drawString(margin_lr, 11 * mm, f"SSC CGL Mock Series · Full Mock Test {n:02d}")
        canvas.setFillColor(INK)
        canvas.setFont(f_bold, 9)
        canvas.drawRightString(page_w - margin_lr, 11 * mm, str(doc.page))
        canvas.restoreState()

    full_pdf_path.parent.mkdir(parents=True, exist_ok=True)
    doc = BaseDocTemplate(
        str(full_pdf_path),
        pagesize=A4,
        leftMargin=margin_lr,
        rightMargin=margin_lr,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=paper["title"],
    )
    frame_cover = Frame(margin_lr, 16 * mm, printable_w, page_h - 32 * mm, id="cover_f")
    frame_body = Frame(margin_lr, 18 * mm, printable_w, page_h - 34 * mm, id="body_f")
    doc.addPageTemplates([
        PageTemplate(id="Cover", frames=[frame_cover], onPage=draw_cover),
        PageTemplate(id="Interior", frames=[frame_body], onPage=draw_interior),
    ])

    st_title = ParagraphStyle("t", fontName=f_bold, fontSize=24, leading=28, textColor=NAVY)
    st_sub = ParagraphStyle("sub", fontName=f_bold, fontSize=13, leading=17, textColor=NAVY)
    st_body = ParagraphStyle("b", fontName=f_reg, fontSize=10, leading=14, textColor=INK)
    st_meta = ParagraphStyle("m", fontName=f_reg, fontSize=9.5, leading=13, textColor=SLATE)
    st_qno = ParagraphStyle("qno", fontName=f_bold, fontSize=11.5, leading=14.5, textColor=NAVY)
    st_stem = ParagraphStyle("stem", fontName=f_bold, fontSize=10, leading=13.8, textColor=INK)
    st_opt = ParagraphStyle("opt", fontName=f_reg, fontSize=9.8, leading=13.2, textColor=INK)
    st_exp = ParagraphStyle("exp", fontName=f_reg, fontSize=9.5, leading=13, textColor=INK)

    story: list[Any] = [NextPageTemplate("Interior"), PageBreak()]

    # Page 2: Instructions ("Before you start")
    story.append(_p("Before you start", st_title))
    story.append(Spacer(1, 8))
    story.append(_p("Every test has 100 questions in 60 minutes and carries 200 marks. Keep one hour free and take the whole test in one sitting.", st_body))
    story.append(Spacer(1, 10))

    pat_rows = [["Section", "Questions", "Marks", "Time"]]
    for sec in paper["exam_pattern"]["sections"]:
        pat_rows.append([sec["display_name"], str(sec["question_count"]), str(sec["marks"]), f"{sec['duration_minutes']} min"])
    pat_rows.append(["Total", "100", "200", "60 min"])
    pat_tbl = Table(pat_rows, colWidths=[printable_w * 0.46, printable_w * 0.18, printable_w * 0.18, printable_w * 0.18])
    pat_tbl.setStyle(
        TableStyle([
            ("FONTNAME", (0, 0), (-1, 0), f_reg),
            ("TEXTCOLOR", (0, 0), (-1, 0), SLATE),
            ("FONTNAME", (0, 1), (0, -1), f_bold),
            ("FONTNAME", (1, 1), (-1, -2), f_reg),
            ("FONTNAME", (0, -1), (-1, -1), f_bold),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("LINEABOVE", (0, 0), (-1, 0), 1.8, YELLOW),
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(pat_tbl)
    story.append(Spacer(1, 14))

    col_w = printable_w * 0.47
    left_info = [
        _p("Marking", st_sub),
        Spacer(1, 4),
        _p("Right answer: +2\nWrong answer: −0.50\nQuestion left blank: 0\n\nExample: 70 right, 20 wrong and 10 blank give 70 × 2 − 20 × 0.50 = 130 out of 200.", st_body),
    ]
    right_info = [
        _p("Time for each section", st_sub),
        Spacer(1, 4),
        _p("In Tier-I, each section has its own 15-minute timer. Practise with a separate timer for each section and check the latest official SSC notice before your exam.", st_body),
    ]
    two_col = Table([[left_info, "", right_info]], colWidths=[col_w, printable_w * 0.06, col_w])
    two_col.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story.append(two_col)
    story.append(Spacer(1, 14))
    story.append(_p("How to use this test", st_sub))
    story.append(Spacer(1, 4))
    story.append(_p("1. Finish all 100 questions before checking the answer key.\n2. Count right, wrong, and blank answers for each section and fill in the scorecard.\n3. Read the explanation for every wrong answer and every guess.", st_body))
    story.append(Spacer(1, 12))
    story.append(_p("About the questions", st_sub))
    story.append(Spacer(1, 4))
    story.append(_p(f"Generated in {paper['mode_name']} ({paper['mode']}) with difficulty profile '{paper['difficulty_profile']}' ({paper['difficulty_basis']}), reproducible seed {paper['seed']}. Every item passed independent Stage-B validation.", st_body))
    story.append(PageBreak())

    # Pages 3+: Questions
    story.append(_p(f"Test {n}", st_title))
    story.append(Spacer(1, 4))
    story.append(_p("100 questions · 200 marks · 60 minutes · 15 minutes per section · Right +2, wrong −0.50", st_meta))
    story.append(Spacer(1, 8))

    gutter_w = 32
    content_w = printable_w - gutter_w

    for sec in paper["sections"]:
        q_start, q_end = sec["question_range"]
        story.append(_section_banner(sec["display_name"], f"Questions {q_start} to {q_end} · {sec['duration_minutes']} minutes", f_reg, f_bold, printable_w))
        story.append(Spacer(1, 8))
        sec_qs = [q for q in paper["questions"] if q["section"] == sec["id"]]
        for q in sec_qs:
            if q.get("passage_text"):
                p_box = Table([[_p(q["passage_text"], st_opt)]], colWidths=[printable_w])
                p_box.setStyle(TableStyle([
                    ("BOX", (0, 0), (-1, -1), 0.8, BORDER),
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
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
                t_rows = [tj["headers"]] + tj["rows"]
                cw = [content_w / len(tj["headers"])] * len(tj["headers"])
                dtbl = Table(t_rows, colWidths=cw)
                dtbl.setStyle(TableStyle([
                    ("FONTNAME", (0, 0), (-1, 0), f_bold),
                    ("FONTNAME", (0, 1), (-1, -1), f_reg),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("LINEABOVE", (0, 0), (-1, 0), 0.8, INK),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.6, SLATE),
                    ("LINEBELOW", (0, -1), (-1, -1), 0.8, INK),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]))
                q_blocks.append(Spacer(1, 4))
                q_blocks.append(dtbl)
            if q.get("diagram_spec"):
                ds = q["diagram_spec"]
                q_blocks.append(Spacer(1, 4))
                kind = ds.get("kind")
                if kind == "mirror_image":
                    q_blocks.append(_draw_mirror_diagram(ds))
                elif kind == "cube_net":
                    q_blocks.append(_draw_cube_net(ds))
                elif kind == "figure_series":
                    q_blocks.append(_draw_figure_series(ds))
                elif kind == "venn_3set":
                    q_blocks.append(_draw_venn_3set(ds))
                elif kind == "paper_folding":
                    q_blocks.append(_draw_paper_folding(ds))
                elif kind == "triangle_counting":
                    q_blocks.append(_draw_triangle_counting(ds))
                elif kind in ("di_bar", "di_line"):
                    q_blocks.append(_draw_di_chart(ds))
            q_blocks.append(Spacer(1, 3))
            q_blocks.append(_build_option_grid(q, st_opt, content_w))

            row_tbl = Table([[_p(str(q["question_number"]), st_qno), q_blocks]], colWidths=[gutter_w, content_w])
            row_tbl.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]))
            story.append(KeepTogether(row_tbl))

    # Dedicated Answer Key & Scorecard Page
    story.append(PageBreak())
    story.extend(_build_answer_key_flowables(paper, f_reg, f_bold, printable_w))

    # Explanations ("Reasons")
    story.append(PageBreak())
    for sec in paper["sections"]:
        q_start, q_end = sec["question_range"]
        story.append(_section_banner(f"Reasons: {sec['display_name']}", f"Test {n}, Questions {q_start} to {q_end}", f_reg, f_bold, printable_w))
        story.append(Spacer(1, 8))
        sec_qs = [q for q in paper["questions"] if q["section"] == sec["id"]]
        for q in sec_qs:
            ans_num = ANS_TO_NUM[q["correct_answer"]]
            ans_val = q[OPT_KEYS[["A", "B", "C", "D"].index(q["correct_answer"])]]
            exp_lines = [f"<b>({ans_num}) {_format_rich(ans_val)}</b>", _format_rich(q["detailed_explanation"] or "")]
            if q.get("shortcut_method"):
                exp_lines.append(f"<b>Trick:</b> {_format_rich(q['shortcut_method'])}")
            if q.get("common_mistake"):
                exp_lines.append(f"<b>Common mistake:</b> {_format_rich(q['common_mistake'])}")
            exp_p = Paragraph("<br/>".join(exp_lines), st_exp)
            rtbl = Table([[_p(str(q["question_number"]), st_qno), exp_p]], colWidths=[gutter_w, content_w])
            rtbl.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))
            story.append(KeepTogether(rtbl))

    # Closing yellow rule
    story.append(Spacer(1, 10))
    end_bar = Table([[""]], colWidths=[printable_w], rowHeights=[2])
    end_bar.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), YELLOW)]))
    story.append(end_bar)
    story.append(Spacer(1, 6))
    story.append(_p(f"End of Full Mock Test {n:02d}", st_sub))
    story.append(_p(f"Generated reproducibly with seed {paper['seed']}.", st_body))

    doc.build(story)

    # Separate Answer-Key PDF
    ak_pdf_path.parent.mkdir(parents=True, exist_ok=True)
    ak_doc = BaseDocTemplate(str(ak_pdf_path), pagesize=A4, leftMargin=margin_lr, rightMargin=margin_lr, topMargin=18 * mm, bottomMargin=18 * mm)
    ak_doc.addPageTemplates([PageTemplate(id="AK", frames=[Frame(margin_lr, 18 * mm, printable_w, page_h - 36 * mm)], onPage=draw_interior)])
    ak_doc.build(_build_answer_key_flowables(paper, f_reg, f_bold, printable_w))

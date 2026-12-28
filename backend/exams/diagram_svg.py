"""Clean SVG renderer for Reasoning diagrams and Grouped DI charts in the React CBT UI."""
from __future__ import annotations

import math
from html import escape
from typing import Any

ANS_LETTERS = ["A", "B", "C", "D"]


def render_diagram_svg(spec: dict[str, Any] | None) -> str | None:
    if not spec or not isinstance(spec, dict):
        return None
    dtype = spec.get("type")
    if dtype == "venn_3set":
        labels = spec.get("labels", ["A", "B", "C"])
        reg = spec.get("regions", {})
        return f"""<svg viewBox="0 0 320 155" width="320" height="155" xmlns="http://www.w3.org/2000/svg" class="omega-svg">
  <circle cx="125" cy="68" r="42" fill="none" stroke="#16382B" stroke-width="1.6"/>
  <circle cx="185" cy="68" r="42" fill="none" stroke="#B37D3B" stroke-width="1.6"/>
  <circle cx="155" cy="108" r="42" fill="none" stroke="#1E2220" stroke-width="1.6"/>
  <text x="18" y="34" font-size="11" font-weight="700" fill="#16382B">{escape(str(labels[0]))}</text>
  <text x="235" y="34" font-size="11" font-weight="700" fill="#B37D3B">{escape(str(labels[1]))}</text>
  <text x="155" y="152" text-anchor="middle" font-size="11" font-weight="700" fill="#1E2220">{escape(str(labels[2]))}</text>
  <text x="104" y="60" text-anchor="middle" font-size="11" font-weight="700">{reg.get('a_only','')}</text>
  <text x="206" y="60" text-anchor="middle" font-size="11" font-weight="700">{reg.get('b_only','')}</text>
  <text x="155" y="130" text-anchor="middle" font-size="11" font-weight="700">{reg.get('c_only','')}</text>
  <text x="155" y="58" text-anchor="middle" font-size="11" font-weight="700">{reg.get('ab_only','')}</text>
  <text x="128" y="95" text-anchor="middle" font-size="11" font-weight="700">{reg.get('ac_only','')}</text>
  <text x="182" y="95" text-anchor="middle" font-size="11" font-weight="700">{reg.get('bc_only','')}</text>
  <text x="155" y="82" text-anchor="middle" font-size="11" font-weight="700">{reg.get('abc','')}</text>
</svg>"""

    if dtype == "figure_series":
        parts = ['<svg viewBox="0 0 420 112" width="420" height="112" xmlns="http://www.w3.org/2000/svg" class="omega-svg">']
        def cell(ox: float, oy: float, size: float, fig: dict[str, Any], lbl: str | None = None) -> None:
            if lbl:
                parts.append(f'<text x="{ox-14}" y="{oy+size/2+4}" font-size="10" font-weight="700">{escape(lbl)}</text>')
            parts.append(f'<rect x="{ox}" y="{oy}" width="{size}" height="{size}" fill="#fff" stroke="#1E2220" stroke-width="1.2"/>')
            cx, cy = ox + size / 2, oy + size / 2
            rad = math.radians(fig.get("angle", 0) - 90)
            r_len = size * 0.3
            ex, ey = cx + r_len * math.cos(rad), cy + r_len * math.sin(rad)
            parts.append(f'<line x1="{cx}" y1="{cy}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="#16382B" stroke-width="1.8"/>')
            parts.append(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="2.5" fill="#16382B"/>')
            for k in range(int(fig.get("dots", 0))):
                parts.append(f'<circle cx="{ox+7+(k%4)*7}" cy="{oy+size-7-(k//4)*7}" r="2" fill="#1E2220"/>')
        for idx, fr in enumerate(spec.get("frames", [])):
            cell(8 + idx * 52, 6, 42, fr)
        parts.append('<rect x="216" y="6" width="42" height="42" fill="#fff" stroke="#1E2220" stroke-dasharray="3,2"/><text x="237" y="32" text-anchor="middle" font-size="15" font-weight="700" fill="#16382B">?</text>')
        for idx, opt_f in enumerate(spec.get("option_figs", [])):
            cell(24 + idx * 76, 62, 42, opt_f, f"{ANS_LETTERS[idx]}.")
        parts.append("</svg>")
        return "\n".join(parts)

    if dtype == "triangle_counting":
        n_l = int(spec.get("levels", 3))
        n_s = int(spec.get("spokes", 2))
        parts = ['<svg viewBox="0 0 180 120" width="180" height="120" xmlns="http://www.w3.org/2000/svg" class="omega-svg">']
        apex_x, apex_y, base_y, half_w = 90.0, 12.0, 108.0, 72.0
        parts.append(f'<polygon points="{apex_x},{apex_y} {apex_x-half_w},{base_y} {apex_x+half_w},{base_y}" fill="none" stroke="#1E2220" stroke-width="1.5"/>')
        for lv in range(1, n_l):
            frac = lv / n_l
            y = apex_y + frac * (base_y - apex_y)
            dx = frac * half_w
            parts.append(f'<line x1="{apex_x-dx:.1f}" y1="{y:.1f}" x2="{apex_x+dx:.1f}" y2="{y:.1f}" stroke="#5A6B66" stroke-width="1.2"/>')
        for sp_i in range(1, n_s):
            bx = (apex_x - half_w) + (2 * half_w * sp_i / n_s)
            parts.append(f'<line x1="{apex_x}" y1="{apex_y}" x2="{bx:.1f}" y2="{base_y}" stroke="#16382B" stroke-width="1.2"/>')
        parts.append("</svg>")
        return "\n".join(parts)

    if dtype == "cube_net":
        faces = spec.get("faces", [])
        s = 24
        coords = [(1 * s, 0, faces[0]), (0, s, faces[1]), (s, s, faces[2]), (2 * s, s, faces[3]), (3 * s, s, faces[4]), (s, 2 * s, faces[5])] if len(faces) == 6 else []
        parts = ['<svg viewBox="0 0 130 90" width="130" height="90" xmlns="http://www.w3.org/2000/svg" class="omega-svg">']
        for x, y, v in coords:
            parts.append(f'<rect x="{12+x}" y="{8+y}" width="{s}" height="{s}" fill="#fff" stroke="#1E2220" stroke-width="1.2"/>')
            parts.append(f'<text x="{12+x+s/2}" y="{8+y+s/2+4}" text-anchor="middle" font-size="11" font-weight="700">{escape(str(v))}</text>')
        parts.append("</svg>")
        return "\n".join(parts)

    # Generic fallback summary for mirror_image / paper_folding so UI always renders cleanly
    return f'<div class="omega-diagram-note">Diagram: {escape(str(dtype))}</div>'

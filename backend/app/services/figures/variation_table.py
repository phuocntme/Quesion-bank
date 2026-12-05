"""Variation table (Bảng biến thiên) SVG and tkz-tab LaTeX generators."""

from __future__ import annotations

import re
from xml.sax.saxutils import escape

from app.schemas.figures import VariationPoint, VariationTableSpec

_FRAC_RE = re.compile(r"\\d?frac\{([^{}]+)\}\{([^{}]+)\}")
_SQRT_RE = re.compile(r"\\sqrt\{([^{}]+)\}")


def _format_svg_math(raw: str) -> str:
    s = raw.strip()
    if s.startswith("$$") and s.endswith("$$") and len(s) >= 4:
        s = s[2:-2].strip()
    elif s.startswith("$") and s.endswith("$") and len(s) >= 2:
        s = s[1:-1].strip()
    s = s.replace(r"-\infty", "-∞").replace(r"+\infty", "+∞").replace(r"\infty", "∞")
    s = s.replace(r"\pi", "π").replace(r"\cdot", "·").replace(r"\times", "×")
    s = _FRAC_RE.sub(r"\1/\2", s)
    s = _SQRT_RE.sub(r"√\1", s)
    return s


def _resolve_arrow(spec: VariationTableSpec, idx: int) -> str:
    if spec.interval_arrows is not None:
        return spec.interval_arrows[idx]
    sign = spec.interval_signs[idx]
    if sign == "+":
        return "up"
    if sign == "-":
        return "down"
    if sign == "h":
        return "none"
    return "flat"


def render_variation_table_svg(spec: VariationTableSpec) -> str:
    """Render a VariationTableSpec into a clean standalone UTF-8 SVG."""
    pts = spec.points
    n = len(pts)
    width = max(320, spec.width_px)
    label_w = 88.0
    pad_x = 34.0
    inner_w = max(180.0, width - label_w - 2 * pad_x)
    xs = [label_w + pad_x + (inner_w * i / max(1, n - 1)) for i in range(n)]

    title_h = 28.0 if spec.title else 0.0
    row_x_h = 40.0
    row_d_h = 40.0 if spec.show_deriv_row else 0.0
    row_f_h = 114.0
    total_h = int(title_h + row_x_h + row_d_h + row_f_h + 2)

    y_x0 = title_h + 1.0
    y_d0 = y_x0 + row_x_h
    y_f0 = y_d0 + row_d_h
    y_bot = y_f0 + row_f_h

    parts: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{total_h}" '
            f'viewBox="0 0 {width} {total_h}" font-family="serif" font-size="14">'
        ),
        "<defs>",
        (
            '<marker id="bbt-arrow" markerWidth="8" markerHeight="6" '
            'refX="7" refY="3" orient="auto">'
            '<path d="M0,0 L8,3 L0,6 Z" fill="#1E293B"/>'
            "</marker>"
        ),
        (
            '<pattern id="bbt-hatch" width="8" height="8" patternTransform="rotate(45)" '
            'patternUnits="userSpaceOnUse">'
            '<line x1="0" y1="0" x2="0" y2="8" stroke="#64748B" stroke-width="1.4"/>'
            "</pattern>"
        ),
        "</defs>",
        f'<rect x="0" y="0" width="{width}" height="{total_h}" fill="#FFFFFF"/>',
    ]

    if spec.title:
        parts.append(
            f'<text x="{width / 2:.1f}" y="19" text-anchor="middle" '
            f'font-weight="bold" fill="#0F172A">{escape(spec.title)}</text>'
        )

    # Outer table frame and dividers
    parts.append(
        f'<rect x="1" y="{y_x0:.1f}" width="{width - 2}" '
        f'height="{row_x_h + row_d_h + row_f_h:.1f}" '
        f'fill="none" stroke="#1E293B" stroke-width="1.4"/>'
    )
    parts.append(
        f'<line x1="{label_w:.1f}" y1="{y_x0:.1f}" x2="{label_w:.1f}" y2="{y_bot:.1f}" '
        f'stroke="#1E293B" stroke-width="1.4"/>'
    )
    if spec.show_deriv_row:
        parts.append(
            f'<line x1="1" y1="{y_d0:.1f}" x2="{width - 1}" y2="{y_d0:.1f}" '
            f'stroke="#1E293B" stroke-width="1.2"/>'
        )
    parts.append(
        f'<line x1="1" y1="{y_f0:.1f}" x2="{width - 1}" y2="{y_f0:.1f}" '
        f'stroke="#1E293B" stroke-width="1.2"/>'
    )

    # Row labels
    parts.append(
        f'<text x="{label_w / 2:.1f}" y="{y_x0 + row_x_h / 2 + 5:.1f}" '
        f'text-anchor="middle" font-style="italic" fill="#0F172A">'
        f"{escape(_format_svg_math(spec.x_label))}</text>"
    )
    if spec.show_deriv_row:
        parts.append(
            f'<text x="{label_w / 2:.1f}" y="{y_d0 + row_d_h / 2 + 5:.1f}" '
            f'text-anchor="middle" font-style="italic" fill="#0F172A">'
            f"{escape(_format_svg_math(spec.deriv_label))}</text>"
        )
    parts.append(
        f'<text x="{label_w / 2:.1f}" y="{y_f0 + row_f_h / 2 + 5:.1f}" '
        f'text-anchor="middle" font-style="italic" fill="#0F172A">'
        f"{escape(_format_svg_math(spec.func_label))}</text>"
    )

    # Hatched intervals
    for i, sign in enumerate(spec.interval_signs):
        if sign != "h":
            continue
        x_start = label_w if i == 0 else xs[i]
        x_end = (width - 1.0) if i == n - 2 else xs[i + 1]
        if spec.show_deriv_row:
            parts.append(
                f'<rect x="{x_start:.1f}" y="{y_d0:.1f}" '
                f'width="{x_end - x_start:.1f}" height="{row_d_h:.1f}" '
                f'fill="url(#bbt-hatch)"/>'
            )
        parts.append(
            f'<rect x="{x_start:.1f}" y="{y_f0:.1f}" '
            f'width="{x_end - x_start:.1f}" height="{row_f_h:.1f}" '
            f'fill="url(#bbt-hatch)"/>'
        )

    # x values and deriv marks
    for i, pt in enumerate(pts):
        cx = xs[i]
        parts.append(
            f'<text x="{cx:.1f}" y="{y_x0 + row_x_h / 2 + 5:.1f}" '
            f'text-anchor="middle" fill="#0F172A">{escape(_format_svg_math(pt.x))}</text>'
        )
        if spec.show_deriv_row:
            if pt.deriv_mark == "0":
                parts.append(
                    f'<line x1="{cx:.1f}" y1="{y_d0:.1f}" x2="{cx:.1f}" y2="{y_f0:.1f}" '
                    f'stroke="#94A3B8" stroke-dasharray="3 3" stroke-width="1"/>'
                )
                parts.append(
                    f'<rect x="{cx - 7:.1f}" y="{y_d0 + row_d_h / 2 - 9:.1f}" '
                    f'width="14" height="18" fill="#FFFFFF"/>'
                )
                parts.append(
                    f'<text x="{cx:.1f}" y="{y_d0 + row_d_h / 2 + 5:.1f}" '
                    f'text-anchor="middle" fill="#0F172A">0</text>'
                )
            elif pt.deriv_mark == "d":
                for dx in (-2.2, 2.2):
                    parts.append(
                        f'<line x1="{cx + dx:.1f}" y1="{y_d0:.1f}" '
                        f'x2="{cx + dx:.1f}" y2="{y_f0:.1f}" '
                        f'stroke="#1E293B" stroke-width="1.3"/>'
                    )

    # Interval signs in f'(x)
    if spec.show_deriv_row:
        for i, sign in enumerate(spec.interval_signs):
            if sign in ("+", "-"):
                mx = (xs[i] + xs[i + 1]) / 2.0
                parts.append(
                    f'<text x="{mx:.1f}" y="{y_d0 + row_d_h / 2 + 5:.1f}" '
                    f'text-anchor="middle" font-weight="bold" fill="#0F172A">'
                    f"{escape(sign)}</text>"
                )

    def _y_coord(pos: str) -> float:
        if pos == "top":
            return y_f0 + 22.0
        if pos == "bot":
            return y_bot - 16.0
        return y_f0 + row_f_h / 2.0 + 4.0

    # f(x) values & double bars
    for i, pt in enumerate(pts):
        cx = xs[i]
        if pt.y_pos == "d_both":
            for dx in (-2.2, 2.2):
                parts.append(
                    f'<line x1="{cx + dx:.1f}" y1="{y_f0:.1f}" '
                    f'x2="{cx + dx:.1f}" y2="{y_bot:.1f}" '
                    f'stroke="#1E293B" stroke-width="1.3"/>'
                )
            if pt.y_left:
                ly = _y_coord(pt.y_left_pos or "top")
                parts.append(
                    f'<text x="{cx - 7:.1f}" y="{ly:.1f}" text-anchor="end" '
                    f'fill="#0F172A">{escape(_format_svg_math(pt.y_left))}</text>'
                )
            if pt.y_right:
                ry = _y_coord(pt.y_right_pos or "bot")
                parts.append(
                    f'<text x="{cx + 7:.1f}" y="{ry:.1f}" text-anchor="start" '
                    f'fill="#0F172A">{escape(_format_svg_math(pt.y_right))}</text>'
                )
        else:
            if pt.deriv_mark == "d":
                for dx in (-2.2, 2.2):
                    parts.append(
                        f'<line x1="{cx + dx:.1f}" y1="{y_f0:.1f}" '
                        f'x2="{cx + dx:.1f}" y2="{y_bot:.1f}" '
                        f'stroke="#1E293B" stroke-width="1.3"/>'
                    )
            if pt.y_text:
                py = _y_coord(pt.y_pos)
                anchor = "middle"
                tx = cx
                if pt.deriv_mark == "d":
                    tx = cx + 8.0
                    anchor = "start"
                parts.append(
                    f'<text x="{tx:.1f}" y="{py:.1f}" text-anchor="{anchor}" '
                    f'fill="#0F172A">{escape(_format_svg_math(pt.y_text))}</text>'
                )

    # Arrows in f(x) row
    for i in range(n - 1):
        direction = _resolve_arrow(spec, i)
        if direction == "none":
            continue
        p_left = pts[i]
        p_right = pts[i + 1]
        if p_left.y_pos == "d_both":
            l_pos = p_left.y_right_pos or "bot"
        elif direction == "up" and p_left.y_pos == "mid":
            l_pos = "bot"
        else:
            l_pos = p_left.y_pos

        if p_right.y_pos == "d_both":
            r_pos = p_right.y_left_pos or "top"
        elif direction == "up" and p_right.y_pos == "mid":
            r_pos = "top"
        else:
            r_pos = p_right.y_pos
        if direction == "up":
            y1 = _y_coord(l_pos if l_pos in ("top", "bot") else "bot") - 6.0
            y2 = _y_coord(r_pos if r_pos in ("top", "bot") else "top") + 6.0
        elif direction == "down":
            y1 = _y_coord(l_pos if l_pos in ("top", "bot") else "top") + 4.0
            y2 = _y_coord(r_pos if r_pos in ("top", "bot") else "bot") - 6.0
        else:
            y1 = _y_coord("mid") - 3.0
            y2 = _y_coord("mid") - 3.0

        x1 = xs[i] + 22.0
        x2 = xs[i + 1] - 22.0
        if x2 > x1 + 8.0:
            parts.append(
                f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                f'stroke="#1E293B" stroke-width="1.35" marker-end="url(#bbt-arrow)"/>'
            )

    parts.append("</svg>")
    return "\n".join(parts)


def _wrap_tkz_math(raw: str) -> str:
    s = raw.strip()
    if not s:
        return ""
    if s.startswith("$") and s.endswith("$"):
        inner = s
    else:
        inner = f"${s}$"
    if "," in inner:
        return f"{{{inner}}}"
    return inner


def _tkz_var_token(
    pt: VariationPoint,
    idx: int,
    spec: VariationTableSpec,
) -> str:
    has_hatch_after = idx < len(spec.interval_signs) and spec.interval_signs[idx] == "h"
    hatch_suffix = "H" if has_hatch_after else ""

    if pt.y_pos == "d_both":
        l_sign = "-" if pt.y_left_pos == "bot" else "+"
        r_sign = "+" if pt.y_right_pos == "top" else "-"
        l_txt = _wrap_tkz_math(pt.y_left or "")
        r_txt = _wrap_tkz_math(pt.y_right or "")
        return f"{l_sign}D{r_sign}{hatch_suffix}/ {l_txt} / {r_txt}"

    if pt.y_pos == "top":
        return f"+{hatch_suffix}/ {_wrap_tkz_math(pt.y_text)}"
    if pt.y_pos == "bot":
        return f"-{hatch_suffix}/ {_wrap_tkz_math(pt.y_text)}"

    # mid
    if not pt.y_text.strip():
        return "R/"
    sign = "-"
    if idx < len(spec.interval_signs) and spec.interval_signs[idx] == "-":
        sign = "+"
    return f"{sign}{hatch_suffix}/ {_wrap_tkz_math(pt.y_text)}"


def render_variation_table_tkz_tab(spec: VariationTableSpec) -> str:
    """Render a VariationTableSpec into tkz-tab LaTeX compatible with fontspec."""
    pts = spec.points
    n = len(pts)
    rows_hdr = [f"{_wrap_tkz_math(spec.x_label)}/0.8"]
    if spec.show_deriv_row:
        rows_hdr.append(f"{_wrap_tkz_math(spec.deriv_label)}/0.8")
    rows_hdr.append(f"{_wrap_tkz_math(spec.func_label)}/2.2")

    x_cols = [_wrap_tkz_math(pt.x) for pt in pts]
    hdr_arg = ", ".join(rows_hdr)
    x_arg = ", ".join(x_cols)
    init_cmd = rf"\tkzTabInit[lgt=1.8,espcl=2.2]{{{hdr_arg}}}{{{x_arg}}}"
    lines: list[str] = [
        r"\begin{tikzpicture}",
        init_cmd,
    ]

    if spec.show_deriv_row:
        slots: list[str] = []
        for i, pt in enumerate(pts):
            if pt.deriv_mark == "0":
                slots.append("z")
            elif pt.deriv_mark == "d":
                slots.append("d")
            elif i == 0 or i == n - 1:
                slots.append("")
            else:
                slots.append("t")
            if i < n - 1:
                sign = spec.interval_signs[i]
                slots.append(sign if sign in ("+", "-", "h") else "")
        lines.append(r"\tkzTabLine{" + ", ".join(slots) + "}")

    var_tokens = [_tkz_var_token(pt, i, spec) for i, pt in enumerate(pts)]
    lines.append(r"\tkzTabVar{" + ", ".join(var_tokens) + "}")
    lines.append(r"\end{tikzpicture}")
    return "\n".join(lines)

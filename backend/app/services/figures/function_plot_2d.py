"""2D Function Plot SVG and pgfplots LaTeX generators using safe expr_parser."""

from __future__ import annotations

import math
from xml.sax.saxutils import escape

from app.schemas.figures import FunctionPlot2DSpec
from app.services.figures.expr_parser import compile_math_expr, to_pgfplots_expr


def _fmt_vn_num(val: float) -> str:
    if abs(val) < 1e-9:
        return "0"
    if abs(val - round(val)) < 1e-9:
        return str(int(round(val)))
    text = f"{val:.2f}".rstrip("0").rstrip(".")
    return text.replace(".", ",")


def _strip_math_dollars(text: str) -> str:
    s = text.strip()
    if s.startswith("$$") and s.endswith("$$") and len(s) >= 4:
        return s[2:-2].strip()
    if s.startswith("$") and s.endswith("$") and len(s) >= 2:
        return s[1:-1].strip()
    return s


def _hex_no_hash(color: str) -> str:
    cleaned = color.strip().lstrip("#")
    if len(cleaned) == 6 and all(c in "0123456789abcdefABCDEF" for c in cleaned):
        return cleaned.upper()
    return "1D4ED8"


def render_function_plot_svg(spec: FunctionPlot2DSpec) -> str:
    """Render a FunctionPlot2DSpec into a clipped standalone SVG using safe math eval."""
    w = max(240, spec.width_px)
    h = max(180, spec.height_px)
    pad_l, pad_r, pad_t, pad_b = 38.0, 26.0, 26.0, 32.0
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    x_span = spec.x_max - spec.x_min
    y_span = spec.y_max - spec.y_min

    def to_px(x: float) -> float:
        return pad_l + ((x - spec.x_min) / x_span) * plot_w

    def to_py(y: float) -> float:
        return pad_t + ((spec.y_max - y) / y_span) * plot_h

    parts: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" font-family="serif" font-size="12">'
        ),
        "<defs>",
        (
            '<clipPath id="plot-clip">'
            f'<rect x="{pad_l:.1f}" y="{pad_t:.1f}" '
            f'width="{plot_w:.1f}" height="{plot_h:.1f}"/>'
            "</clipPath>"
        ),
        (
            '<marker id="axis-arrow" markerWidth="8" markerHeight="6" '
            'refX="7" refY="3" orient="auto">'
            '<path d="M0,0 L8,3 L0,6 Z" fill="#0F172A"/>'
            "</marker>"
        ),
        "</defs>",
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="#FFFFFF"/>',
    ]

    # Grid lines
    if spec.show_grid:
        gx = math.ceil(spec.x_min / spec.x_step) * spec.x_step
        while gx <= spec.x_max + 1e-9:
            px = to_px(gx)
            parts.append(
                f'<line x1="{px:.1f}" y1="{pad_t:.1f}" x2="{px:.1f}" y2="{h - pad_b:.1f}" '
                f'stroke="#E2E8F0" stroke-width="1"/>'
            )
            gx += spec.x_step
        gy = math.ceil(spec.y_min / spec.y_step) * spec.y_step
        while gy <= spec.y_max + 1e-9:
            py = to_py(gy)
            parts.append(
                f'<line x1="{pad_l:.1f}" y1="{py:.1f}" x2="{w - pad_r:.1f}" y2="{py:.1f}" '
                f'stroke="#E2E8F0" stroke-width="1"/>'
            )
            gy += spec.y_step

    # Axes Ox / Oy
    ox_y = to_py(0.0) if spec.y_min <= 0 <= spec.y_max else (h - pad_b)
    oy_x = to_px(0.0) if spec.x_min <= 0 <= spec.x_max else pad_l

    parts.append(
        f'<line x1="{pad_l:.1f}" y1="{ox_y:.1f}" x2="{w - pad_r + 10:.1f}" y2="{ox_y:.1f}" '
        f'stroke="#0F172A" stroke-width="1.3" marker-end="url(#axis-arrow)"/>'
    )
    parts.append(
        f'<line x1="{oy_x:.1f}" y1="{h - pad_b:.1f}" x2="{oy_x:.1f}" y2="{pad_t - 10:.1f}" '
        f'stroke="#0F172A" stroke-width="1.3" marker-end="url(#axis-arrow)"/>'
    )
    parts.append(
        f'<text x="{w - pad_r + 14:.1f}" y="{ox_y + 4:.1f}" font-style="italic" '
        f'fill="#0F172A">{escape(_strip_math_dollars(spec.x_label))}</text>'
    )
    parts.append(
        f'<text x="{oy_x + 7:.1f}" y="{pad_t - 6:.1f}" font-style="italic" '
        f'fill="#0F172A">{escape(_strip_math_dollars(spec.y_label))}</text>'
    )
    if spec.x_min <= 0 <= spec.x_max and spec.y_min <= 0 <= spec.y_max:
        parts.append(
            f'<text x="{oy_x - 12:.1f}" y="{ox_y + 14:.1f}" font-style="italic" '
            f'fill="#0F172A">O</text>'
        )

    # Ticks
    if spec.show_ticks:
        tx = math.ceil(spec.x_min / spec.x_step) * spec.x_step
        while tx <= spec.x_max + 1e-9:
            if abs(tx) > 1e-9:
                px = to_px(tx)
                parts.append(
                    f'<line x1="{px:.1f}" y1="{ox_y - 3:.1f}" x2="{px:.1f}" y2="{ox_y + 3:.1f}" '
                    f'stroke="#0F172A" stroke-width="1"/>'
                )
                parts.append(
                    f'<text x="{px:.1f}" y="{ox_y + 15:.1f}" text-anchor="middle" '
                    f'fill="#475569" font-size="10">{escape(_fmt_vn_num(tx))}</text>'
                )
            tx += spec.x_step
        ty = math.ceil(spec.y_min / spec.y_step) * spec.y_step
        while ty <= spec.y_max + 1e-9:
            if abs(ty) > 1e-9:
                py = to_py(ty)
                parts.append(
                    f'<line x1="{oy_x - 3:.1f}" y1="{py:.1f}" x2="{oy_x + 3:.1f}" y2="{py:.1f}" '
                    f'stroke="#0F172A" stroke-width="1"/>'
                )
                parts.append(
                    f'<text x="{oy_x - 6:.1f}" y="{py + 4:.1f}" text-anchor="end" '
                    f'fill="#475569" font-size="10">{escape(_fmt_vn_num(ty))}</text>'
                )
            ty += spec.y_step

    # Clipped plot primitives
    parts.append('<g clip-path="url(#plot-clip)">')

    vert_asymptotes: list[float] = []
    for asym in spec.asymptotes:
        col = escape(asym.color or "#DC2626")
        if asym.kind == "vertical" and asym.value is not None:
            vert_asymptotes.append(asym.value)
            px = to_px(asym.value)
            parts.append(
                f'<line x1="{px:.1f}" y1="{pad_t:.1f}" x2="{px:.1f}" y2="{h - pad_b:.1f}" '
                f'stroke="{col}" stroke-width="1.2" stroke-dasharray="5 4"/>'
            )
        elif asym.kind == "horizontal" and asym.value is not None:
            py = to_py(asym.value)
            parts.append(
                f'<line x1="{pad_l:.1f}" y1="{py:.1f}" x2="{w - pad_r:.1f}" y2="{py:.1f}" '
                f'stroke="{col}" stroke-width="1.2" stroke-dasharray="5 4"/>'
            )
        elif asym.kind == "oblique" and asym.slope is not None and asym.intercept is not None:
            y1 = asym.slope * spec.x_min + asym.intercept
            y2 = asym.slope * spec.x_max + asym.intercept
            parts.append(
                f'<line x1="{to_px(spec.x_min):.1f}" y1="{to_py(y1):.1f}" '
                f'x2="{to_px(spec.x_max):.1f}" y2="{to_py(y2):.1f}" '
                f'stroke="{col}" stroke-width="1.2" stroke-dasharray="5 4"/>'
            )

    for hline in spec.horizontal_lines:
        py = to_py(hline.y)
        dash_attr = ' stroke-dasharray="5 4"' if hline.dashed else ""
        parts.append(
            f'<line x1="{pad_l:.1f}" y1="{py:.1f}" x2="{w - pad_r:.1f}" y2="{py:.1f}" '
            f'stroke="{escape(hline.color)}" stroke-width="1.3"{dash_attr}/>'
        )
        if hline.label:
            parts.append(
                f'<text x="{w - pad_r - 6:.1f}" y="{py - 5:.1f}" text-anchor="end" '
                f'fill="{escape(hline.color)}" font-size="11">{escape(hline.label)}</text>'
            )

    # Sample curves and split across vertical asymptotes / NaN / steep jumps
    samples = 400
    jump_threshold = y_span * 0.65
    y_lo_bound = spec.y_min - y_span * 1.5
    y_hi_bound = spec.y_max + y_span * 1.5

    for curve in spec.curves:
        fn = compile_math_expr(curve.expr)
        d_min = max(spec.x_min, curve.domain_min) if curve.domain_min is not None else spec.x_min
        d_max = min(spec.x_max, curve.domain_max) if curve.domain_max is not None else spec.x_max
        if d_min >= d_max:
            continue

        segments: list[list[tuple[float, float]]] = []
        current_seg: list[tuple[float, float]] = []
        prev_x: float | None = None
        prev_y: float | None = None

        for step_idx in range(samples + 1):
            xv = d_min + ((d_max - d_min) * step_idx / samples)
            yv = fn(xv)
            crosses_asym = prev_x is not None and any(
                (prev_x - av) * (xv - av) <= 0 for av in vert_asymptotes
            )
            valid = math.isfinite(yv) and y_lo_bound <= yv <= y_hi_bound
            steep_jump = (
                valid
                and prev_y is not None
                and abs(yv - prev_y) > jump_threshold
                and (yv * prev_y <= 0 or abs(yv - prev_y) > y_span)
            )
            if not valid or crosses_asym or steep_jump:
                if len(current_seg) >= 2:
                    segments.append(current_seg)
                current_seg = [(to_px(xv), to_py(yv))] if valid else []
            else:
                current_seg.append((to_px(xv), to_py(yv)))
            prev_x = xv
            prev_y = yv if valid else None

        if len(current_seg) >= 2:
            segments.append(current_seg)

        dash_attr = ' stroke-dasharray="6 4"' if curve.dashed else ""
        col = escape(curve.color)
        for seg in segments:
            pts_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in seg)
            parts.append(
                f'<polyline fill="none" stroke="{col}" stroke-width="{curve.stroke_width:.1f}"'
                f'{dash_attr} points="{pts_str}"/>'
            )

        if curve.label:
            lx = curve.label_x if curve.label_x is not None else (d_min + d_max) * 0.72
            ly = fn(lx)
            if math.isfinite(ly) and spec.y_min <= ly <= spec.y_max:
                parts.append(
                    f'<text x="{to_px(lx) + 6:.1f}" y="{to_py(ly) - 6:.1f}" '
                    f'fill="{col}" font-size="11">'
                    f"{escape(_strip_math_dollars(curve.label))}</text>"
                )

    parts.append("</g>")

    # Key points & axis projections (outside clip so labels remain legible)
    for pt in spec.points:
        px = to_px(pt.x)
        py = to_py(pt.y)
        col = escape(pt.color)
        if pt.project_axes:
            parts.append(
                f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px:.1f}" y2="{ox_y:.1f}" '
                f'stroke="#64748B" stroke-dasharray="3 3" stroke-width="1"/>'
            )
            parts.append(
                f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{oy_x:.1f}" y2="{py:.1f}" '
                f'stroke="#64748B" stroke-dasharray="3 3" stroke-width="1"/>'
            )
        fill = col if pt.filled else "#FFFFFF"
        parts.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.6" fill="{fill}" '
            f'stroke="{col}" stroke-width="1.5"/>'
        )
        if pt.label:
            parts.append(
                f'<text x="{px + 6:.1f}" y="{py - 6:.1f}" fill="{col}" font-size="11">'
                f"{escape(_strip_math_dollars(pt.label))}</text>"
            )
        if pt.x_tick_label:
            parts.append(
                f'<text x="{px:.1f}" y="{ox_y + 15:.1f}" text-anchor="middle" '
                f'fill="#0F172A" font-size="10">'
                f"{escape(_strip_math_dollars(pt.x_tick_label))}</text>"
            )
        if pt.y_tick_label:
            parts.append(
                f'<text x="{oy_x - 6:.1f}" y="{py + 4:.1f}" text-anchor="end" '
                f'fill="#0F172A" font-size="10">'
                f"{escape(_strip_math_dollars(pt.y_tick_label))}</text>"
            )

    parts.append("</svg>")
    return "\n".join(parts)


def render_function_plot_pgfplots(spec: FunctionPlot2DSpec) -> str:
    """Render FunctionPlot2DSpec into pgfplots TikZ code with trig format=rad."""
    y_span = spec.y_max - spec.y_min
    y_lo = spec.y_min - 2.0 * y_span
    y_hi = spec.y_max + 2.0 * y_span
    width_cm = max(5.0, min(14.0, spec.width_px / 52.0))
    height_cm = max(4.0, min(11.0, spec.height_px / 52.0))

    lines: list[str] = [r"\begin{tikzpicture}"]
    color_defs: dict[str, str] = {}

    def color_name(hex_color: str) -> str:
        clean = _hex_no_hash(hex_color)
        if clean not in color_defs:
            cname = f"qplotC{len(color_defs)}"
            color_defs[clean] = cname
            lines.append(rf"\definecolor{{{cname}}}{{HTML}}{{{clean}}}")
        return color_defs[clean]

    # Pre-register colors
    curve_colors = [color_name(c.color) for c in spec.curves]
    asym_colors = [color_name(a.color) for a in spec.asymptotes]
    hline_colors = [color_name(h.color) for h in spec.horizontal_lines]
    pt_colors = [color_name(p.color) for p in spec.points]

    axis_opts = [
        "trig format=rad",
        "axis lines=middle",
        f"width={width_cm:.2f}cm",
        f"height={height_cm:.2f}cm",
        f"xmin={spec.x_min:g}",
        f"xmax={spec.x_max:g}",
        f"ymin={spec.y_min:g}",
        f"ymax={spec.y_max:g}",
        f"xlabel={{${_strip_math_dollars(spec.x_label)}$}}",
        f"ylabel={{${_strip_math_dollars(spec.y_label)}$}}",
        f"restrict y to domain={y_lo:g}:{y_hi:g}",
        "unbounded coords=jump",
        "clip=true",
    ]
    if spec.show_grid:
        axis_opts.append("grid=major")
        axis_opts.append("grid style={gray!25}")
    if spec.show_ticks:
        axis_opts.append(f"xtick distance={spec.x_step:g}")
        axis_opts.append(f"ytick distance={spec.y_step:g}")
    else:
        axis_opts.extend(["xtick=\\empty", "ytick=\\empty"])

    lines.append(r"\begin{axis}[" + ", ".join(axis_opts) + "]")

    for idx, curve in enumerate(spec.curves):
        d_min = max(spec.x_min, curve.domain_min) if curve.domain_min is not None else spec.x_min
        d_max = min(spec.x_max, curve.domain_max) if curve.domain_max is not None else spec.x_max
        if d_min >= d_max:
            continue
        pgf_expr = to_pgfplots_expr(curve.expr)
        style = "dashed" if curve.dashed else "solid"
        cname = curve_colors[idx]
        lines.append(
            rf"\addplot[domain={d_min:g}:{d_max:g}, samples=220, no marks, "
            rf"color={cname}, {style}, line width={curve.stroke_width * 0.6:.2f}pt] "
            rf"{{{pgf_expr}}};"
        )

    for idx, asym in enumerate(spec.asymptotes):
        cname = asym_colors[idx]
        if asym.kind == "vertical" and asym.value is not None:
            v = asym.value
            lines.append(
                rf"\draw[dashed, color={cname}, line width=0.8pt] "
                rf"(axis cs:{v:g},{spec.y_min:g}) -- (axis cs:{v:g},{spec.y_max:g});"
            )
        elif asym.kind == "horizontal" and asym.value is not None:
            v = asym.value
            lines.append(
                rf"\draw[dashed, color={cname}, line width=0.8pt] "
                rf"(axis cs:{spec.x_min:g},{v:g}) -- (axis cs:{spec.x_max:g},{v:g});"
            )
        elif asym.kind == "oblique" and asym.slope is not None and asym.intercept is not None:
            lines.append(
                rf"\addplot[domain={spec.x_min:g}:{spec.x_max:g}, samples=2, no marks, "
                rf"dashed, color={cname}, line width=0.8pt] "
                rf"{{{asym.slope:g}*x + ({asym.intercept:g})}};"
            )

    for idx, hline in enumerate(spec.horizontal_lines):
        cname = hline_colors[idx]
        style = "dashed" if hline.dashed else "solid"
        lines.append(
            rf"\draw[{style}, color={cname}, line width=0.8pt] "
            rf"(axis cs:{spec.x_min:g},{hline.y:g}) -- (axis cs:{spec.x_max:g},{hline.y:g});"
        )

    for idx, pt in enumerate(spec.points):
        cname = pt_colors[idx]
        if pt.project_axes:
            lines.append(
                rf"\draw[dashed, gray, line width=0.6pt] "
                rf"(axis cs:{pt.x:g},{pt.y:g}) -- (axis cs:{pt.x:g},0);"
            )
            lines.append(
                rf"\draw[dashed, gray, line width=0.6pt] "
                rf"(axis cs:{pt.x:g},{pt.y:g}) -- (axis cs:0,{pt.y:g});"
            )
        fill_opt = f"fill={cname}" if pt.filled else "fill=white"
        lines.append(
            rf"\draw[color={cname}, {fill_opt}] (axis cs:{pt.x:g},{pt.y:g}) circle (1.8pt);"
        )
        if pt.label:
            lines.append(
                rf"\node[above right, font=\footnotesize, color={cname}] "
                rf"at (axis cs:{pt.x:g},{pt.y:g}) {{{pt.label}}};"
            )

    lines.append(r"\end{axis}")
    lines.append(r"\end{tikzpicture}")
    return "\n".join(lines)

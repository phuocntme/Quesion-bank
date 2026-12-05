"""XeLaTeX document, booklet, and .tex/.zip archive builder."""

from __future__ import annotations

import io
import re
import zipfile
from typing import Any

from PIL import Image

from app.schemas.figures import FunctionPlot2DSpec, VariationTableSpec
from app.services.export.font_map import resolve_font_family
from app.services.export.latex_escape import escape_latex_text, normalize_math_unicode
from app.services.export.models import (
    ExportAssetData,
    ExportBranding,
    ExportCollectionData,
    ExportExam,
    ExportQuestion,
)
from app.services.export.toolchain import assert_safe_latex
from app.services.figures.function_plot_2d import render_function_plot_pgfplots
from app.services.figures.variation_table import render_variation_table_tkz_tab

_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
_THIN_SPACES_RE = re.compile(r"[\u2002\u2003\u2009\u202f]")


def _is_escaped(text: str, idx: int) -> bool:
    backslashes = 0
    pos = idx - 1
    while pos >= 0 and text[pos] == "\\":
        backslashes += 1
        pos -= 1
    return (backslashes % 2) == 1


def _has_balanced_braces(text: str) -> bool:
    depth = 0
    for idx, ch in enumerate(text):
        if ch == "{" and not _is_escaped(text, idx):
            depth += 1
        elif ch == "}" and not _is_escaped(text, idx):
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def _sanitize_math_body(body: str) -> str:
    cleaned = normalize_math_unicode(body)
    cleaned = _ZERO_WIDTH_RE.sub("", cleaned)
    cleaned = _THIN_SPACES_RE.sub(" ", cleaned)
    # Escape unescaped % or # inside math spans so XeLaTeX does not treat % as comment
    out: list[str] = []
    for idx, ch in enumerate(cleaned):
        if ch in ("%", "#") and not _is_escaped(cleaned, idx):
            out.append("\\" + ch)
        else:
            out.append(ch)
    result = "".join(out)
    if not _has_balanced_braces(result):
        # Balance extra closing/opening braces gently instead of failing entire PDF
        diff = 0
        safe_chars: list[str] = []
        for idx, ch in enumerate(result):
            if ch == "{" and not _is_escaped(result, idx):
                diff += 1
                safe_chars.append(ch)
            elif ch == "}" and not _is_escaped(result, idx):
                if diff > 0:
                    diff -= 1
                    safe_chars.append(ch)
            else:
                safe_chars.append(ch)
        if diff > 0:
            safe_chars.append("}" * diff)
        result = "".join(safe_chars)
    return result


def _render_rich_text(raw: str, *, allow_par: bool = True) -> str:
    """Escape plain text while normalizing Unicode inside preserved math spans."""
    if not raw:
        return ""
    text = _ZERO_WIDTH_RE.sub("", raw)
    text = _THIN_SPACES_RE.sub(" ", text)
    escaped = escape_latex_text(text)

    # Walk escaped string and sanitize math spans ($...$, $$...$$, \(...\), \[...\])
    out: list[str] = []
    i = 0
    n = len(escaped)
    while i < n:
        if escaped[i] == "$" and not _is_escaped(escaped, i):
            is_disp = i + 1 < n and escaped[i + 1] == "$"
            step = 2 if is_disp else 1
            j = i + step
            found = -1
            while j < n:
                if escaped[j] == "$" and not _is_escaped(escaped, j):
                    if is_disp:
                        if j + 1 < n and escaped[j + 1] == "$":
                            found = j
                            break
                    else:
                        found = j
                        break
                j += 1
            if found != -1:
                body = _sanitize_math_body(escaped[i + step : found])
                if is_disp and allow_par:
                    out.append(f"\\[{body}\\]")
                elif is_disp:
                    out.append(f"${body}$")
                else:
                    out.append(f"${body}$")
                i = found + step
                continue
        if escaped[i : i + 2] in (r"\(", r"\[") and not _is_escaped(escaped, i):
            closing = r"\)" if escaped[i + 1] == "(" else r"\]"
            j = i + 2
            found = -1
            while j + 1 < n:
                if escaped[j : j + 2] == closing and not _is_escaped(escaped, j):
                    found = j
                    break
                j += 1
            if found != -1:
                body = _sanitize_math_body(escaped[i + 2 : found])
                if closing == r"\]" and not allow_par:
                    out.append(f"${body}$")
                else:
                    out.append(escaped[i : i + 2] + body + closing)
                i = found + 2
                continue
        out.append(escaped[i])
        i += 1

    rendered = "".join(out)
    if allow_par:
        lines = [ln.strip() for ln in rendered.splitlines()]
        return "\n\n".join(ln for ln in lines if ln)
    return " ".join(ln.strip() for ln in rendered.splitlines() if ln.strip())


def _fmt_vn_num(val: float) -> str:
    if abs(val - round(val)) < 1e-9:
        return str(int(round(val)))
    return f"{val:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _hex_no_hash(color: str, fallback: str) -> str:
    clean = (color or "").strip().lstrip("#")
    if len(clean) == 6 and all(c in "0123456789abcdefABCDEF" for c in clean):
        return clean.upper()
    return fallback


def _safe_ascii_key(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "", raw)
    return cleaned[:48] or "asset"


def _render_grouped_stats_table(block: dict[str, Any]) -> str:
    orientation = block.get("orientation", "horizontal")
    group_header = _render_rich_text(str(block.get("group_header", "Nhóm")), allow_par=False)
    groups = block.get("groups", [])
    series = block.get("series", [])
    value_kind = block.get("value_kind", "frequency")
    default_suffix = "%" if value_kind == "relative_frequency_pct" else ""
    unit_suffix = str(block.get("unit_suffix") or default_suffix)
    summary_col_header = str(block.get("summary_col_header", "")).strip()
    show_midpoints = bool(block.get("show_midpoints", False))
    midpoints = block.get("midpoints")
    show_cumulative = bool(block.get("show_cumulative", False))

    if not groups:
        return ""

    if show_midpoints and not midpoints:
        midpoints = [(float(g.get("lower", 0)) + float(g.get("upper", 0))) / 2.0 for g in groups]

    def fmt_val(v: Any) -> str:
        if isinstance(v, (int, float)):
            return f"{_fmt_vn_num(float(v))}{escape_latex_text(unit_suffix)}"
        return _render_rich_text(str(v), allow_par=False)

    rows_tex: list[str] = []
    if orientation == "vertical":
        cols: list[str] = [group_header]
        if show_midpoints:
            cols.append("Giá trị đại diện")
        for s in series:
            cols.append(_render_rich_text(str(s.get("label", "")), allow_par=False))
            if show_cumulative:
                s_lbl = _render_rich_text(str(s.get("label", "")), allow_par=False)
                cols.append(f"Tích lũy ({s_lbl})" if len(series) > 1 else "Tần số tích lũy")

        col_spec = "|l|" + "c|" * (len(cols) - 1)
        rows_tex.append(r"\hline")
        rows_tex.append(" & ".join(rf"\textbf{{{c}}}" for c in cols) + r" \\ \hline")

        running = [0.0 for _ in series]
        for g_idx, grp in enumerate(groups):
            r_cells = [_render_rich_text(str(grp.get("label", "")), allow_par=False)]
            if show_midpoints and midpoints and g_idx < len(midpoints):
                r_cells.append(_fmt_vn_num(float(midpoints[g_idx])))
            for s_idx, s in enumerate(series):
                vals = s.get("values", [])
                val = vals[g_idx] if g_idx < len(vals) else ""
                r_cells.append(fmt_val(val))
                if show_cumulative:
                    if isinstance(val, (int, float)):
                        running[s_idx] += float(val)
                        r_cells.append(fmt_val(running[s_idx]))
                    else:
                        r_cells.append("")
            rows_tex.append(" & ".join(r_cells) + r" \\ \hline")

        if any(s.get("summary_label") for s in series):
            sum_hdr = _render_rich_text(summary_col_header or "Tổng", allow_par=False)
            sum_cells = [rf"\textbf{{{sum_hdr}}}"]
            if show_midpoints:
                sum_cells.append("")
            for s in series:
                sum_lbl = _render_rich_text(str(s.get("summary_label") or ""), allow_par=False)
                sum_cells.append(sum_lbl)
                if show_cumulative:
                    sum_cells.append("")
            rows_tex.append(" & ".join(sum_cells) + r" \\ \hline")
    else:
        has_summary = bool(summary_col_header) or any(s.get("summary_label") for s in series)
        hdr_cells = [group_header] + [
            _render_rich_text(str(g.get("label", "")), allow_par=False) for g in groups
        ]
        if has_summary:
            hdr_cells.append(_render_rich_text(summary_col_header or "Tổng", allow_par=False))
        col_spec = "|l|" + "c|" * (len(hdr_cells) - 1)
        rows_tex.append(r"\hline")
        rows_tex.append(" & ".join(rf"\textbf{{{c}}}" for c in hdr_cells) + r" \\ \hline")

        if show_midpoints and midpoints:
            m_cells = ["Giá trị đại diện"] + [
                _fmt_vn_num(float(m)) for m in midpoints[: len(groups)]
            ]
            if has_summary:
                m_cells.append("")
            rows_tex.append(" & ".join(m_cells) + r" \\ \hline")

        for s in series:
            vals = s.get("values", [])
            s_cells = [_render_rich_text(str(s.get("label", "")), allow_par=False)]
            for g_idx in range(len(groups)):
                val = vals[g_idx] if g_idx < len(vals) else ""
                s_cells.append(fmt_val(val))
            if has_summary:
                sum_lbl = _render_rich_text(str(s.get("summary_label") or ""), allow_par=False)
                s_cells.append(sum_lbl)
            rows_tex.append(" & ".join(s_cells) + r" \\ \hline")

            if show_cumulative:
                s_lbl = _render_rich_text(str(s.get("label", "")), allow_par=False)
                c_title = f"Tích lũy ({s_lbl})" if len(series) > 1 else "Tần số tích lũy"
                c_cells = [c_title]
                acc = 0.0
                for g_idx in range(len(groups)):
                    val = vals[g_idx] if g_idx < len(vals) else 0
                    if isinstance(val, (int, float)):
                        acc += float(val)
                        c_cells.append(fmt_val(acc))
                    else:
                        c_cells.append("")
                if has_summary:
                    c_cells.append("")
                rows_tex.append(" & ".join(c_cells) + r" \\ \hline")

    col_count = col_spec.count("c") + 1
    body = "\n".join(rows_tex)
    inner = (
        f"{{\\renewcommand{{\\arraystretch}}{{1.25}}\n"
        f"\\begin{{tabular}}{{{col_spec}}}\n"
        f"{body}\n"
        f"\\end{{tabular}}}}"
    )
    if col_count > 7:
        inner = rf"\resizebox{{\linewidth}}{{!}}{{{inner}}}"
    return f"\\begin{{center}}\n\\small\n{inner}\n\\end{{center}}"


def _render_generic_table(block: dict[str, Any]) -> str:
    headers = block.get("headers", [])
    rows = block.get("rows", [])
    alignments = block.get("alignments") or []
    col_count = max(len(headers), max((len(r) for r in rows), default=0))
    if col_count == 0:
        return ""

    align_map = {"left": "l", "center": "c", "right": "r"}
    specs = [
        align_map.get(alignments[i] if i < len(alignments) else "center", "c")
        for i in range(col_count)
    ]
    col_spec = "|" + "|".join(specs) + "|"
    lines = [r"\hline"]
    if headers:
        padded_hdr: list[str] = []
        for i in range(col_count):
            cell_raw = str(headers[i]) if i < len(headers) else ""
            padded_hdr.append(rf"\textbf{{{_render_rich_text(cell_raw, allow_par=False)}}}")
        lines.append(" & ".join(padded_hdr) + r" \\ \hline")
    for row in rows:
        padded_row = [
            _render_rich_text(str(row[i]) if i < len(row) else "", allow_par=False)
            for i in range(col_count)
        ]
        lines.append(" & ".join(padded_row) + r" \\ \hline")

    inner = (
        f"{{\\renewcommand{{\\arraystretch}}{{1.2}}\n"
        f"\\begin{{tabular}}{{{col_spec}}}\n" + "\n".join(lines) + "\n\\end{tabular}}"
    )
    if col_count > 6:
        inner = rf"\resizebox{{\linewidth}}{{!}}{{{inner}}}"
    return f"\\begin{{center}}\n\\small\n{inner}\n\\end{{center}}"


def _prepare_raster_or_svg_asset(
    asset: ExportAssetData,
    asset_files: dict[str, bytes],
) -> tuple[str, bool]:
    """Register image/svg asset bytes in asset_files and return (latex_include_path, is_svg)."""
    key_base = _safe_ascii_key(asset.sha256 or asset.id)
    if asset.kind == "svg" or (asset.ext or "").lower() == "svg":
        svg_bytes = asset.rendered_svg_bytes or asset.file_bytes
        if not svg_bytes and asset.source_code:
            svg_bytes = asset.source_code.encode("utf-8")
        if not svg_bytes:
            return "", False
        rel_svg = f"assets/img_{key_base}.svg"
        asset_files.setdefault(rel_svg, svg_bytes)
        # Include without extension so XeLaTeX automatically resolves img_<key>.pdf
        return f"assets/img_{key_base}", True

    raw = asset.file_bytes
    if not raw:
        return "", False
    ext = (asset.ext or "png").lstrip(".").lower()
    if ext not in ("png", "jpg", "jpeg", "pdf"):
        try:
            with Image.open(io.BytesIO(raw)) as img:
                buf = io.BytesIO()
                img.convert("RGBA").save(buf, format="PNG")
                raw = buf.getvalue()
                ext = "png"
        except Exception:
            return "", False
    rel_path = f"assets/img_{key_base}.{ext}"
    asset_files.setdefault(rel_path, raw)
    return rel_path, False


def _render_figure_block(
    block: dict[str, Any],
    assets_map: dict[str, ExportAssetData],
    asset_files: dict[str, bytes],
    *,
    inside_immini: bool = False,
) -> str:
    asset_id = str(block.get("asset_id") or "")
    asset_sha = str(block.get("asset_sha256") or "")
    asset = assets_map.get(asset_id) or assets_map.get(asset_sha)
    kind = block.get("asset_kind") or (asset.kind if asset else None)
    spec_json = block.get("spec_json") or (asset.spec_json if asset else None)
    caption = str(block.get("caption") or (asset.caption if asset else "") or "").strip()

    body = ""
    if kind == "variation_table" and isinstance(spec_json, dict):
        spec = VariationTableSpec.model_validate(spec_json)
        tkz_code = render_variation_table_tkz_tab(spec)
        assert_safe_latex(tkz_code)
        body = tkz_code
    elif kind == "function_plot_2d" and isinstance(spec_json, dict):
        spec = FunctionPlot2DSpec.model_validate(spec_json)
        pgf_code = render_function_plot_pgfplots(spec)
        assert_safe_latex(pgf_code)
        body = pgf_code
    elif kind == "tikz" and asset and asset.source_code:
        assert_safe_latex(asset.source_code)
        body = asset.source_code.strip()
    elif asset is not None:
        inc_path, _ = _prepare_raster_or_svg_asset(asset, asset_files)
        if inc_path:
            if inside_immini:
                size_opt = r"width=\linewidth,height=5.5cm,keepaspectratio"
            elif block.get("width_cm"):
                wcm = min(float(block["width_cm"]), 14.0)
                size_opt = f"width={wcm:.2f}cm,keepaspectratio"
            elif block.get("width_ratio"):
                wr = min(float(block["width_ratio"]), 0.92)
                size_opt = rf"width={wr:.2f}\linewidth,keepaspectratio"
            elif asset.width_cm:
                wcm = min(float(asset.width_cm), 14.0)
                size_opt = f"width={wcm:.2f}cm,keepaspectratio"
            else:
                size_opt = r"width=0.52\linewidth,height=6.5cm,keepaspectratio"
            body = rf"\includegraphics[{size_opt}]{{{inc_path}}}"

    if not body:
        return r"\par\textit{[Hình ảnh không khả dụng]}\par"

    cap_tex = ""
    if caption:
        cap_body = _render_rich_text(caption, allow_par=False)
        cap_tex = f"\n\\\\[3pt]{{\\small\\itshape {cap_body}}}"

    if inside_immini:
        return body + cap_tex
    return f"\\begin{{center}}\n{body}{cap_tex}\n\\end{{center}}"


def _render_blocks(
    blocks: list[dict[str, Any]],
    assets_map: dict[str, ExportAssetData],
    asset_files: dict[str, bytes],
    *,
    allow_immini: bool = True,
    inline_only: bool = False,
    prefix: str = "",
) -> str:
    if not blocks:
        return prefix.strip()

    if allow_immini and not inline_only and len(blocks) > 1:
        right_idx: int | None = None
        for idx, b in enumerate(blocks):
            if b.get("type") == "figure_ref" and b.get("placement") == "right_beside":
                wr = b.get("width_ratio")
                if wr is None or float(wr) <= 0.45:
                    right_idx = idx
                    break
        if right_idx is not None:
            fig_block = blocks[right_idx]
            other_blocks = [b for idx, b in enumerate(blocks) if idx != right_idx]
            wr = float(fig_block.get("width_ratio") or 0.35)
            wr = max(0.20, min(0.45, wr))
            left_tex = _render_blocks(
                other_blocks,
                assets_map,
                asset_files,
                allow_immini=False,
                inline_only=False,
            )
            right_tex = _render_figure_block(
                fig_block,
                assets_map,
                asset_files,
                inside_immini=True,
            )
            return f"\\qbankimmini[{wr:.2f}]{{{prefix}{left_tex}}}{{{right_tex}}}"

    parts: list[str] = []
    for b in blocks:
        btype = b.get("type")
        if btype == "rich_text":
            txt = _render_rich_text(str(b.get("text", "")), allow_par=not inline_only)
            if txt:
                parts.append(txt)
        elif btype == "grouped_stats_table" and not inline_only:
            tbl = _render_grouped_stats_table(b)
            if tbl:
                parts.append(tbl)
        elif btype == "generic_table" and not inline_only:
            tbl = _render_generic_table(b)
            if tbl:
                parts.append(tbl)
        elif btype == "figure_ref":
            fig = _render_figure_block(b, assets_map, asset_files, inside_immini=False)
            if fig:
                parts.append(fig)
    sep = " " if inline_only else "\n\n"
    joined = sep.join(parts)
    if prefix:
        return f"\\noindent {prefix}{joined}".strip()
    return joined


def _is_simple_inline_blocks(blocks: list[dict[str, Any]]) -> bool:
    if not blocks:
        return True
    if any(b.get("type") != "rich_text" for b in blocks):
        return False
    return all("\n" not in str(b.get("text", "")).strip() for b in blocks)


def _render_question(
    q: ExportQuestion,
    exam: ExportExam,
    assets_map: dict[str, ExportAssetData],
    asset_files: dict[str, bytes],
    *,
    mode: str,
) -> str:
    lines: list[str] = []
    if q.question_type != "essay":
        lines.append(r"\needspace{6\baselineskip}")

    header = rf"\textbf{{Câu {q.number}.}}"
    if q.points is not None and q.question_type == "essay":
        header += f" \\textit{{({_fmt_vn_num(q.points)} điểm)}}"

    stem_tex = _render_blocks(
        q.stem_blocks,
        assets_map,
        asset_files,
        allow_immini=True,
        prefix=header + " ",
    )
    lines.append(stem_tex)

    payload = q.payload_json or {}
    show_sol = mode == "full_solution"

    if q.question_type == "mcq":
        options = payload.get("options", [])
        can_use_macro = len(options) == 4 and all(
            _is_simple_inline_blocks(opt.get("blocks", [])) for opt in options
        )
        rendered_opts: list[str] = []
        for opt in options:
            key = escape_latex_text(str(opt.get("key", "")))
            is_corr = bool(opt.get("is_correct"))
            opt_body = _render_blocks(
                opt.get("blocks", []),
                assets_map,
                asset_files,
                allow_immini=False,
                inline_only=can_use_macro,
            )
            if show_sol and is_corr:
                lbl = rf"\colorbox{{qbankAccent}}{{\textcolor{{white}}{{\textbf{{{key}.}}}}}}"
                rendered_opts.append(rf"{lbl} {{\color{{qbankAccent}}\bfseries {opt_body}}}")
            else:
                rendered_opts.append(rf"\textbf{{{key}.}} {opt_body}")

        if can_use_macro:
            lines.append(r"\qbankmcq{" + "}{".join(rendered_opts) + "}")
        else:
            lines.append(r"\begin{itemize}[leftmargin=1.5em]")
            for r_opt in rendered_opts:
                lines.append(rf"\item[] {r_opt}")
            lines.append(r"\end{itemize}")

    elif q.question_type == "true_false":
        stmts = payload.get("statements", [])
        if stmts:
            lines.append(r"\par\smallskip")
        for stmt in stmts:
            s_key = escape_latex_text(str(stmt.get("key", "")))
            s_body = _render_blocks(
                stmt.get("blocks", []), assets_map, asset_files, allow_immini=False
            )
            badge = ""
            if show_sol and stmt.get("is_true") is not None:
                if stmt["is_true"]:
                    badge = (
                        r"\hfill\colorbox{qbankAccent}"
                        r"{\textcolor{white}{\textbf{\footnotesize Đúng}}}"
                    )
                else:
                    badge = (
                        r"\hfill\colorbox{gray!20}"
                        r"{\textcolor{black}{\textbf{\footnotesize Sai}}}"
                    )
            lines.append(rf"\noindent\hspace*{{1em}}\textbf{{{s_key})}} {s_body} {badge}\par")
            if show_sol and stmt.get("explanation_blocks"):
                exp_tex = _render_blocks(
                    stmt["explanation_blocks"], assets_map, asset_files, allow_immini=True
                )
                if exp_tex:
                    lines.append(rf"\par\noindent\hspace*{{2em}}{{\itshape {exp_tex}\par}}")

    elif q.question_type == "short_answer":
        if show_sol:
            ans = str(payload.get("answer_display", "")).strip()
            chars = list(ans)
            box_count = max(exam.short_answer_max_cells, len(chars))
            padded = chars + [""] * (box_count - len(chars))
            boxes = " ".join(
                rf"\tikz[baseline=(b.base)]\node[draw=qbankAccent,line width=0.8pt,"
                rf"minimum size=6.2mm,inner sep=1pt,rounded corners=1pt](b)"
                rf"{{\textbf{{\textcolor{{qbankAccent}}{{\strut {escape_latex_text(ch)}}}}}}};"
                for ch in padded
            )
            lines.append(
                rf"\par\smallskip\noindent\textbf{{\textcolor{{qbankAccent}}{{Đáp án:}}}} "
                rf"{boxes}\par"
            )

    elif q.question_type == "essay":
        subs = payload.get("sub_questions", [])
        for sub in subs:
            s_key = escape_latex_text(str(sub.get("key", "")))
            pts = sub.get("points")
            pts_str = f" \\textit{{({_fmt_vn_num(float(pts))} điểm)}}" if pts is not None else ""
            prompt = _render_blocks(
                sub.get("prompt_blocks", []), assets_map, asset_files, allow_immini=True
            )
            lines.append(rf"\par\noindent\hspace*{{1em}}\textbf{{{s_key})}}{pts_str} {prompt}")
            if show_sol and sub.get("solution_blocks"):
                sub_sol = _render_blocks(
                    sub["solution_blocks"], assets_map, asset_files, allow_immini=True
                )
                if sub_sol:
                    lines.append(
                        rf"\par\noindent\hspace*{{1.5em}}\textcolor{{qbankAccent}}"
                        rf"{{\textbf{{Hướng dẫn:}}}} {sub_sol}"
                    )

    if show_sol and q.solution_blocks:
        sol_tex = _render_blocks(q.solution_blocks, assets_map, asset_files, allow_immini=True)
        if sol_tex:
            sol_prefix = r"\par\smallskip\noindent\textbf{\textcolor{qbankAccent}{Lời giải.}} "
            lines.append(f"{sol_prefix}{sol_tex}")

    lines.append(r"\medskip")
    return "\n".join(lines)


def _render_answer_key_section(exam: ExportExam) -> str:
    mcq_items: list[tuple[int, str]] = []
    tf_items: list[tuple[int, list[tuple[str, bool | None]]]] = []
    sa_items: list[tuple[int, str]] = []

    for sec in exam.sections:
        for q in sec.questions:
            payload = q.payload_json or {}
            if q.question_type == "mcq":
                corr = next(
                    (
                        str(o.get("key", ""))
                        for o in payload.get("options", [])
                        if o.get("is_correct")
                    ),
                    "—",
                )
                mcq_items.append((q.number, corr))
            elif q.question_type == "true_false":
                pairs = [
                    (str(s.get("key", "")), s.get("is_true")) for s in payload.get("statements", [])
                ]
                tf_items.append((q.number, pairs))
            elif q.question_type == "short_answer":
                ans = str(payload.get("answer_display", "")).strip() or "—"
                sa_items.append((q.number, ans))

    sec_heading = rf"\subsection*{{Bảng đáp án nhanh — {escape_latex_text(exam.title)}}}"
    blocks: list[str] = [sec_heading]

    if mcq_items:
        blocks.append(r"\textbf{Phần I. Trắc nghiệm nhiều phương án}")
        chunk_size = 12
        for start in range(0, len(mcq_items), chunk_size):
            chunk = mcq_items[start : start + chunk_size]
            col_spec = "|l|" + "c|" * len(chunk)
            hdr = " & ".join(str(num) for num, _ in chunk)
            vals = " & ".join(rf"\textbf{{{escape_latex_text(ans)}}}" for _, ans in chunk)
            blocks.append(
                "\\begin{center}\\small\n"
                f"\\begin{{tabular}}{{{col_spec}}}\\hline\n"
                f"\\textbf{{Câu}} & {hdr} \\\\ \\hline\n"
                f"\\textbf{{Chọn}} & {vals} \\\\ \\hline\n"
                "\\end{tabular}\n\\end{center}"
            )

    if tf_items:
        blocks.append(r"\textbf{Phần II. Trắc nghiệm Đúng/Sai}")
        lines = [
            r"\begin{center}\small",
            r"\begin{tabular}{|l|c|c|c|c|}\hline",
            (
                r"\textbf{Câu} & \textbf{Ý a)} & \textbf{Ý b)} "
                r"& \textbf{Ý c)} & \textbf{Ý d)} \\ \hline"
            ),
        ]
        for num, pairs in tf_items:
            row_vals: list[str] = []
            for idx in range(4):
                if idx < len(pairs) and pairs[idx][1] is not None:
                    row_vals.append("Đúng" if pairs[idx][1] else "Sai")
                else:
                    row_vals.append("—")
            lines.append(f"{num} & " + " & ".join(row_vals) + r" \\ \hline")
        lines.extend([r"\end{tabular}", r"\end{center}"])
        blocks.append("\n".join(lines))

    if sa_items:
        blocks.append(r"\textbf{Phần III. Trả lời ngắn}")
        chunk_size = 8
        for start in range(0, len(sa_items), chunk_size):
            chunk = sa_items[start : start + chunk_size]
            col_spec = "|l|" + "c|" * len(chunk)
            hdr = " & ".join(str(num) for num, _ in chunk)
            vals = " & ".join(rf"\textbf{{{escape_latex_text(ans)}}}" for _, ans in chunk)
            blocks.append(
                "\\begin{center}\\small\n"
                f"\\begin{{tabular}}{{{col_spec}}}\\hline\n"
                f"\\textbf{{Câu}} & {hdr} \\\\ \\hline\n"
                f"\\textbf{{Đáp án}} & {vals} \\\\ \\hline\n"
                "\\end{tabular}\n\\end{center}"
            )

    return "\n\n".join(blocks)


def _render_exam_body(
    exam: ExportExam,
    assets_map: dict[str, ExportAssetData],
    asset_files: dict[str, bytes],
    *,
    mode: str,
    heading_cmd: str = "section",
) -> str:
    parts: list[str] = []
    title_esc = escape_latex_text(exam.title)
    parts.append(rf"\{heading_cmd}{{{title_esc}}}")

    meta_bits: list[str] = [f"Môn: {escape_latex_text(exam.subject_label)}"]
    if exam.grade_label:
        meta_bits.append(f"Lớp: {escape_latex_text(exam.grade_label)}")
    if exam.school_year:
        meta_bits.append(f"Năm học: {escape_latex_text(exam.school_year)}")
    meta_bits.append(f"Thời gian: {exam.duration_minutes} phút")
    meta_bits.append(f"Tổng điểm: {_fmt_vn_num(exam.total_points)}")
    parts.append(r"\begin{center}\small{\itshape " + " · ".join(meta_bits) + r"}\end{center}")

    if mode in ("exam_only", "full_solution"):
        for sec in exam.sections:
            sec_title = f"PHẦN {escape_latex_text(sec.part_label)}. {escape_latex_text(sec.title)}"
            sec_hdr = rf"\par\medskip\noindent{{\bfseries\color{{qbankPrimary}} {sec_title}}}\par"
            parts.append(sec_hdr)
            if sec.instructions:
                inst_tex = _render_rich_text(sec.instructions)
                parts.append(rf"\noindent{{\itshape {inst_tex}\par}}")
            parts.append(r"\smallskip")
            for q in sec.questions:
                parts.append(_render_question(q, exam, assets_map, asset_files, mode=mode))

    if mode in ("answer_key", "full_solution"):
        parts.append(_render_answer_key_section(exam))

    return "\n\n".join(parts)


def _build_preamble(branding: ExportBranding, *, bw_mode: bool) -> str:
    font_name = resolve_font_family(branding.font_family)
    primary = "111827" if bw_mode else _hex_no_hash(branding.primary_color_hex, "1E3A8A")
    accent = "1F2937" if bw_mode else _hex_no_hash(branding.accent_color_hex, "C62828")

    left_hdr = escape_latex_text(branding.org_name or branding.name)
    right_hdr = escape_latex_text(branding.author_name or "")
    left_ftr = escape_latex_text(branding.website or branding.contact_info or "")

    watermark_tex = ""
    if branding.watermark_text:
        wm_esc = escape_latex_text(branding.watermark_text)
        opacity = max(0.01, min(0.5, float(branding.watermark_opacity)))
        watermark_tex = (
            "\\AddToShipoutPictureBG{%\n"
            "  \\begin{tikzpicture}[remember picture,overlay]\n"
            f"    \\node[rotate=45,scale=3.2,text opacity={opacity:.2f},color=gray] "
            f"at (current page.center) {{{wm_esc}}};\n"
            "  \\end{tikzpicture}%\n"
            "}\n"
        )

    return (
        "\\documentclass[11pt,a4paper]{article}\n"
        "\\usepackage{fontspec}\n"
        f"\\setmainfont{{{font_name}}}\n"
        "\\usepackage{amsmath,amssymb,amsfonts}\n"
        "\\usepackage[a4paper,margin=1.8cm,headheight=15pt]{geometry}\n"
        "\\usepackage{xcolor}\n"
        f"\\definecolor{{qbankPrimary}}{{HTML}}{{{primary}}}\n"
        f"\\definecolor{{qbankAccent}}{{HTML}}{{{accent}}}\n"
        "\\usepackage{graphicx}\n"
        "\\usepackage{array,booktabs,tabularx}\n"
        "\\usepackage{enumitem}\n"
        "\\usepackage{fancyhdr,lastpage}\n"
        "\\usepackage{eso-pic}\n"
        "\\usepackage{needspace}\n"
        "\\usepackage{tcolorbox}\n"
        "\\usepackage{tikz}\n"
        "\\usepackage{pgfplots}\n"
        "\\pgfplotsset{compat=1.18}\n"
        "\\usepackage{tkz-tab}\n"
        "\\usetikzlibrary{arrows.meta,calc,patterns,positioning}\n"
        "\\pagestyle{fancy}\n"
        "\\fancyhf{}\n"
        f"\\lhead{{\\small\\color{{gray}}{left_hdr}}}\n"
        f"\\rhead{{\\small\\color{{gray}}{right_hdr}}}\n"
        f"\\lfoot{{\\small\\color{{gray}}{left_ftr}}}\n"
        "\\rfoot{\\small Trang \\thepage/\\pageref{LastPage}}\n"
        "\\renewcommand{\\headrulewidth}{0.4pt}\n"
        "\\renewcommand{\\footrulewidth}{0.4pt}\n"
        "\\newlength{\\qbankOptA}\n"
        "\\newlength{\\qbankOptB}\n"
        "\\newlength{\\qbankOptC}\n"
        "\\newlength{\\qbankOptD}\n"
        "\\newlength{\\qbankOptMax}\n"
        "\\newcommand{\\qbankmcq}[4]{%\n"
        "  \\settowidth{\\qbankOptA}{#1}%\n"
        "  \\settowidth{\\qbankOptB}{#2}%\n"
        "  \\settowidth{\\qbankOptC}{#3}%\n"
        "  \\settowidth{\\qbankOptD}{#4}%\n"
        "  \\setlength{\\qbankOptMax}{\\qbankOptA}%\n"
        "  \\ifdim\\qbankOptB>\\qbankOptMax\\setlength{\\qbankOptMax}{\\qbankOptB}\\fi%\n"
        "  \\ifdim\\qbankOptC>\\qbankOptMax\\setlength{\\qbankOptMax}{\\qbankOptC}\\fi%\n"
        "  \\ifdim\\qbankOptD>\\qbankOptMax\\setlength{\\qbankOptMax}{\\qbankOptD}\\fi%\n"
        "  \\par\\smallskip\\noindent%\n"
        "  \\ifdim\\qbankOptMax>0.22\\linewidth%\n"
        "    \\ifdim\\qbankOptMax>0.45\\linewidth%\n"
        "      #1\\par #2\\par #3\\par #4%\n"
        "    \\else%\n"
        "      \\begin{tabularx}{\\linewidth}{@{}XX@{}}#1 & #2 \\\\ #3 & #4\\end{tabularx}%\n"
        "    \\fi%\n"
        "  \\else%\n"
        "    \\begin{tabularx}{\\linewidth}{@{}XXXX@{}}#1 & #2 & #3 & #4\\end{tabularx}%\n"
        "  \\fi\\par\\smallskip%\n"
        "}\n"
        "\\newcommand{\\qbankimmini}[3][0.35]{%\n"
        "  \\par\\noindent%\n"
        "  \\begin{minipage}[t]{\\dimexpr\\linewidth-#1\\linewidth-1.2em\\relax}"
        "#2\\end{minipage}%\n"
        "  \\hfill%\n"
        "  \\begin{minipage}[t]{#1\\linewidth}\\centering\\vspace{0pt}#3\\end{minipage}%\n"
        "  \\par\\smallskip%\n"
        "}\n" + watermark_tex + "\\usepackage[unicode,hidelinks]{hyperref}\n"
    )


def build_exam_latex(
    exam: ExportExam,
    branding: ExportBranding,
    assets_map: dict[str, ExportAssetData],
    *,
    mode: str = "full_solution",
    bw_mode: bool = False,
    include_preamble: bool = True,
) -> tuple[str, dict[str, bytes]]:
    """Build XeLaTeX document source and relative asset bytes for a single exam."""
    asset_files: dict[str, bytes] = {}
    body = _render_exam_body(
        exam,
        assets_map,
        asset_files,
        mode=mode,
        heading_cmd="section*",
    )
    if not include_preamble:
        return body, asset_files

    tex = (
        _build_preamble(branding, bw_mode=bw_mode)
        + "\\begin{document}\n"
        + body
        + "\n\\end{document}\n"
    )
    assert_safe_latex(tex)
    return tex, asset_files


def build_collection_latex(
    collection: ExportCollectionData,
    branding: ExportBranding,
    assets_map: dict[str, ExportAssetData],
    *,
    mode: str = "full_solution",
    bw_mode: bool = False,
) -> tuple[str, dict[str, bytes]]:
    """Build XeLaTeX Booklet document with cover, foreword, optional TOC, and exams."""
    asset_files: dict[str, bytes] = {}
    doc_parts: list[str] = []

    # Cover page
    cover_title = escape_latex_text(collection.title)
    subtitle_tex = (
        rf"\par\vspace{{0.8cm}}{{\Large\itshape {escape_latex_text(collection.subtitle)}}}"
        if collection.subtitle
        else ""
    )
    year_tex = (
        rf"\par\vspace{{0.6cm}}\normalsize Năm học: {escape_latex_text(collection.school_year)}"
        if collection.school_year
        else ""
    )
    org_tex = (
        rf"{{\large\bfseries\color{{qbankPrimary}} "
        rf"{escape_latex_text(branding.org_name)}}}\par\vspace{{1.5cm}}"
        if branding.org_name
        else ""
    )
    if branding.author_name:
        author_tex = (
            r"\vfill{\normalsize Biên soạn: {\bfseries "
            + escape_latex_text(branding.author_name)
            + "}}"
        )
    else:
        author_tex = r"\vfill"
    doc_parts.append(
        "\\thispagestyle{empty}\n"
        "\\begin{center}\n"
        "\\vspace*{2.5cm}\n"
        + org_tex
        + f"{{\\Huge\\bfseries\\color{{qbankPrimary}} {cover_title}}}"
        + subtitle_tex
        + year_tex
        + "\n"
        + author_tex
        + "\n\\end{center}\n"
        "\\newpage\n"
    )

    # Optional foreword
    if collection.foreword_markdown:
        doc_parts.append(
            "\\section*{Lời nói đầu}\n"
            + _render_rich_text(collection.foreword_markdown)
            + "\n\\newpage\n"
        )

    # Optional TOC
    if collection.include_toc:
        toc_tex = "\\renewcommand{\\contentsname}{Mục lục}\n\\tableofcontents\n\\newpage\n"
        doc_parts.append(toc_tex)

    if collection.solution_layout == "end_of_book" and mode == "full_solution":
        for idx, exam in enumerate(collection.exams):
            if idx > 0:
                doc_parts.append(r"\newpage")
            doc_parts.append(
                _render_exam_body(
                    exam,
                    assets_map,
                    asset_files,
                    mode="exam_only",
                    heading_cmd="section",
                )
            )
        doc_parts.append(r"\newpage")
        doc_parts.append(r"\section*{Đáp án và Lời giải chi tiết}")
        for idx, exam in enumerate(collection.exams):
            if idx > 0:
                doc_parts.append(r"\newpage")
            doc_parts.append(_render_answer_key_section(exam))
            for sec in exam.sections:
                sec_title = (
                    f"{escape_latex_text(exam.title)} — "
                    f"PHẦN {escape_latex_text(sec.part_label)}. {escape_latex_text(sec.title)}"
                )
                doc_parts.append(
                    r"\par\medskip\noindent"
                    rf"{{\bfseries\color{{qbankPrimary}} {sec_title}}}\par"
                )
                for q in sec.questions:
                    doc_parts.append(
                        _render_question(
                            q,
                            exam,
                            assets_map,
                            asset_files,
                            mode="full_solution",
                        )
                    )
    else:
        for idx, exam in enumerate(collection.exams):
            if idx > 0:
                doc_parts.append(r"\newpage")
            doc_parts.append(
                _render_exam_body(
                    exam,
                    assets_map,
                    asset_files,
                    mode=mode,
                    heading_cmd="section",
                )
            )

    tex = (
        _build_preamble(branding, bw_mode=bw_mode)
        + "\\begin{document}\n"
        + "\n".join(doc_parts)
        + "\n\\end{document}\n"
    )
    assert_safe_latex(tex)
    return tex, asset_files


def build_tex_zip_bytes(
    tex_source: str,
    asset_files: dict[str, bytes],
    *,
    title: str = "exam",
) -> bytes:
    """Package main.tex, assets/, and XeLaTeX build instructions into a ZIP archive."""
    readme = (
        f"Gói mã nguồn LaTeX: {title}\n"
        "Biên dịch bằng XeLaTeX (chạy 2 lần nếu có mục lục hoặc trang X/Y):\n"
        "  xelatex -interaction=nonstopmode main.tex\n"
        "  xelatex -interaction=nonstopmode main.tex\n"
        "Lưu ý: Nếu có tệp .svg trong assets/, chuyển sang .pdf trước khi biên dịch:\n"
        "  rsvg-convert -f pdf -o assets/ten_tep.pdf assets/ten_tep.svg\n"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("main.tex", tex_source.encode("utf-8"))
        zf.writestr("README.txt", readme.encode("utf-8"))
        for rel_path, content in sorted(asset_files.items()):
            zf.writestr(rel_path, content)
    return buf.getvalue()

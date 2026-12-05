"""Word (.docx) exporter with batch Pandoc OMML, pure-Python fallback, and 300 DPI figures."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import re
from collections import defaultdict
from typing import Any

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph
from docx.text.run import Run
from lxml import etree
from PIL import Image

from app.schemas.figures import FunctionPlot2DSpec, VariationTableSpec
from app.services.export.models import (
    ExportAssetData,
    ExportBranding,
    ExportCollectionData,
    ExportExam,
    ExportQuestion,
    ExportSection,
)
from app.services.export.omml_writer import (
    OMML_NS,
    M,
    batch_latex_to_omml,
    split_math_segments,
)
from app.services.export.toolchain import ToolchainRunner
from app.services.figures.function_plot_2d import render_function_plot_svg
from app.services.figures.svg_rasterizer import svg_bytes_to_png
from app.services.figures.tikz_compiler import compile_tikz_to_svg
from app.services.figures.variation_table import render_variation_table_svg

SUPPORTED_MODES = ("exam_only", "answer_key", "full_solution")
_HEX_RE = re.compile(r"^#?[0-9A-Fa-f]{6}$")
_INLINE_MD_RE = re.compile(r"\*\*(.+?)\*\*|\*(.+?)\*")
_DOCX_NATIVE_EXTS = frozenset({"png", "jpg", "jpeg", "gif", "bmp", "tiff", "tif"})

_DOCX_FONT_MAP: dict[str, str] = {
    "tex_gyre_termes": "Times New Roman",
    "stix_two": "STIX Two Text",
    "libertine": "Linux Libertine O",
    "new_cm": "New Computer Modern",
}


def _validate_mode(mode: str) -> str:
    if mode not in SUPPORTED_MODES:
        allowed = ", ".join(SUPPORTED_MODES)
        raise ValueError(f"Chế độ xuất '{mode}' không hợp lệ. Hỗ trợ: {allowed}.")
    return mode


def _normalize_hex(hex_color: str | None, default: str) -> str:
    s = (hex_color or "").strip()
    if _HEX_RE.fullmatch(s):
        return s.lstrip("#").upper()
    return default


def _rgb_from_hex(hex_str: str) -> RGBColor:
    clean = hex_str.lstrip("#")
    return RGBColor(int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16))


def _format_vn_number(val: float, suffix: str = "") -> str:
    rounded = round(float(val), 6)
    if rounded == 0:
        rounded = 0.0
    if rounded.is_integer():
        s = str(int(rounded))
    else:
        s = f"{rounded:g}".replace(".", ",")
    return f"{s}{suffix}" if suffix else s


def _resolve_word_font(font_key: str | None) -> str:
    if not font_key:
        return "Times New Roman"
    return _DOCX_FONT_MAP.get(font_key, "Times New Roman")


def _safe_format_template(template: str, ctx: dict[str, str]) -> str:
    mapping = defaultdict(str, ctx)
    try:
        return template.format_map(mapping)
    except Exception:
        return template


def _set_cell_shading(cell: _Cell, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for existing in tc_pr.findall(qn("w:shd")):
        tc_pr.remove(existing)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex.lstrip("#").upper())
    tc_pr.append(shd)


def _set_run_shading(run: Run, fill_hex: str) -> None:
    r_pr = run._r.get_or_add_rPr()
    for existing in r_pr.findall(qn("w:shd")):
        r_pr.remove(existing)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex.lstrip("#").upper())
    r_pr.append(shd)


def _set_table_borders(
    table: Table,
    *,
    border_color: str = "9CA3AF",
    size: str = "4",
    none: bool = False,
) -> None:
    tbl_pr = table._tbl.tblPr
    for existing in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(existing)
    borders = OxmlElement("w:tblBorders")
    val = "none" if none else "single"
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), val)
        if not none:
            el.set(qn("w:sz"), size)
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), border_color.lstrip("#").upper())
        borders.append(el)
    tbl_pr.append(borders)


def _set_cell_margins(
    cell: _Cell,
    *,
    top: int = 60,
    bottom: int = 60,
    left: int = 100,
    right: int = 100,
) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for existing in tc_pr.findall(qn("w:tcMar")):
        tc_pr.remove(existing)
    tc_mar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def _prevent_row_split(row: Any) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    if tr_pr.find(qn("w:cantSplit")) is None:
        tr_pr.append(OxmlElement("w:cantSplit"))


def _add_page_field(paragraph: Paragraph, field_name: str, *, font_size: int = 9) -> None:
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), f" {field_name} ")
    r = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(font_size * 2))
    r_pr.append(sz)
    r.append(r_pr)
    t = OxmlElement("w:t")
    t.text = "1"
    r.append(t)
    fld.append(r)
    paragraph._p.append(fld)


def _add_bottom_border_to_paragraph(paragraph: Paragraph, color_hex: str) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), color_hex.lstrip("#").upper())
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


def _collect_text_formulas(text: str | None, out: list[tuple[str, bool]]) -> None:
    if not text:
        return
    for kind, val in split_math_segments(text):
        if kind in ("inline", "display") and val.strip():
            out.append((val, kind == "display"))


def _collect_blocks_formulas(
    blocks: list[dict[str, Any]],
    out: list[tuple[str, bool]],
) -> None:
    for block in blocks:
        btype = block.get("type")
        if btype == "rich_text":
            _collect_text_formulas(str(block.get("text", "")), out)
        elif btype == "generic_table":
            for h in block.get("headers", []):
                _collect_text_formulas(str(h), out)
            for row in block.get("rows", []):
                for cell in row:
                    _collect_text_formulas(str(cell), out)
        elif btype == "grouped_stats_table":
            _collect_text_formulas(str(block.get("group_header", "")), out)
            for g in block.get("groups", []):
                _collect_text_formulas(str(g.get("label", "")), out)
            for s in block.get("series", []):
                _collect_text_formulas(str(s.get("label", "")), out)
                if s.get("summary_label"):
                    _collect_text_formulas(str(s["summary_label"]), out)
            if block.get("summary_col_header"):
                _collect_text_formulas(str(block["summary_col_header"]), out)
        elif btype == "figure_ref":
            if block.get("caption"):
                _collect_text_formulas(str(block["caption"]), out)


def _collect_exam_formulas(exam: ExportExam, out: list[tuple[str, bool]]) -> None:
    for sec in exam.sections:
        _collect_text_formulas(sec.title, out)
        _collect_text_formulas(sec.instructions, out)
        for q in sec.questions:
            _collect_blocks_formulas(q.stem_blocks, out)
            _collect_blocks_formulas(q.solution_blocks, out)
            payload = q.payload_json or {}
            for opt in payload.get("options", []):
                _collect_blocks_formulas(opt.get("blocks", []), out)
            for stmt in payload.get("statements", []):
                _collect_blocks_formulas(stmt.get("blocks", []), out)
                _collect_blocks_formulas(stmt.get("explanation_blocks", []), out)
            for sub in payload.get("sub_questions", []):
                _collect_blocks_formulas(sub.get("prompt_blocks", []), out)
                _collect_blocks_formulas(sub.get("solution_blocks", []), out)
                if sub.get("rubric_notes"):
                    _collect_text_formulas(str(sub["rubric_notes"]), out)


def _figure_cache_key(
    block: dict[str, Any],
    assets_map: dict[str, ExportAssetData],
    sha_index: dict[str, ExportAssetData],
) -> tuple[str, ExportAssetData | None]:
    aid = block.get("asset_id")
    if aid and str(aid) in assets_map:
        return f"id:{aid}", assets_map[str(aid)]
    sha = block.get("asset_sha256")
    if sha and str(sha) in sha_index:
        asset = sha_index[str(sha)]
        return f"sha:{sha}", asset
    spec_json = block.get("spec_json")
    kind = block.get("asset_kind")
    if spec_json and kind:
        raw = json.dumps({"kind": kind, "spec": spec_json}, sort_keys=True, ensure_ascii=False)
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        return f"inline:{digest}", None
    return f"missing:{aid or sha or id(block)}", None


def _collect_block_figures(
    blocks: list[dict[str, Any]],
    assets_map: dict[str, ExportAssetData],
    sha_index: dict[str, ExportAssetData],
    pending: dict[str, tuple[dict[str, Any], ExportAssetData | None]],
) -> None:
    for block in blocks:
        if block.get("type") == "figure_ref":
            key, asset = _figure_cache_key(block, assets_map, sha_index)
            if key not in pending:
                pending[key] = (block, asset)


def _collect_exam_figures(
    exam: ExportExam,
    assets_map: dict[str, ExportAssetData],
    sha_index: dict[str, ExportAssetData],
    pending: dict[str, tuple[dict[str, Any], ExportAssetData | None]],
) -> None:
    for sec in exam.sections:
        for q in sec.questions:
            _collect_block_figures(q.stem_blocks, assets_map, sha_index, pending)
            _collect_block_figures(q.solution_blocks, assets_map, sha_index, pending)
            payload = q.payload_json or {}
            for opt in payload.get("options", []):
                _collect_block_figures(opt.get("blocks", []), assets_map, sha_index, pending)
            for stmt in payload.get("statements", []):
                _collect_block_figures(stmt.get("blocks", []), assets_map, sha_index, pending)
                _collect_block_figures(
                    stmt.get("explanation_blocks", []), assets_map, sha_index, pending
                )
            for sub in payload.get("sub_questions", []):
                _collect_block_figures(sub.get("prompt_blocks", []), assets_map, sha_index, pending)
                _collect_block_figures(
                    sub.get("solution_blocks", []), assets_map, sha_index, pending
                )


def _normalize_raster_for_docx(data: bytes, ext: str) -> bytes | None:
    clean_ext = ext.lstrip(".").lower()
    if clean_ext in _DOCX_NATIVE_EXTS:
        return data
    try:
        with Image.open(io.BytesIO(data)) as img:
            out = io.BytesIO()
            img.convert("RGBA").save(out, format="PNG")
            return out.getvalue()
    except Exception:
        return None


async def _rasterize_figure(
    block: dict[str, Any],
    asset: ExportAssetData | None,
    branding: ExportBranding,
    runner: ToolchainRunner | None,
) -> bytes | None:
    kind = (asset.kind if asset else None) or block.get("asset_kind") or "image"
    spec_json = (asset.spec_json if asset and asset.spec_json else None) or block.get("spec_json")
    source_code = asset.source_code if asset else None
    rendered_svg = asset.rendered_svg_bytes if asset else None

    if kind == "image":
        if asset and asset.file_bytes:
            return _normalize_raster_for_docx(asset.file_bytes, asset.ext or "png")
        return None

    svg_bytes: bytes | None = rendered_svg
    if svg_bytes is None:
        if kind == "variation_table" and spec_json:
            try:
                spec = VariationTableSpec.model_validate(spec_json)
                svg_bytes = render_variation_table_svg(spec).encode("utf-8")
            except Exception:
                return None
        elif kind == "function_plot_2d" and spec_json:
            try:
                spec = FunctionPlot2DSpec.model_validate(spec_json)
                svg_bytes = render_function_plot_svg(spec).encode("utf-8")
            except Exception:
                return None
        elif kind == "svg":
            if asset and asset.file_bytes:
                svg_bytes = asset.file_bytes
            elif source_code:
                svg_bytes = source_code.encode("utf-8")
        elif kind == "tikz" and source_code and runner is not None:
            try:
                res = await compile_tikz_to_svg(
                    source_code,
                    runner,
                    font_key=branding.font_family,
                )
                if res.ok and res.svg_bytes:
                    svg_bytes = res.svg_bytes
            except Exception:
                return None

    if svg_bytes is None or runner is None:
        return None

    try:
        return await svg_bytes_to_png(svg_bytes, runner, dpi=300)
    except Exception:
        return None


async def _prepare_assets_and_omml(
    exams: list[ExportExam],
    branding: ExportBranding,
    assets_map: dict[str, ExportAssetData],
    runner: ToolchainRunner | None,
    *,
    extra_texts: list[str] | None = None,
) -> tuple[dict[tuple[str, bool], etree._Element | None], dict[str, bytes | None]]:
    formulas: list[tuple[str, bool]] = []
    for txt in extra_texts or []:
        _collect_text_formulas(txt, formulas)
    for exam in exams:
        _collect_exam_formulas(exam, formulas)

    omml_map = await batch_latex_to_omml(formulas, runner)

    sha_index: dict[str, ExportAssetData] = {a.sha256: a for a in assets_map.values() if a.sha256}
    pending_figs: dict[str, tuple[dict[str, Any], ExportAssetData | None]] = {}
    for exam in exams:
        _collect_exam_figures(exam, assets_map, sha_index, pending_figs)

    raster_cache: dict[str, bytes | None] = {}
    for key, (block, asset) in pending_figs.items():
        raster_cache[key] = await _rasterize_figure(block, asset, branding, runner)

    return omml_map, raster_cache


def _append_plain_md_runs(
    p: Paragraph,
    text: str,
    *,
    base_bold: bool = False,
    base_italic: bool = False,
    color: RGBColor | None = None,
    font_size_pt: float | None = None,
) -> None:
    pos = 0
    for m in _INLINE_MD_RE.finditer(text):
        if m.start() > pos:
            _add_styled_run(
                p,
                text[pos : m.start()],
                bold=base_bold,
                italic=base_italic,
                color=color,
                font_size_pt=font_size_pt,
            )
        if m.group(1) is not None:
            _add_styled_run(
                p,
                m.group(1),
                bold=True,
                italic=base_italic,
                color=color,
                font_size_pt=font_size_pt,
            )
        else:
            _add_styled_run(
                p,
                m.group(2),
                bold=base_bold,
                italic=True,
                color=color,
                font_size_pt=font_size_pt,
            )
        pos = m.end()
    if pos < len(text):
        _add_styled_run(
            p,
            text[pos:],
            bold=base_bold,
            italic=base_italic,
            color=color,
            font_size_pt=font_size_pt,
        )


def _add_styled_run(
    p: Paragraph,
    text: str,
    *,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor | None = None,
    font_size_pt: float | None = None,
) -> Run:
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    if font_size_pt is not None:
        run.font.size = Pt(font_size_pt)
    return run


class _DocxContext:
    """Rendering context holding palette, cached OMML map, and rasterized figures."""

    def __init__(
        self,
        doc: Any,
        branding: ExportBranding,
        assets_map: dict[str, ExportAssetData],
        omml_map: dict[tuple[str, bool], etree._Element | None],
        raster_cache: dict[str, bytes | None],
        *,
        mode: str,
        bw_mode: bool,
    ) -> None:
        self.doc = doc
        self.branding = branding
        self.assets_map = assets_map
        self.sha_index: dict[str, ExportAssetData] = {
            a.sha256: a for a in assets_map.values() if a.sha256
        }
        self.omml_map = omml_map
        self.raster_cache = raster_cache
        self.mode = mode
        self.bw_mode = bw_mode

        self.primary_hex = (
            "1F2937" if bw_mode else _normalize_hex(branding.primary_color_hex, "1E3A8A")
        )
        self.accent_hex = (
            "1F2937" if bw_mode else _normalize_hex(branding.accent_color_hex, "C62828")
        )
        self.primary_rgb = _rgb_from_hex(self.primary_hex)
        self.accent_rgb = _rgb_from_hex(self.accent_hex)
        self.text_rgb = RGBColor(0x11, 0x18, 0x27)
        self.muted_rgb = RGBColor(0x4B, 0x55, 0x63)
        self.white_rgb = RGBColor(0xFF, 0xFF, 0xFF)
        self.light_tint_hex = "F3F4F6" if bw_mode else "FEF2F2"
        self.header_tint_hex = "F1F5F9"
        self.border_hex = "CBD5E1"
        self.font_name = _resolve_word_font(branding.font_family)

    def append_rich_text(
        self,
        container: Any,
        text: str,
        *,
        first_para: Paragraph | None = None,
        left_indent_cm: float = 0.0,
        base_bold: bool = False,
        base_italic: bool = False,
        color: RGBColor | None = None,
        font_size_pt: float | None = None,
        inline_breaks_only: bool = False,
    ) -> Paragraph | None:
        segments = split_math_segments(text or "")
        if not segments:
            return first_para

        cur_p = first_para

        def ensure_para(*, align: WD_ALIGN_PARAGRAPH | None = None) -> Paragraph:
            nonlocal cur_p
            if cur_p is None:
                cur_p = container.add_paragraph()
                cur_p.paragraph_format.space_before = Pt(0)
                cur_p.paragraph_format.space_after = Pt(3)
                cur_p.paragraph_format.line_spacing = 1.18
                if left_indent_cm > 0:
                    cur_p.paragraph_format.left_indent = Cm(left_indent_cm)
                if align is not None:
                    cur_p.alignment = align
            return cur_p

        for idx, (kind, val) in enumerate(segments):
            if kind == "text":
                next_is_display = idx + 1 < len(segments) and segments[idx + 1][0] == "display"
                lines = val.split("\n")
                for line_idx, line in enumerate(lines):
                    if line_idx > 0:
                        if inline_breaks_only:
                            ensure_para().add_run().add_break()
                        else:
                            cur_p = None
                    if not line and next_is_display and line_idx == len(lines) - 1:
                        continue
                    if line:
                        p = ensure_para()
                        _append_plain_md_runs(
                            p,
                            line,
                            base_bold=base_bold,
                            base_italic=base_italic,
                            color=color,
                            font_size_pt=font_size_pt,
                        )
            elif kind == "inline":
                p = ensure_para()
                omath = self.omml_map.get((val, False))
                if omath is not None:
                    p._p.append(copy.deepcopy(omath))
                else:
                    _add_styled_run(
                        p,
                        f"${val}$",
                        bold=base_bold,
                        italic=base_italic,
                        color=color,
                        font_size_pt=font_size_pt,
                    )
            elif kind == "display":
                if inline_breaks_only:
                    p = ensure_para()
                    omath = self.omml_map.get((val, True))
                    if omath is not None:
                        p._p.append(copy.deepcopy(omath))
                    else:
                        _add_styled_run(p, f"$${val}$$", color=color, font_size_pt=font_size_pt)
                else:
                    cur_p = None
                    disp_p = ensure_para(align=WD_ALIGN_PARAGRAPH.CENTER)
                    disp_p.paragraph_format.space_before = Pt(3)
                    disp_p.paragraph_format.space_after = Pt(4)
                    omath = self.omml_map.get((val, True))
                    if omath is not None:
                        omath_para = etree.Element(f"{M}oMathPara", nsmap={"m": OMML_NS})
                        omath_para.append(copy.deepcopy(omath))
                        disp_p._p.append(omath_para)
                    else:
                        _add_styled_run(
                            disp_p,
                            f"$${val}$$",
                            color=color,
                            font_size_pt=font_size_pt,
                        )
                    cur_p = None
        return cur_p

    def render_blocks(
        self,
        container: Any,
        blocks: list[dict[str, Any]],
        *,
        lead_label: str | None = None,
        lead_color: RGBColor | None = None,
        left_indent_cm: float = 0.0,
        font_size_pt: float | None = None,
    ) -> None:
        if not blocks:
            if lead_label:
                p = container.add_paragraph()
                p.paragraph_format.space_after = Pt(3)
                if left_indent_cm > 0:
                    p.paragraph_format.left_indent = Cm(left_indent_cm)
                _add_styled_run(
                    p,
                    lead_label,
                    bold=True,
                    color=lead_color or self.primary_rgb,
                    font_size_pt=font_size_pt,
                )
            return

        # Handle right_beside placement when width_ratio <= 0.45 using borderless 2-col table
        beside_idx = -1
        for idx, b in enumerate(blocks):
            if b.get("type") == "figure_ref" and b.get("placement") == "right_beside":
                wr = b.get("width_ratio")
                if wr is None or float(wr) <= 0.45:
                    beside_idx = idx
                    break

        if beside_idx != -1 and len(blocks) > 1 and hasattr(container, "add_table"):
            fig_block = blocks[beside_idx]
            other_blocks = [b for i, b in enumerate(blocks) if i != beside_idx]
            wr = float(fig_block.get("width_ratio") or 0.35)
            right_cm = min(max(wr * 16.5, 4.2), 7.2)
            left_cm = max(16.8 - left_indent_cm - right_cm, 8.5)

            tbl = container.add_table(rows=1, cols=2)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            tbl.autofit = False
            _set_table_borders(tbl, none=True)
            row = tbl.rows[0]
            _prevent_row_split(row)
            c_left, c_right = row.cells[0], row.cells[1]
            c_left.width = Cm(left_cm)
            c_right.width = Cm(right_cm)
            _set_cell_margins(c_left, top=0, bottom=20, left=0, right=120)
            _set_cell_margins(c_right, top=0, bottom=20, left=80, right=0)

            # Clear default empty paragraphs lazily
            first_left_p = c_left.paragraphs[0]
            first_left_p.paragraph_format.space_before = Pt(0)
            first_left_p.paragraph_format.space_after = Pt(3)
            self._render_blocks_linear(
                c_left,
                other_blocks,
                first_para=first_left_p,
                lead_label=lead_label,
                lead_color=lead_color,
                left_indent_cm=0.0,
                font_size_pt=font_size_pt,
            )
            first_right_p = c_right.paragraphs[0]
            first_right_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            first_right_p.paragraph_format.space_before = Pt(0)
            first_right_p.paragraph_format.space_after = Pt(2)
            self._render_figure(
                c_right,
                fig_block,
                target_para=first_right_p,
                max_width_cm=right_cm,
            )
            return

        self._render_blocks_linear(
            container,
            blocks,
            first_para=None,
            lead_label=lead_label,
            lead_color=lead_color,
            left_indent_cm=left_indent_cm,
            font_size_pt=font_size_pt,
        )

    def _render_blocks_linear(
        self,
        container: Any,
        blocks: list[dict[str, Any]],
        *,
        first_para: Paragraph | None,
        lead_label: str | None,
        lead_color: RGBColor | None,
        left_indent_cm: float,
        font_size_pt: float | None,
    ) -> None:
        used_lead = False
        used_first_para = False

        def pop_first_para() -> Paragraph | None:
            nonlocal used_first_para
            if first_para is not None and not used_first_para:
                used_first_para = True
                return first_para
            return None

        for block in blocks:
            btype = block.get("type")
            if btype == "rich_text":
                txt = str(block.get("text", ""))
                p = pop_first_para()
                if not used_lead and lead_label:
                    used_lead = True
                    if p is None:
                        p = container.add_paragraph()
                        p.paragraph_format.space_before = Pt(0)
                        p.paragraph_format.space_after = Pt(3)
                        p.paragraph_format.line_spacing = 1.18
                        if left_indent_cm > 0:
                            p.paragraph_format.left_indent = Cm(left_indent_cm)
                    _add_styled_run(
                        p,
                        f"{lead_label} ",
                        bold=True,
                        color=lead_color or self.primary_rgb,
                        font_size_pt=font_size_pt,
                    )
                self.append_rich_text(
                    container,
                    txt,
                    first_para=p,
                    left_indent_cm=left_indent_cm,
                    font_size_pt=font_size_pt,
                )
            else:
                if not used_lead and lead_label:
                    used_lead = True
                    p = pop_first_para() or container.add_paragraph()
                    p.paragraph_format.space_before = Pt(0)
                    p.paragraph_format.space_after = Pt(3)
                    if left_indent_cm > 0:
                        p.paragraph_format.left_indent = Cm(left_indent_cm)
                    _add_styled_run(
                        p,
                        lead_label,
                        bold=True,
                        color=lead_color or self.primary_rgb,
                        font_size_pt=font_size_pt,
                    )
                if btype == "grouped_stats_table":
                    self._render_grouped_stats_table(container, block)
                elif btype == "generic_table":
                    self._render_generic_table(container, block)
                elif btype == "figure_ref":
                    self._render_figure(container, block)

    def _render_figure(
        self,
        container: Any,
        block: dict[str, Any],
        *,
        target_para: Paragraph | None = None,
        max_width_cm: float = 15.0,
    ) -> None:
        key, asset = _figure_cache_key(block, self.assets_map, self.sha_index)
        img_bytes = self.raster_cache.get(key)
        kind = (asset.kind if asset else None) or block.get("asset_kind") or "image"
        asset_cap = asset.caption if asset and asset.caption else ""
        caption = str(block.get("caption") or asset_cap or "")

        p = target_para or container.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)

        if img_bytes:
            raw_w = block.get("width_cm")
            if raw_w is None and block.get("width_ratio") is not None:
                raw_w = float(block["width_ratio"]) * 16.8
            if raw_w is None and asset is not None and asset.width_cm is not None:
                raw_w = asset.width_cm
            width_cm = min(max(float(raw_w) if raw_w is not None else 9.0, 1.5), max_width_cm, 15.0)
            p.add_run().add_picture(io.BytesIO(img_bytes), width=Cm(width_cm))
        else:
            label = f"[Hình minh họa ({kind})"
            if caption:
                label += f": {caption}"
            label += "]"
            _add_styled_run(p, label, italic=True, color=self.muted_rgb, font_size_pt=10)
            return

        if caption:
            cap_p = container.add_paragraph()
            cap_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap_p.paragraph_format.space_before = Pt(0)
            cap_p.paragraph_format.space_after = Pt(4)
            self.append_rich_text(
                container,
                caption,
                first_para=cap_p,
                base_italic=True,
                color=self.muted_rgb,
                font_size_pt=9.5,
                inline_breaks_only=True,
            )

    def _render_grouped_stats_table(self, container: Any, block: dict[str, Any]) -> None:
        groups = block.get("groups", [])
        series = block.get("series", [])
        if not groups or not series:
            return

        orientation = block.get("orientation", "horizontal")
        group_header = str(block.get("group_header", "Nhóm"))
        unit = str(
            block.get("unit_suffix")
            or ("%" if block.get("value_kind") == "relative_frequency_pct" else "")
        )
        show_midpoints = bool(block.get("show_midpoints"))
        midpoints = block.get("midpoints")
        show_cumulative = bool(block.get("show_cumulative"))
        summary_col_header = str(block.get("summary_col_header", ""))
        has_summary = any(bool(s.get("summary_label")) for s in series)

        cumulative_by_series: list[list[float]] = []
        if show_cumulative:
            for s in series:
                running = 0.0
                cum_arr: list[float] = []
                vals = s.get("values", [])
                for i in range(len(groups)):
                    running += float(vals[i]) if i < len(vals) else 0.0
                    cum_arr.append(round(running, 6))
                cumulative_by_series.append(cum_arr)

        grid_rows: list[list[str]] = []
        if orientation == "vertical":
            hdr = [group_header]
            if show_midpoints:
                hdr.append("Giá trị đại diện")
            hdr.extend(str(s.get("label", "")) for s in series)
            if show_cumulative:
                for s in series:
                    hdr.append(
                        "Tần số tích lũy"
                        if len(series) == 1
                        else f"Tích lũy ({s.get('label', '')})"
                    )
            grid_rows.append(hdr)

            for g_idx, g in enumerate(groups):
                row = [str(g.get("label", ""))]
                if show_midpoints:
                    if isinstance(midpoints, list) and g_idx < len(midpoints):
                        mp = float(midpoints[g_idx])
                    else:
                        mp = (float(g.get("lower", 0)) + float(g.get("upper", 0))) / 2.0
                    row.append(_format_vn_number(mp))
                for s in series:
                    vals = s.get("values", [])
                    cell_txt = (
                        _format_vn_number(float(vals[g_idx]), unit) if g_idx < len(vals) else ""
                    )
                    row.append(cell_txt)
                if show_cumulative:
                    for cum_arr in cumulative_by_series:
                        row.append(_format_vn_number(cum_arr[g_idx], unit))
                grid_rows.append(row)

            if has_summary:
                sum_row = [summary_col_header or "Tổng"]
                if show_midpoints:
                    sum_row.append("")
                sum_row.extend(str(s.get("summary_label") or "") for s in series)
                if show_cumulative:
                    sum_row.extend("" for _ in series)
                grid_rows.append(sum_row)
        else:
            hdr = [group_header, *(str(g.get("label", "")) for g in groups)]
            if has_summary:
                hdr.append(summary_col_header or "")
            grid_rows.append(hdr)

            if show_midpoints:
                mp_row = ["Giá trị đại diện"]
                for g_idx, g in enumerate(groups):
                    if isinstance(midpoints, list) and g_idx < len(midpoints):
                        mp = float(midpoints[g_idx])
                    else:
                        mp = (float(g.get("lower", 0)) + float(g.get("upper", 0))) / 2.0
                    mp_row.append(_format_vn_number(mp))
                if has_summary:
                    mp_row.append("")
                grid_rows.append(mp_row)

            for s in series:
                s_row = [str(s.get("label", ""))]
                vals = s.get("values", [])
                for g_idx in range(len(groups)):
                    cell_txt = (
                        _format_vn_number(float(vals[g_idx]), unit) if g_idx < len(vals) else ""
                    )
                    s_row.append(cell_txt)
                if has_summary:
                    s_row.append(str(s.get("summary_label") or ""))
                grid_rows.append(s_row)

            if show_cumulative:
                for s_idx, s in enumerate(series):
                    c_label = (
                        "Tần số tích lũy"
                        if len(series) == 1
                        else f"Tích lũy ({s.get('label', '')})"
                    )
                    c_row = [c_label]
                    for g_idx in range(len(groups)):
                        c_row.append(_format_vn_number(cumulative_by_series[s_idx][g_idx], unit))
                    if has_summary:
                        c_row.append("")
                    grid_rows.append(c_row)

        num_cols = len(grid_rows[0])
        tbl = container.add_table(rows=len(grid_rows), cols=num_cols)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(tbl, border_color=self.border_hex)

        for r_idx, row_vals in enumerate(grid_rows):
            row_obj = tbl.rows[r_idx]
            _prevent_row_split(row_obj)
            for c_idx, cell_text in enumerate(row_vals):
                cell = row_obj.cells[c_idx]
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                _set_cell_margins(cell, top=50, bottom=50, left=70, right=70)
                if r_idx == 0:
                    _set_cell_shading(cell, self.header_tint_hex)
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_idx == 0 else WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                self.append_rich_text(
                    cell,
                    cell_text,
                    first_para=p,
                    base_bold=(r_idx == 0 or c_idx == 0),
                    font_size_pt=10,
                    inline_breaks_only=True,
                )

    def _render_generic_table(self, container: Any, block: dict[str, Any]) -> None:
        headers = [str(h) for h in block.get("headers", [])]
        rows = [[str(c) for c in r] for r in block.get("rows", [])]
        alignments = block.get("alignments") or []
        num_cols = max([len(headers), *(len(r) for r in rows), 0])
        if num_cols == 0:
            return

        total_rows = len(rows) + (1 if headers else 0)
        tbl = container.add_table(rows=total_rows, cols=num_cols)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(tbl, border_color=self.border_hex)

        align_map = {
            "left": WD_ALIGN_PARAGRAPH.LEFT,
            "center": WD_ALIGN_PARAGRAPH.CENTER,
            "right": WD_ALIGN_PARAGRAPH.RIGHT,
        }

        row_cursor = 0
        if headers:
            row_obj = tbl.rows[0]
            _prevent_row_split(row_obj)
            for c_idx in range(num_cols):
                cell = row_obj.cells[c_idx]
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                _set_cell_margins(cell, top=50, bottom=50, left=70, right=70)
                _set_cell_shading(cell, self.header_tint_hex)
                p = cell.paragraphs[0]
                al = alignments[c_idx] if c_idx < len(alignments) else "center"
                p.alignment = align_map.get(al, WD_ALIGN_PARAGRAPH.CENTER)
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                if c_idx < len(headers):
                    self.append_rich_text(
                        cell,
                        headers[c_idx],
                        first_para=p,
                        base_bold=True,
                        font_size_pt=10,
                        inline_breaks_only=True,
                    )
            row_cursor = 1

        for r_vals in rows:
            row_obj = tbl.rows[row_cursor]
            _prevent_row_split(row_obj)
            for c_idx in range(num_cols):
                cell = row_obj.cells[c_idx]
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                _set_cell_margins(cell, top=50, bottom=50, left=70, right=70)
                p = cell.paragraphs[0]
                al = alignments[c_idx] if c_idx < len(alignments) else "left"
                p.alignment = align_map.get(al, WD_ALIGN_PARAGRAPH.LEFT)
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                if c_idx < len(r_vals):
                    self.append_rich_text(
                        cell,
                        r_vals[c_idx],
                        first_para=p,
                        font_size_pt=10,
                        inline_breaks_only=True,
                    )
            row_cursor += 1


def _estimate_option_plain_len(opt: dict[str, Any]) -> tuple[bool, int]:
    blocks = opt.get("blocks", [])
    if len(blocks) != 1 or blocks[0].get("type") != "rich_text":
        return False, 999
    text = str(blocks[0].get("text", ""))
    if "\n" in text or "$$" in text or r"\[" in text or len(text) > 120:
        return False, 999
    stripped = re.sub(r"\\[A-Za-z]+|\$|[{}]", "", text).strip()
    return True, len(stripped)


def _render_mcq_options(ctx: _DocxContext, q: ExportQuestion, show_answers: bool) -> None:
    options = q.payload_json.get("options", [])
    if not options:
        return

    can_grid = len(options) <= 4 and all(_estimate_option_plain_len(o)[0] for o in options)
    max_len = max((_estimate_option_plain_len(o)[1] for o in options), default=999)

    def fill_option_para(p: Paragraph, container: Any, opt: dict[str, Any]) -> None:
        key = str(opt.get("key", "")).strip()
        is_correct = bool(opt.get("is_correct"))
        highlight = show_answers and is_correct
        if highlight:
            badge = _add_styled_run(p, f" {key} ", bold=True, color=ctx.white_rgb)
            _set_run_shading(badge, ctx.accent_hex)
            _add_styled_run(p, " ", bold=True)
        else:
            _add_styled_run(p, f"{key}. ", bold=True, color=ctx.text_rgb)

        blocks = opt.get("blocks", [])
        if blocks and blocks[0].get("type") == "rich_text":
            ctx.append_rich_text(
                container,
                str(blocks[0].get("text", "")),
                first_para=p,
                base_bold=highlight,
                color=ctx.accent_rgb if highlight else None,
                inline_breaks_only=True,
            )
            if len(blocks) > 1:
                ctx.render_blocks(container, blocks[1:], left_indent_cm=0.5)
        else:
            ctx.render_blocks(container, blocks, left_indent_cm=0.5)

    if can_grid and max_len <= 12 and len(options) == 4:
        tbl = ctx.doc.add_table(rows=1, cols=4)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(tbl, none=True)
        row = tbl.rows[0]
        _prevent_row_split(row)
        for idx, opt in enumerate(options):
            cell = row.cells[idx]
            cell.width = Cm(4.2)
            _set_cell_margins(cell, top=20, bottom=20, left=40, right=40)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(2)
            fill_option_para(p, cell, opt)
        return

    if can_grid and max_len <= 32:
        n_rows = (len(options) + 1) // 2
        tbl = ctx.doc.add_table(rows=n_rows, cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(tbl, none=True)
        for idx, opt in enumerate(options):
            r_idx, c_idx = divmod(idx, 2)
            row = tbl.rows[r_idx]
            _prevent_row_split(row)
            cell = row.cells[c_idx]
            cell.width = Cm(8.4)
            _set_cell_margins(cell, top=20, bottom=20, left=40, right=40)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(2)
            fill_option_para(p, cell, opt)
        return

    for opt in options:
        p = ctx.doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.5)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2)
        fill_option_para(p, ctx.doc, opt)


def _render_true_false_statements(
    ctx: _DocxContext,
    q: ExportQuestion,
    show_answers: bool,
) -> None:
    stmts = q.payload_json.get("statements", [])
    for stmt in stmts:
        key = str(stmt.get("key", "")).strip()
        p = ctx.doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.5)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2)
        _add_styled_run(p, f"{key}) ", bold=True, color=ctx.text_rgb)

        blocks = stmt.get("blocks", [])
        if blocks and blocks[0].get("type") == "rich_text":
            last_p = ctx.append_rich_text(
                ctx.doc,
                str(blocks[0].get("text", "")),
                first_para=p,
                left_indent_cm=0.5,
            )
            badge_p = last_p or p
            if len(blocks) > 1:
                ctx.render_blocks(ctx.doc, blocks[1:], left_indent_cm=0.8)
        else:
            ctx.render_blocks(ctx.doc, blocks, left_indent_cm=0.5)
            badge_p = p

        is_true = stmt.get("is_true")
        if show_answers and is_true is not None:
            _add_styled_run(badge_p, "   ")
            if is_true:
                badge = _add_styled_run(badge_p, " [Đúng] ", bold=True, color=ctx.white_rgb)
                _set_run_shading(badge, ctx.accent_hex)
            else:
                badge = _add_styled_run(badge_p, " [Sai] ", bold=True, color=ctx.text_rgb)
                _set_run_shading(badge, "E5E7EB")

        if show_answers and stmt.get("explanation_blocks"):
            ctx.render_blocks(
                ctx.doc,
                stmt["explanation_blocks"],
                lead_label="Giải thích:",
                lead_color=ctx.muted_rgb,
                left_indent_cm=1.0,
                font_size_pt=10,
            )


def _render_short_answer_boxes(
    ctx: _DocxContext,
    q: ExportQuestion,
    exam: ExportExam,
) -> None:
    payload = q.payload_json or {}
    ans = str(payload.get("answer_display", "")).strip()
    max_cells = int(payload.get("max_cells_override") or exam.short_answer_max_cells or 4)
    num_cells = max(max_cells, len(ans))

    lbl_p = ctx.doc.add_paragraph()
    lbl_p.paragraph_format.left_indent = Cm(0.5)
    lbl_p.paragraph_format.space_before = Pt(2)
    lbl_p.paragraph_format.space_after = Pt(2)
    _add_styled_run(lbl_p, "Đáp số:", bold=True, color=ctx.accent_rgb)

    tbl = ctx.doc.add_table(rows=1, cols=num_cells)
    tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
    tbl.autofit = False
    _set_table_borders(tbl, border_color=ctx.accent_hex, size="8")

    # Indent table slightly to align with answer text
    tbl_pr = tbl._tbl.tblPr
    tbl_ind = OxmlElement("w:tblInd")
    tbl_ind.set(qn("w:w"), "284")
    tbl_ind.set(qn("w:type"), "dxa")
    tbl_pr.append(tbl_ind)

    row = tbl.rows[0]
    _prevent_row_split(row)
    row.height = Cm(0.75)

    for idx in range(num_cells):
        cell = row.cells[idx]
        cell.width = Cm(0.85)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        _set_cell_margins(cell, top=30, bottom=30, left=30, right=30)
        _set_cell_shading(cell, ctx.light_tint_hex)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        ch = ans[idx] if idx < len(ans) else ""
        if ch:
            _add_styled_run(p, ch, bold=True, color=ctx.accent_rgb, font_size_pt=12)


def _render_essay_sub_questions(
    ctx: _DocxContext,
    q: ExportQuestion,
    show_solutions: bool,
) -> None:
    subs = q.payload_json.get("sub_questions", [])
    for sub in subs:
        key = str(sub.get("key", "")).strip()
        pts = sub.get("points")
        pts_txt = f" ({_format_vn_number(float(pts))} điểm)" if pts is not None else ""
        lead = f"{key}){pts_txt}"
        ctx.render_blocks(
            ctx.doc,
            sub.get("prompt_blocks", []),
            lead_label=lead,
            lead_color=ctx.text_rgb,
            left_indent_cm=0.5,
        )
        if show_solutions and sub.get("solution_blocks"):
            ctx.render_blocks(
                ctx.doc,
                sub["solution_blocks"],
                lead_label=f"Lời giải {key}):",
                lead_color=ctx.accent_rgb,
                left_indent_cm=0.9,
            )
        if show_solutions and sub.get("rubric_notes"):
            note_p = ctx.doc.add_paragraph()
            note_p.paragraph_format.left_indent = Cm(0.9)
            note_p.paragraph_format.space_after = Pt(2)
            _add_styled_run(
                note_p,
                f"Biểu điểm: {sub['rubric_notes']}",
                italic=True,
                color=ctx.muted_rgb,
                font_size_pt=10,
            )


def _render_question(
    ctx: _DocxContext,
    q: ExportQuestion,
    exam: ExportExam,
    *,
    show_solutions: bool,
) -> None:
    pts_note = ""
    if q.question_type == "essay" and q.points is not None:
        pts_note = f" ({_format_vn_number(q.points)} điểm)"
    lead = f"Câu {q.number}.{pts_note}"
    ctx.render_blocks(ctx.doc, q.stem_blocks, lead_label=lead, lead_color=ctx.primary_rgb)

    if q.question_type == "mcq":
        _render_mcq_options(ctx, q, show_answers=show_solutions)
    elif q.question_type == "true_false":
        _render_true_false_statements(ctx, q, show_answers=show_solutions)
    elif q.question_type == "short_answer" and show_solutions:
        _render_short_answer_boxes(ctx, q, exam)
    elif q.question_type == "essay":
        _render_essay_sub_questions(ctx, q, show_solutions=show_solutions)

    if show_solutions and q.solution_blocks:
        ctx.render_blocks(
            ctx.doc,
            q.solution_blocks,
            lead_label="Lời giải:",
            lead_color=ctx.accent_rgb,
            left_indent_cm=0.3,
        )

    spacer = ctx.doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)


def _render_exam_header_banner(ctx: _DocxContext, exam: ExportExam) -> None:
    tbl = ctx.doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    _set_table_borders(tbl, border_color=ctx.primary_hex, size="6")
    row = tbl.rows[0]
    _prevent_row_split(row)

    c_left, c_right = row.cells[0], row.cells[1]
    c_left.width = Cm(7.0)
    c_right.width = Cm(10.0)
    _set_cell_margins(c_left, top=80, bottom=80, left=100, right=100)
    _set_cell_margins(c_right, top=80, bottom=80, left=100, right=100)

    lp = c_left.paragraphs[0]
    lp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    lp.paragraph_format.space_after = Pt(2)
    org = ctx.branding.org_name or "NGÂN HÀNG ĐỀ KIỂM TRA"
    _add_styled_run(lp, org.upper(), bold=True, color=ctx.primary_rgb, font_size_pt=10.5)
    if exam.school_year:
        lp2 = c_left.add_paragraph()
        lp2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        lp2.paragraph_format.space_after = Pt(2)
        _add_styled_run(lp2, f"Năm học: {exam.school_year}", color=ctx.muted_rgb, font_size_pt=9.5)
    if exam.code:
        lp3 = c_left.add_paragraph()
        lp3.alignment = WD_ALIGN_PARAGRAPH.CENTER
        lp3.paragraph_format.space_after = Pt(0)
        _add_styled_run(
            lp3,
            f"Mã đề: {exam.code}",
            bold=True,
            color=ctx.accent_rgb,
            font_size_pt=10.5,
        )

    rp = c_right.paragraphs[0]
    rp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rp.paragraph_format.space_after = Pt(2)
    _add_styled_run(rp, exam.title.upper(), bold=True, color=ctx.primary_rgb, font_size_pt=12)

    meta_parts = [f"Môn: {exam.subject_label}"]
    if exam.grade_label:
        meta_parts.append(f"Khối: {exam.grade_label}")
    meta_parts.append(f"Thời gian: {exam.duration_minutes} phút")
    meta_parts.append(f"Thang điểm: {_format_vn_number(exam.total_points)}")
    rp2 = c_right.add_paragraph()
    rp2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rp2.paragraph_format.space_after = Pt(0)
    _add_styled_run(rp2, " • ".join(meta_parts), italic=True, color=ctx.text_rgb, font_size_pt=10)

    info_p = ctx.doc.add_paragraph()
    info_p.paragraph_format.space_before = Pt(4)
    info_p.paragraph_format.space_after = Pt(6)
    _add_styled_run(
        info_p,
        "Họ và tên thí sinh: .........................................................   "
        "Lớp: ..............   SBD: ..............",
        font_size_pt=10,
        color=ctx.muted_rgb,
    )


def _render_quick_answer_key(ctx: _DocxContext, exam: ExportExam) -> None:
    hdr = ctx.doc.add_paragraph()
    hdr.paragraph_format.space_before = Pt(6)
    hdr.paragraph_format.space_after = Pt(4)
    hdr.paragraph_format.keep_with_next = True
    _add_styled_run(
        hdr,
        f"BẢNG ĐÁP ÁN NHANH — {exam.title}",
        bold=True,
        color=ctx.primary_rgb,
        font_size_pt=12,
    )
    _add_bottom_border_to_paragraph(hdr, ctx.primary_hex)

    mcq_qs = [q for s in exam.sections for q in s.questions if q.question_type == "mcq"]
    tf_qs = [q for s in exam.sections for q in s.questions if q.question_type == "true_false"]
    sa_qs = [q for s in exam.sections for q in s.questions if q.question_type == "short_answer"]
    essay_qs = [q for s in exam.sections for q in s.questions if q.question_type == "essay"]

    if mcq_qs:
        p = ctx.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        _add_styled_run(
            p,
            "Phần I. Trắc nghiệm nhiều phương án lựa chọn",
            bold=True,
            color=ctx.text_rgb,
            font_size_pt=10.5,
        )

        chunk_size = 12
        for start in range(0, len(mcq_qs), chunk_size):
            chunk = mcq_qs[start : start + chunk_size]
            tbl = ctx.doc.add_table(rows=2, cols=len(chunk) + 1)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            _set_table_borders(tbl, border_color=ctx.border_hex)
            for r_i in range(2):
                _prevent_row_split(tbl.rows[r_i])
            for c_i in range(len(chunk) + 1):
                c0 = tbl.rows[0].cells[c_i]
                c1 = tbl.rows[1].cells[c_i]
                _set_cell_margins(c0, top=40, bottom=40, left=40, right=40)
                _set_cell_margins(c1, top=40, bottom=40, left=40, right=40)
                _set_cell_shading(c0, ctx.header_tint_hex)
                p0 = c0.paragraphs[0]
                p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p0.paragraph_format.space_after = Pt(0)
                p1 = c1.paragraphs[0]
                p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p1.paragraph_format.space_after = Pt(0)
                if c_i == 0:
                    _add_styled_run(p0, "Câu", bold=True, font_size_pt=10)
                    _add_styled_run(p1, "Đáp án", bold=True, font_size_pt=10)
                else:
                    q = chunk[c_i - 1]
                    ans = ""
                    for opt in q.payload_json.get("options", []):
                        if opt.get("is_correct"):
                            ans = str(opt.get("key", "")).upper()
                            break
                    _add_styled_run(p0, str(q.number), bold=True, font_size_pt=10)
                    _add_styled_run(
                        p1,
                        ans or "-",
                        bold=True,
                        color=ctx.accent_rgb,
                        font_size_pt=10,
                    )

    if tf_qs:
        p = ctx.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        _add_styled_run(
            p,
            "Phần II. Trắc nghiệm đúng sai",
            bold=True,
            color=ctx.text_rgb,
            font_size_pt=10.5,
        )

        stmt_keys: list[str] = []
        for q in tf_qs:
            for st in q.payload_json.get("statements", []):
                k = str(st.get("key", "")).lower()
                if k and k not in stmt_keys:
                    stmt_keys.append(k)
        if not stmt_keys:
            stmt_keys = ["a", "b", "c", "d"]

        tbl = ctx.doc.add_table(rows=len(tf_qs) + 1, cols=len(stmt_keys) + 1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(tbl, border_color=ctx.border_hex)
        _prevent_row_split(tbl.rows[0])

        hdr_labels = ["Câu", *(f"{k})" for k in stmt_keys)]
        for c_i, label in enumerate(hdr_labels):
            cell = tbl.rows[0].cells[c_i]
            _set_cell_margins(cell, top=40, bottom=40, left=60, right=60)
            _set_cell_shading(cell, ctx.header_tint_hex)
            cp = cell.paragraphs[0]
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cp.paragraph_format.space_after = Pt(0)
            _add_styled_run(cp, label, bold=True, font_size_pt=10)

        for q_idx, q in enumerate(tf_qs, start=1):
            row = tbl.rows[q_idx]
            _prevent_row_split(row)
            st_map = {
                str(s.get("key", "")).lower(): s.get("is_true")
                for s in q.payload_json.get("statements", [])
            }
            c0 = row.cells[0]
            _set_cell_margins(c0, top=40, bottom=40, left=60, right=60)
            p0 = c0.paragraphs[0]
            p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p0.paragraph_format.space_after = Pt(0)
            _add_styled_run(p0, f"Câu {q.number}", bold=True, font_size_pt=10)

            for k_idx, k in enumerate(stmt_keys, start=1):
                cell = row.cells[k_idx]
                _set_cell_margins(cell, top=40, bottom=40, left=60, right=60)
                cp = cell.paragraphs[0]
                cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cp.paragraph_format.space_after = Pt(0)
                val = st_map.get(k)
                if val is True:
                    _add_styled_run(cp, "Đúng", bold=True, color=ctx.accent_rgb, font_size_pt=10)
                elif val is False:
                    _add_styled_run(cp, "Sai", color=ctx.muted_rgb, font_size_pt=10)
                else:
                    _add_styled_run(cp, "-", font_size_pt=10)

    if sa_qs:
        p = ctx.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        _add_styled_run(
            p,
            "Phần III. Trả lời ngắn",
            bold=True,
            color=ctx.text_rgb,
            font_size_pt=10.5,
        )

        tbl = ctx.doc.add_table(rows=2, cols=len(sa_qs) + 1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(tbl, border_color=ctx.border_hex)
        for r_i in range(2):
            _prevent_row_split(tbl.rows[r_i])
        for c_i in range(len(sa_qs) + 1):
            c0 = tbl.rows[0].cells[c_i]
            c1 = tbl.rows[1].cells[c_i]
            _set_cell_margins(c0, top=40, bottom=40, left=60, right=60)
            _set_cell_margins(c1, top=40, bottom=40, left=60, right=60)
            _set_cell_shading(c0, ctx.header_tint_hex)
            p0 = c0.paragraphs[0]
            p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p0.paragraph_format.space_after = Pt(0)
            p1 = c1.paragraphs[0]
            p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p1.paragraph_format.space_after = Pt(0)
            if c_i == 0:
                _add_styled_run(p0, "Câu", bold=True, font_size_pt=10)
                _add_styled_run(p1, "Đáp số", bold=True, font_size_pt=10)
            else:
                q = sa_qs[c_i - 1]
                ans = str(q.payload_json.get("answer_display", "")).strip()
                _add_styled_run(p0, f"Câu {q.number}", bold=True, font_size_pt=10)
                _add_styled_run(
                    p1,
                    ans or "-",
                    bold=True,
                    color=ctx.accent_rgb,
                    font_size_pt=10,
                )

    if essay_qs and ctx.mode == "answer_key":
        p = ctx.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        _add_styled_run(
            p,
            "Phần IV. Biểu điểm Tự luận",
            bold=True,
            color=ctx.text_rgb,
            font_size_pt=10.5,
        )

        tbl = ctx.doc.add_table(rows=len(essay_qs) + 1, cols=3)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(tbl, border_color=ctx.border_hex)
        _prevent_row_split(tbl.rows[0])
        for c_i, label in enumerate(("Câu", "Các ý & biểu điểm", "Tổng điểm")):
            cell = tbl.rows[0].cells[c_i]
            _set_cell_margins(cell, top=40, bottom=40, left=60, right=60)
            _set_cell_shading(cell, ctx.header_tint_hex)
            cp = cell.paragraphs[0]
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cp.paragraph_format.space_after = Pt(0)
            _add_styled_run(cp, label, bold=True, font_size_pt=10)

        for idx, q in enumerate(essay_qs, start=1):
            row = tbl.rows[idx]
            _prevent_row_split(row)
            subs = q.payload_json.get("sub_questions", [])
            sub_summary = (
                "; ".join(
                    f"{s.get('key', '')}) {_format_vn_number(float(s['points']))}đ"
                    if s.get("points") is not None
                    else f"{s.get('key', '')})"
                    for s in subs
                )
                or "Theo hướng dẫn chấm"
            )
            total_pts = q.points
            if total_pts is None:
                pts_vals = [float(s["points"]) for s in subs if s.get("points") is not None]
                total_pts = sum(pts_vals) if pts_vals else None

            vals = [
                f"Câu {q.number}",
                sub_summary,
                f"{_format_vn_number(total_pts)}đ" if total_pts is not None else "-",
            ]
            for c_i, v in enumerate(vals):
                cell = row.cells[c_i]
                _set_cell_margins(cell, top=40, bottom=40, left=60, right=60)
                cp = cell.paragraphs[0]
                cp.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_i == 1 else WD_ALIGN_PARAGRAPH.CENTER
                cp.paragraph_format.space_after = Pt(0)
                _add_styled_run(cp, v, bold=(c_i == 0), font_size_pt=10)


def _render_exam_sections(
    ctx: _DocxContext,
    exam: ExportExam,
    *,
    show_solutions: bool,
) -> None:
    for sec in exam.sections:
        _render_section_heading(ctx, sec)
        for q in sec.questions:
            _render_question(ctx, q, exam, show_solutions=show_solutions)


def _render_section_heading(ctx: _DocxContext, sec: ExportSection) -> None:
    p = ctx.doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    pts_str = (
        f" ({_format_vn_number(sec.target_points)} điểm)" if sec.target_points is not None else ""
    )
    _add_styled_run(
        p,
        f"PHẦN {sec.part_label}. {sec.title.upper()}{pts_str}",
        bold=True,
        color=ctx.primary_rgb,
        font_size_pt=11.5,
    )
    if sec.instructions:
        ip = ctx.doc.add_paragraph()
        ip.paragraph_format.space_before = Pt(0)
        ip.paragraph_format.space_after = Pt(4)
        ip.paragraph_format.keep_with_next = True
        _add_styled_run(ip, sec.instructions, italic=True, color=ctx.muted_rgb, font_size_pt=10)


def _configure_document_and_header_footer(
    doc: Any,
    branding: ExportBranding,
    *,
    title: str,
    code: str | None = None,
    school_year: str | None = None,
    subject: str = "Toán",
    grade: str | None = None,
    bw_mode: bool = False,
) -> None:
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(1.8)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(1.8)
    section.header_distance = Cm(0.9)
    section.footer_distance = Cm(0.9)

    word_font = _resolve_word_font(branding.font_family)
    normal_style = doc.styles["Normal"]
    normal_style.font.name = word_font
    normal_style.font.size = Pt(11)
    r_pr = normal_style.element.get_or_add_rPr()
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.append(r_fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        r_fonts.set(qn(attr), word_font)

    primary_hex = "1F2937" if bw_mode else _normalize_hex(branding.primary_color_hex, "1E3A8A")
    primary_rgb = _rgb_from_hex(primary_hex)
    muted_rgb = RGBColor(0x4B, 0x55, 0x63)

    tpl_ctx = {
        "org_name": branding.org_name or "",
        "author_name": branding.author_name or "",
        "contact_info": branding.contact_info or "",
        "website": branding.website or "",
        "title": title,
        "code": code or "",
        "school_year": school_year or "",
        "subject": subject,
        "grade": grade or "",
    }

    header = section.header
    hp = header.paragraphs[0]
    hp.paragraph_format.space_after = Pt(2)
    if branding.header_template:
        hdr_text = _safe_format_template(branding.header_template, tpl_ctx).strip()
    else:
        hdr_parts = [p for p in (branding.org_name, title, branding.author_name) if p]
        hdr_text = " — ".join(hdr_parts)
    if hdr_text:
        _add_styled_run(hp, hdr_text, italic=True, color=primary_rgb, font_size_pt=9)
        _add_bottom_border_to_paragraph(hp, primary_hex)

    footer = section.footer
    fp = footer.paragraphs[0]
    fp.paragraph_format.space_before = Pt(2)
    if branding.footer_template:
        ftr_text = _safe_format_template(branding.footer_template, tpl_ctx).strip()
    else:
        raw_ftr = (branding.author_name, branding.contact_info, branding.website)
        ftr_parts = [p for p in raw_ftr if p]
        ftr_text = " | ".join(ftr_parts)
    if ftr_text:
        _add_styled_run(fp, f"{ftr_text}    —    Trang ", color=muted_rgb, font_size_pt=9)
    else:
        _add_styled_run(fp, "Trang ", color=muted_rgb, font_size_pt=9)
    _add_page_field(fp, "PAGE", font_size=9)
    _add_styled_run(fp, "/", color=muted_rgb, font_size_pt=9)
    _add_page_field(fp, "NUMPAGES", font_size=9)


async def export_exam_docx(
    exam: ExportExam,
    branding: ExportBranding,
    assets_map: dict[str, ExportAssetData],
    runner: ToolchainRunner | None = None,
    *,
    mode: str = "full_solution",
    bw_mode: bool = False,
) -> bytes:
    """Export a single ExportExam to Word .docx bytes with OMML equations and 300 DPI figures."""
    checked_mode = _validate_mode(mode)
    omml_map, raster_cache = await _prepare_assets_and_omml([exam], branding, assets_map, runner)

    doc = Document()
    _configure_document_and_header_footer(
        doc,
        branding,
        title=exam.title,
        code=exam.code,
        school_year=exam.school_year,
        subject=exam.subject_label,
        grade=exam.grade_label,
        bw_mode=bw_mode,
    )
    ctx = _DocxContext(
        doc,
        branding,
        assets_map,
        omml_map,
        raster_cache,
        mode=checked_mode,
        bw_mode=bw_mode,
    )

    _render_exam_header_banner(ctx, exam)

    if checked_mode == "exam_only":
        _render_exam_sections(ctx, exam, show_solutions=False)
    elif checked_mode == "answer_key":
        _render_quick_answer_key(ctx, exam)
    else:
        _render_exam_sections(ctx, exam, show_solutions=True)
        doc.add_page_break()
        _render_quick_answer_key(ctx, exam)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _render_collection_cover(ctx: _DocxContext, collection: ExportCollectionData) -> None:
    cover = collection.cover_config_json or {}
    for _ in range(3):
        ctx.doc.add_paragraph()

    org = str(cover.get("org_name") or ctx.branding.org_name or "").strip()
    if org:
        p = ctx.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(10)
        _add_styled_run(p, org.upper(), bold=True, color=ctx.primary_rgb, font_size_pt=14)

    title_p = ctx.doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_p.paragraph_format.space_before = Pt(12)
    title_p.paragraph_format.space_after = Pt(8)
    _add_styled_run(
        title_p,
        collection.title.upper(),
        bold=True,
        color=ctx.primary_rgb,
        font_size_pt=22,
    )

    if collection.subtitle:
        sub_p = ctx.doc.add_paragraph()
        sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sub_p.paragraph_format.space_after = Pt(8)
        _add_styled_run(
            sub_p,
            collection.subtitle,
            italic=True,
            color=ctx.accent_rgb,
            font_size_pt=14,
        )

    if collection.school_year:
        sy_p = ctx.doc.add_paragraph()
        sy_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sy_p.paragraph_format.space_after = Pt(14)
        _add_styled_run(
            sy_p,
            f"Năm học: {collection.school_year}",
            bold=True,
            color=ctx.text_rgb,
            font_size_pt=12,
        )

    desc = str(cover.get("description") or cover.get("notes") or "").strip()
    if desc:
        dp = ctx.doc.add_paragraph()
        dp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        dp.paragraph_format.space_after = Pt(12)
        _add_styled_run(dp, desc, color=ctx.muted_rgb, font_size_pt=11)

    for _ in range(4):
        ctx.doc.add_paragraph()

    author = str(cover.get("author") or ctx.branding.author_name or "").strip()
    if author:
        ap = ctx.doc.add_paragraph()
        ap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ap.paragraph_format.space_after = Pt(4)
        _add_styled_run(
            ap,
            f"Biên soạn: {author}",
            bold=True,
            color=ctx.text_rgb,
            font_size_pt=11.5,
        )

    contact = " • ".join(p for p in (ctx.branding.contact_info, ctx.branding.website) if p)
    if contact:
        cp = ctx.doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _add_styled_run(cp, contact, color=ctx.muted_rgb, font_size_pt=10)

    ctx.doc.add_page_break()


def _render_collection_foreword(ctx: _DocxContext, collection: ExportCollectionData) -> None:
    if not collection.foreword_markdown or not collection.foreword_markdown.strip():
        return
    hdr = ctx.doc.add_paragraph()
    hdr.paragraph_format.space_after = Pt(8)
    _add_styled_run(hdr, "LỜI NÓI ĐẦU", bold=True, color=ctx.primary_rgb, font_size_pt=15)
    _add_bottom_border_to_paragraph(hdr, ctx.primary_hex)

    ctx.append_rich_text(ctx.doc, collection.foreword_markdown.strip(), font_size_pt=11)
    ctx.doc.add_page_break()


def _render_collection_toc(ctx: _DocxContext, collection: ExportCollectionData) -> None:
    if not collection.include_toc:
        return
    hdr = ctx.doc.add_paragraph()
    hdr.paragraph_format.space_after = Pt(8)
    _add_styled_run(hdr, "MỤC LỤC TUYỂN TẬP", bold=True, color=ctx.primary_rgb, font_size_pt=15)
    _add_bottom_border_to_paragraph(hdr, ctx.primary_hex)

    tbl = ctx.doc.add_table(rows=len(collection.exams) + 1, cols=5)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(tbl, border_color=ctx.border_hex)
    _prevent_row_split(tbl.rows[0])

    headers = ("STT", "Tên đề thi", "Mã đề", "Số câu", "Thời gian")
    for c_i, h in enumerate(headers):
        cell = tbl.rows[0].cells[c_i]
        _set_cell_margins(cell, top=50, bottom=50, left=70, right=70)
        _set_cell_shading(cell, ctx.header_tint_hex)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        _add_styled_run(p, h, bold=True, font_size_pt=10.5)

    for idx, exam in enumerate(collection.exams, start=1):
        row = tbl.rows[idx]
        _prevent_row_split(row)
        q_count = sum(len(s.questions) for s in exam.sections)
        vals = (
            str(idx),
            exam.title,
            exam.code or "-",
            str(q_count),
            f"{exam.duration_minutes} phút",
        )
        for c_i, val in enumerate(vals):
            cell = row.cells[c_i]
            _set_cell_margins(cell, top=50, bottom=50, left=70, right=70)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_i == 1 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(0)
            _add_styled_run(p, val, bold=(c_i == 1), font_size_pt=10.5)

    ctx.doc.add_page_break()


async def export_collection_docx(
    collection: ExportCollectionData,
    branding: ExportBranding,
    assets_map: dict[str, ExportAssetData],
    runner: ToolchainRunner | None = None,
    *,
    mode: str = "full_solution",
    bw_mode: bool = False,
) -> bytes:
    """Export an ExamCollection booklet (cover, foreword, TOC, exams, solutions) to DOCX."""
    checked_mode = _validate_mode(mode)
    extra = [collection.foreword_markdown] if collection.foreword_markdown else []
    omml_map, raster_cache = await _prepare_assets_and_omml(
        collection.exams,
        branding,
        assets_map,
        runner,
        extra_texts=extra,
    )

    doc = Document()
    _configure_document_and_header_footer(
        doc,
        branding,
        title=collection.title,
        school_year=collection.school_year,
        bw_mode=bw_mode,
    )
    ctx = _DocxContext(
        doc,
        branding,
        assets_map,
        omml_map,
        raster_cache,
        mode=checked_mode,
        bw_mode=bw_mode,
    )

    _render_collection_cover(ctx, collection)
    _render_collection_foreword(ctx, collection)
    _render_collection_toc(ctx, collection)

    layout = (collection.solution_layout or "interleaved").strip().lower()
    if checked_mode == "answer_key":
        for idx, exam in enumerate(collection.exams):
            if idx > 0:
                doc.add_page_break()
            _render_quick_answer_key(ctx, exam)
    elif checked_mode == "exam_only":
        for idx, exam in enumerate(collection.exams):
            if idx > 0:
                doc.add_page_break()
            _render_exam_header_banner(ctx, exam)
            _render_exam_sections(ctx, exam, show_solutions=False)
    elif layout == "end_of_book":
        for idx, exam in enumerate(collection.exams):
            if idx > 0:
                doc.add_page_break()
            _render_exam_header_banner(ctx, exam)
            _render_exam_sections(ctx, exam, show_solutions=False)

        if collection.exams:
            doc.add_page_break()
            div_p = doc.add_paragraph()
            div_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            div_p.paragraph_format.space_before = Pt(12)
            div_p.paragraph_format.space_after = Pt(10)
            _add_styled_run(
                div_p,
                "PHẦN ĐÁP ÁN VÀ LỜI GIẢI CHI TIẾT",
                bold=True,
                color=ctx.primary_rgb,
                font_size_pt=16,
            )
            for idx, exam in enumerate(collection.exams):
                if idx > 0:
                    doc.add_page_break()
                _render_quick_answer_key(ctx, exam)
                sol_hdr = doc.add_paragraph()
                sol_hdr.paragraph_format.space_before = Pt(8)
                sol_hdr.paragraph_format.space_after = Pt(4)
                _add_styled_run(
                    sol_hdr,
                    f"LỜI GIẢI CHI TIẾT — {exam.title}",
                    bold=True,
                    color=ctx.accent_rgb,
                    font_size_pt=13,
                )
                _render_exam_sections(ctx, exam, show_solutions=True)
    else:
        for idx, exam in enumerate(collection.exams):
            if idx > 0:
                doc.add_page_break()
            _render_exam_header_banner(ctx, exam)
            _render_exam_sections(ctx, exam, show_solutions=True)
            doc.add_page_break()
            _render_quick_answer_key(ctx, exam)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()

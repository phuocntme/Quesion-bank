"""Build PDF-like paginated A4 document representations for DOCX and TeX sources."""

from __future__ import annotations

import re
from typing import Literal

from app.schemas.imports import (
    SourcePageOut,
    SourceParagraphNodeOut,
    SourceRunOut,
    SourceTableCellOut,
    SourceTableNodeOut,
)
from app.services.ingestion.docx_reader import ParagraphNode, TableNode, read_docx_bytes

_HIGHLIGHT_COLORS: dict[str, str] = {
    "yellow": "#fef08a",
    "green": "#bbf7d0",
    "cyan": "#a5f3fc",
    "magenta": "#f5d0fe",
    "blue": "#bfdbfe",
    "red": "#fecaca",
    "darkblue": "#dbeafe",
    "darkcyan": "#cffafe",
    "darkgreen": "#dcfce7",
    "darkmagenta": "#fae8ff",
    "darkred": "#fee2e2",
    "darkyellow": "#fef9c3",
    "darkgray": "#cbd5e1",
    "lightgray": "#e2e8f0",
}

_HEX6_RE = re.compile(r"^[0-9a-fA-F]{6}$")
_QUESTION_ANCHOR_RE = re.compile(
    r"^\s*(?:[»•\-*]+\s*)?(Câu|Bài)\s+(\d+)\s*[.:]?",
    re.IGNORECASE,
)
_SECTION_HEADING_RE = re.compile(
    r"^\s*(?:#{1,4}\s*)?(?:PHẦN\s+([IVX]+|\d+|[AB])\b|([ABCD])\.\s+(?:CÂU\s+HỎI|TRẮC\s+NGHIỆM|ĐÚNG|TRẢ\s+LỜI|TỰ\s+LUẬN)|TỰ\s+LUẬN\b)",
    re.IGNORECASE,
)
_TABLE_SEP_RE = re.compile(r"^\|?(?:\s*:?-{2,}:?\s*\|)+\s*$")
_INLINE_TOKEN_RE = re.compile(
    r"(!\[[^\]]*\]\([^)\s]+(?:\s+\"[^\"]*\")?\)|\$\$[\s\S]+?\$\$|(?<!\\)\$[^$\n]+?(?<!\\)\$)"
)

_PAGE_WEIGHT_BUDGET = 34


def _normalize_color(raw: str | None) -> str | None:
    if not raw:
        return None
    val = raw.strip().lstrip("#")
    if not val or val.lower() in ("auto", "000000"):
        return None
    if _HEX6_RE.match(val):
        return f"#{val.lower()}"
    return None


def _normalize_highlight(highlight: str | None, shading: str | None) -> str | None:
    if highlight:
        mapped = _HIGHLIGHT_COLORS.get(highlight.strip().lower())
        if mapped:
            return mapped
    if shading:
        val = shading.strip().lstrip("#")
        if _HEX6_RE.match(val) and val.lower() not in ("auto", "ffffff", "000000"):
            return f"#{val.lower()}"
    return None


def _detect_part_and_question_anchor(
    plain_text: str,
    current_part: str | None,
) -> tuple[str | None, str | None, int | None, str | None, bool]:
    """Return `(next_part, anchor_part, anchor_number, anchor_label, is_heading)`."""
    stripped = plain_text.strip()
    if not stripped:
        return current_part, None, None, None, False

    qm = _QUESTION_ANCHOR_RE.match(stripped)
    if qm:
        kind_raw = qm.group(1)
        num = int(qm.group(2))
        kind_label = "Bài" if kind_raw.lower() == "bài" else "Câu"
        eff_part = "IV" if kind_label == "Bài" else (current_part or "I")
        return current_part, eff_part, num, f"{kind_label} {num}", True

    next_part = current_part
    is_section = False
    if len(stripped) <= 120 and _SECTION_HEADING_RE.match(stripped):
        upper = stripped.upper()
        is_section = True
        if re.search(r"PHẦN\s+(?:I|1)\b|TRẮC\s+NGHIỆM\s+NHIỀU|A\.\s*CÂU\s+HỎI", upper):
            next_part = "I"
        elif re.search(r"PHẦN\s+(?:II|2)\b|ĐÚNG\s*/?\s*SAI", upper):
            next_part = "II"
        elif re.search(r"PHẦN\s+(?:III|3)\b|TRẢ\s+LỜI\s+NGẮN", upper):
            next_part = "III"
        elif re.search(r"PHẦN\s+(?:IV|4|B)\b|TỰ\s+LUẬN", upper):
            next_part = "IV"

    return next_part, None, None, None, is_section


def _normalize_align(raw: str) -> Literal["left", "center", "right", "justify"]:
    if raw == "center":
        return "center"
    if raw == "right":
        return "right"
    if raw == "justify":
        return "justify"
    return "left"


def _paragraph_to_source_node(
    p_node: ParagraphNode,
    url_by_sha: dict[str, str],
    current_part: str | None,
    *,
    allow_anchor: bool = True,
) -> tuple[SourceParagraphNodeOut, str | None, bool]:
    runs: list[SourceRunOut] = []
    for seg in p_node.segments:
        if seg.kind == "text":
            if seg.text == "":
                continue
            runs.append(
                SourceRunOut(
                    kind="text",
                    text=seg.text,
                    bold=seg.bold,
                    italic=seg.italic,
                    underline=bool(seg.underline and seg.underline.lower() != "none"),
                    color=_normalize_color(seg.color),
                    highlight=_normalize_highlight(seg.highlight, seg.shading),
                )
            )
        elif seg.kind == "tab":
            runs.append(SourceRunOut(kind="tab", text="\t"))
        elif seg.kind == "math" and seg.latex:
            runs.append(
                SourceRunOut(
                    kind="math",
                    latex=seg.latex,
                    display_math=seg.is_display_math,
                )
            )
        elif seg.kind == "image" and seg.image_sha256:
            url = url_by_sha.get(seg.image_sha256)
            if url:
                runs.append(SourceRunOut(kind="image", url=url))
        elif seg.kind == "ole":
            url = url_by_sha.get(seg.image_sha256) if seg.image_sha256 else None
            if url:
                runs.append(SourceRunOut(kind="image", url=url))
            else:
                runs.append(SourceRunOut(kind="ole", text="[Đối tượng nhúng Word]"))

    next_part = current_part
    anchor_part: str | None = None
    anchor_num: int | None = None
    anchor_label: str | None = None
    is_heading = False
    if allow_anchor:
        next_part, anchor_part, anchor_num, anchor_label, is_heading = (
            _detect_part_and_question_anchor(p_node.plain_text, current_part)
        )

    out = SourceParagraphNodeOut(
        align=_normalize_align(p_node.align),
        runs=runs,
        anchor_part=anchor_part,
        anchor_number=anchor_num,
        anchor_label=anchor_label,
    )
    return out, next_part, is_heading


def _estimate_paragraph_weight(p: SourceParagraphNodeOut) -> int:
    chars = 0
    img_weight = 0
    newline_extra = 0
    for r in p.runs:
        if r.kind == "text":
            chars += len(r.text)
            newline_extra += r.text.count("\n")
        elif r.kind == "math":
            chars += max(4, len(r.latex) // 2)
        elif r.kind == "image":
            img_weight += 4
        elif r.kind == "tab":
            chars += 4
    lines = max(1, (chars + 72) // 75) + newline_extra
    return lines + img_weight


def _estimate_node_weight(node: SourceParagraphNodeOut | SourceTableNodeOut) -> int:
    if isinstance(node, SourceParagraphNodeOut):
        return _estimate_paragraph_weight(node)
    total = 1
    for row in node.rows:
        max_cell = 1
        for cell in row:
            cell_w = sum(_estimate_paragraph_weight(p) for p in cell.paragraphs) or 1
            if cell_w > max_cell:
                max_cell = cell_w
        total += max_cell
    return total


def _paginate_nodes(
    items: list[tuple[SourceParagraphNodeOut | SourceTableNodeOut, bool, bool]],
) -> list[SourcePageOut]:
    """Paginate `(node, explicit_page_break, is_heading)` into A4 `SourcePageOut` pages."""
    if not items:
        return []

    pages: list[SourcePageOut] = []
    cur_nodes: list[SourceParagraphNodeOut | SourceTableNodeOut] = []
    cur_weight = 0

    def flush_page() -> None:
        nonlocal cur_nodes, cur_weight
        if cur_nodes:
            pages.append(SourcePageOut(page_number=len(pages) + 1, nodes=cur_nodes))
            cur_nodes = []
            cur_weight = 0

    for idx, (node, explicit_break, is_heading) in enumerate(items):
        weight = _estimate_node_weight(node)
        next_weight = _estimate_node_weight(items[idx + 1][0]) if idx + 1 < len(items) else 0

        if explicit_break and cur_nodes:
            flush_page()
        elif cur_nodes and cur_weight + weight > _PAGE_WEIGHT_BUDGET:
            flush_page()
        elif (
            is_heading
            and cur_nodes
            and cur_weight + weight + min(next_weight, 4) > _PAGE_WEIGHT_BUDGET
        ):
            # Avoid stranding a section or question heading at the bottom of a page
            flush_page()

        cur_nodes.append(node)
        cur_weight += weight

    flush_page()
    return pages


def build_docx_source_pages(raw_bytes: bytes, url_by_sha: dict[str, str]) -> list[SourcePageOut]:
    """Convert raw `.docx` bytes into paginated A4 source pages preserving visual fidelity."""
    doc = read_docx_bytes(raw_bytes)
    items: list[tuple[SourceParagraphNodeOut | SourceTableNodeOut, bool, bool]] = []
    current_part: str | None = None
    consecutive_empty = 0

    for node in doc.nodes:
        if isinstance(node, ParagraphNode):
            src_para, current_part, is_heading = _paragraph_to_source_node(
                node,
                url_by_sha,
                current_part,
                allow_anchor=True,
            )
            if not src_para.runs:
                if node.page_break_before:
                    # Preserve page break signal by breaking on the next content item
                    items.append((src_para, True, False))
                    consecutive_empty = 0
                elif consecutive_empty == 0 and items:
                    items.append((src_para, False, False))
                    consecutive_empty += 1
                continue
            consecutive_empty = 0
            items.append((src_para, node.page_break_before, is_heading))
        elif isinstance(node, TableNode):
            consecutive_empty = 0
            src_rows: list[list[SourceTableCellOut]] = []
            for row in node.rows:
                src_row: list[SourceTableCellOut] = []
                for cell in row:
                    cell_paras: list[SourceParagraphNodeOut] = []
                    for cp in cell.paragraphs:
                        c_out, current_part, _ = _paragraph_to_source_node(
                            cp,
                            url_by_sha,
                            current_part,
                            allow_anchor=True,
                        )
                        if c_out.runs or not cell_paras:
                            cell_paras.append(c_out)
                    src_row.append(SourceTableCellOut(paragraphs=cell_paras))
                src_rows.append(src_row)
            items.append((SourceTableNodeOut(rows=src_rows), False, False))

    return _paginate_nodes(items)


def _tokenize_inline_markdown(text: str) -> list[SourceRunOut]:
    """Split Markdown inline math `$...$`/`$$...$$` and images `![alt](url)` into SourceRuns."""
    runs: list[SourceRunOut] = []
    pos = 0
    for m in _INLINE_TOKEN_RE.finditer(text):
        start, end = m.span()
        if start > pos:
            runs.append(SourceRunOut(kind="text", text=text[pos:start]))
        tok = m.group(0)
        if tok.startswith("!["):
            img_m = re.match(r"^!\[([^\]]*)\]\(([^)\s]+)", tok)
            if img_m:
                runs.append(SourceRunOut(kind="image", url=img_m.group(2).strip()))
            else:
                runs.append(SourceRunOut(kind="text", text=tok))
        elif tok.startswith("$$") and tok.endswith("$$"):
            latex = tok[2:-2].strip()
            if latex:
                runs.append(SourceRunOut(kind="math", latex=latex, display_math=True))
        elif tok.startswith("$") and tok.endswith("$"):
            latex = tok[1:-1].strip()
            if latex:
                runs.append(SourceRunOut(kind="math", latex=latex, display_math=False))
        else:
            runs.append(SourceRunOut(kind="text", text=tok))
        pos = end
    if pos < len(text):
        runs.append(SourceRunOut(kind="text", text=text[pos:]))
    return runs


def _split_md_table_row(line: str) -> list[str]:
    trimmed = line.strip()
    if trimmed.startswith("|"):
        trimmed = trimmed[1:]
    if trimmed.endswith("|"):
        trimmed = trimmed[:-1]
    return [cell.strip() for cell in trimmed.split("|")]


def build_tex_source_pages(markdown: str) -> list[SourcePageOut]:
    """Convert normalized `.tex` Markdown output into paginated A4 source pages."""
    lines = markdown.splitlines()
    items: list[tuple[SourceParagraphNodeOut | SourceTableNodeOut, bool, bool]] = []
    current_part: str | None = None
    idx = 0

    while idx < len(lines):
        raw_line = lines[idx].rstrip()
        stripped = raw_line.strip()
        if not stripped:
            idx += 1
            continue

        # Markdown table detection
        if idx + 1 < len(lines) and "|" in stripped and _TABLE_SEP_RE.match(lines[idx + 1].strip()):
            hdr_cells = _split_md_table_row(stripped)
            table_rows: list[list[SourceTableCellOut]] = [
                [
                    SourceTableCellOut(
                        paragraphs=[
                            SourceParagraphNodeOut(
                                runs=[
                                    SourceRunOut(
                                        kind=r.kind,
                                        text=r.text,
                                        latex=r.latex,
                                        display_math=r.display_math,
                                        url=r.url,
                                        bold=True if r.kind == "text" else r.bold,
                                    )
                                    for r in _tokenize_inline_markdown(c)
                                ]
                            )
                        ]
                    )
                    for c in hdr_cells
                ]
            ]
            idx += 2
            while idx < len(lines) and "|" in lines[idx] and lines[idx].strip():
                row_cells = _split_md_table_row(lines[idx].strip())
                table_rows.append(
                    [
                        SourceTableCellOut(
                            paragraphs=[SourceParagraphNodeOut(runs=_tokenize_inline_markdown(c))]
                        )
                        for c in row_cells
                    ]
                )
                idx += 1
            items.append((SourceTableNodeOut(rows=table_rows), False, False))
            continue

        # Heading or paragraph
        align: Literal["left", "center", "right", "justify"] = "left"
        bold_para = False
        clean_text = stripped
        if stripped.startswith("#"):
            clean_text = re.sub(r"^#{1,4}\s*", "", stripped).strip()
            bold_para = True

        next_part, anchor_part, anchor_num, anchor_label, is_heading = (
            _detect_part_and_question_anchor(clean_text, current_part)
        )
        current_part = next_part
        if is_heading and not anchor_num:
            bold_para = True
            align = "center"

        runs = _tokenize_inline_markdown(clean_text)
        if bold_para:
            runs = [r.model_copy(update={"bold": True}) if r.kind == "text" else r for r in runs]

        items.append(
            (
                SourceParagraphNodeOut(
                    align=align,
                    runs=runs,
                    anchor_part=anchor_part,
                    anchor_number=anchor_num,
                    anchor_label=anchor_label,
                ),
                False,
                is_heading,
            )
        )
        idx += 1

    return _paginate_nodes(items)

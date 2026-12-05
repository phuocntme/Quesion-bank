"""Pydantic v2 ContentBlock discriminated union and text extraction helpers."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field


class RichTextBlock(BaseModel):
    type: Literal["rich_text"] = "rich_text"
    text: str


class GroupedStatsGroup(BaseModel):
    label: str
    lower: float
    upper: float
    lower_closed: bool = True
    upper_closed: bool = False


class GroupedStatsSeries(BaseModel):
    label: str
    values: list[float]
    summary_label: str | None = None


class GroupedStatsTableBlock(BaseModel):
    type: Literal["grouped_stats_table"] = "grouped_stats_table"
    orientation: Literal["horizontal", "vertical"] = "horizontal"
    group_header: str = "Nhóm"
    groups: list[GroupedStatsGroup] = Field(default_factory=list)
    value_kind: Literal["frequency", "relative_frequency_pct"] = "frequency"
    unit_suffix: str = ""
    series: list[GroupedStatsSeries] = Field(default_factory=list)
    summary_col_header: str = ""
    show_midpoints: bool = False
    midpoints: list[float] | None = None
    show_cumulative: bool = False


class GenericTableBlock(BaseModel):
    type: Literal["generic_table"] = "generic_table"
    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    alignments: list[Literal["left", "center", "right"]] | None = None


AssetKind = Literal["variation_table", "function_plot_2d", "tikz", "svg", "image"]


class FigureRefBlock(BaseModel):
    type: Literal["figure_ref"] = "figure_ref"
    asset_id: str | None = None
    asset_sha256: str | None = None
    url: str | None = None
    asset_kind: AssetKind | None = None
    spec_json: dict[str, Any] | None = None
    rendered_svg_url: str | None = None
    placement: Literal["center", "right_beside"] = "center"
    width_cm: float | None = None
    width_ratio: float | None = None
    caption: str = ""


ContentBlock = Annotated[
    RichTextBlock | GroupedStatsTableBlock | GenericTableBlock | FigureRefBlock,
    Field(discriminator="type"),
]


def extract_blocks_text(blocks: list[dict[str, Any]] | list[ContentBlock]) -> str:
    """Flatten ContentBlock list into plain text for full-text/trigram search."""
    parts: list[str] = []
    for raw in blocks:
        block = raw.model_dump() if isinstance(raw, BaseModel) else raw
        btype = block.get("type")
        if btype == "rich_text":
            txt = block.get("text", "")
            if txt:
                parts.append(str(txt))
        elif btype == "grouped_stats_table":
            parts.append(str(block.get("group_header", "")))
            for g in block.get("groups", []):
                parts.append(str(g.get("label", "")))
            for s in block.get("series", []):
                parts.append(str(s.get("label", "")))
                if s.get("summary_label"):
                    parts.append(str(s["summary_label"]))
        elif btype == "generic_table":
            parts.extend(str(h) for h in block.get("headers", []))
            for row in block.get("rows", []):
                parts.extend(str(cell) for cell in row)
        elif btype == "figure_ref":
            if block.get("caption"):
                parts.append(str(block["caption"]))
    return " ".join(p.strip() for p in parts if p and p.strip())


def extract_search_text(
    stem_blocks: list[dict[str, Any]] | list[ContentBlock],
    payload_json: dict[str, Any],
    solution_blocks: list[dict[str, Any]] | list[ContentBlock],
) -> str:
    """Build normalized searchable string across stem, options/statements, and solution."""
    chunks: list[str] = [extract_blocks_text(stem_blocks)]
    for opt in payload_json.get("options", []):
        chunks.append(extract_blocks_text(opt.get("blocks", [])))
    for stmt in payload_json.get("statements", []):
        chunks.append(extract_blocks_text(stmt.get("blocks", [])))
        chunks.append(extract_blocks_text(stmt.get("explanation_blocks", [])))
    if payload_json.get("answer_display"):
        chunks.append(str(payload_json["answer_display"]))
    for sub in payload_json.get("sub_questions", []):
        chunks.append(extract_blocks_text(sub.get("prompt_blocks", [])))
        chunks.append(extract_blocks_text(sub.get("solution_blocks", [])))
    chunks.append(extract_blocks_text(solution_blocks))
    return "\n".join(c for c in chunks if c)

"""Shared export dataclasses for latex_builder, docx_exporter, and spreadsheet_exporter."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class ExportBranding:
    name: str
    org_name: str | None = None
    author_name: str | None = None
    contact_info: str | None = None
    website: str | None = None
    font_family: str = "tex_gyre_termes"
    primary_color_hex: str = "#1E3A8A"
    accent_color_hex: str = "#C62828"
    logo_asset_id: str | None = None
    watermark_text: str | None = None
    watermark_logo_asset_id: str | None = None
    watermark_opacity: float = 0.06
    header_template: str | None = None
    footer_template: str | None = None


@dataclass(slots=True)
class ExportAssetData:
    id: str
    kind: str
    spec_json: dict[str, Any] | None = None
    source_code: str | None = None
    file_bytes: bytes | None = None
    ext: str = "png"
    mime_type: str | None = None
    rendered_svg_bytes: bytes | None = None
    sha256: str | None = None
    width_cm: float | None = None
    caption: str | None = None


@dataclass(slots=True)
class ExportQuestion:
    id: str
    number: int
    question_type: str
    stem_blocks: list[dict[str, Any]]
    payload_json: dict[str, Any]
    solution_blocks: list[dict[str, Any]]
    points: float | None = None
    source_label: str | None = None
    code: str | None = None


@dataclass(slots=True)
class ExportSection:
    part_label: str
    title: str
    question_type: str
    instructions: str | None = None
    target_points: float | None = None
    questions: list[ExportQuestion] = field(default_factory=list)


@dataclass(slots=True)
class ExportExam:
    id: str
    title: str
    code: str | None = None
    school_year: str | None = None
    subject_label: str = "Toán"
    grade_label: str | None = None
    duration_minutes: int = 90
    total_points: float = 10.0
    short_answer_max_cells: int = 4
    sections: list[ExportSection] = field(default_factory=list)
    scoring_policy_json: dict[str, Any] | None = None


@dataclass(slots=True)
class ExportCollectionData:
    id: str
    title: str
    subtitle: str | None = None
    school_year: str | None = None
    cover_config_json: dict[str, Any] = field(default_factory=dict)
    foreword_markdown: str | None = None
    include_toc: bool = True
    solution_layout: str = "interleaved"
    exams: list[ExportExam] = field(default_factory=list)

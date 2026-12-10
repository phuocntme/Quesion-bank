"""DOCX import job and staging item schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.blocks import ContentBlock
from app.schemas.payloads import CognitiveLevel, QuestionType


class ImportJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job_record_id: uuid.UUID
    mode: str
    validation_profile_code: str
    exam_filename: str
    solution_filename: str | None
    status: str
    total_items: int
    clean_items: int
    warning_items: int
    approved_items: int
    summary_json: dict[str, Any] | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class ImportItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    import_job_id: uuid.UUID
    item_index: int
    exam_index: int
    part_label: str
    question_number: int
    question_type: str
    cognitive_level: str
    stem_blocks: list[dict[str, Any]]
    payload_json: dict[str, Any]
    solution_blocks: list[dict[str, Any]]
    source_label: str | None
    match_status: str
    warnings_json: list[dict[str, Any]]
    duplicate_candidates_json: list[dict[str, Any]] = Field(default_factory=list)
    taxonomy_node_ids: list[uuid.UUID]
    tag_names: list[str]
    status: str
    approved_question_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class ImportItemUpdate(BaseModel):
    question_type: QuestionType | None = None
    cognitive_level: CognitiveLevel | None = None
    stem_blocks: list[ContentBlock] | None = None
    payload_json: dict[str, Any] | None = None
    solution_blocks: list[ContentBlock] | None = None
    source_label: str | None = None
    taxonomy_node_ids: list[uuid.UUID] | None = None
    tag_names: list[str] | None = None
    dismiss_warning_codes: list[str] | None = None


class ApproveCleanResult(BaseModel):
    approved_count: int
    skipped_count: int
    created_question_ids: list[uuid.UUID] = Field(default_factory=list)


class UnifiedAssetOut(BaseModel):
    asset_id: uuid.UUID
    url: str
    filename: str
    mime_type: str | None = None
    width_px: int | None = None
    height_px: int | None = None


class SourceRunOut(BaseModel):
    kind: Literal["text", "math", "image", "tab", "ole"]
    text: str = ""
    latex: str = ""
    display_math: bool = False
    url: str | None = None
    bold: bool = False
    italic: bool = False
    underline: bool = False
    color: str | None = None
    highlight: str | None = None


class SourceParagraphNodeOut(BaseModel):
    kind: Literal["paragraph"] = "paragraph"
    align: Literal["left", "center", "right", "justify"] = "left"
    runs: list[SourceRunOut] = Field(default_factory=list)
    anchor_part: str | None = None
    anchor_number: int | None = None
    anchor_label: str | None = None


class SourceTableCellOut(BaseModel):
    paragraphs: list[SourceParagraphNodeOut] = Field(default_factory=list)


class SourceTableNodeOut(BaseModel):
    kind: Literal["table"] = "table"
    rows: list[list[SourceTableCellOut]] = Field(default_factory=list)


class SourcePageOut(BaseModel):
    page_number: int
    nodes: list[SourceParagraphNodeOut | SourceTableNodeOut] = Field(default_factory=list)


class UnifiedConvertOut(BaseModel):
    file_type: Literal["docx", "tex"]
    filename: str
    markdown: str
    raw_source: str | None = None
    assets: list[UnifiedAssetOut] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)
    source_pages: list[SourcePageOut] = Field(default_factory=list)
    solution_source_pages: list[SourcePageOut] = Field(default_factory=list)


class UnifiedPreviewRequest(BaseModel):
    markdown: str
    ocr_session_id: str | None = None
    validation_profile_code: str = Field(default="cv_7991_thpt", max_length=64)
    source_label: str | None = Field(default=None, max_length=255)


class UnifiedPreviewItemOut(BaseModel):
    item_index: int
    exam_index: int
    part_label: str
    question_number: int
    question_type: QuestionType
    cognitive_level: CognitiveLevel
    stem_blocks: list[dict[str, Any]]
    payload_json: dict[str, Any]
    solution_blocks: list[dict[str, Any]]
    source_label: str | None = None
    match_status: str
    warnings_json: list[dict[str, Any]] = Field(default_factory=list)
    duplicate_candidates_json: list[dict[str, Any]] = Field(default_factory=list)


class UnifiedPreviewOut(BaseModel):
    total_items: int
    clean_items: int
    warning_items: int
    items: list[UnifiedPreviewItemOut] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)


class DirectCommitItemIn(BaseModel):
    item_index: int = 0
    exam_index: int = 1
    part_label: str = "I"
    question_number: int = 1
    question_type: QuestionType
    cognitive_level: CognitiveLevel = "th"
    stem_blocks: list[ContentBlock] = Field(default_factory=list)
    payload_json: dict[str, Any] = Field(default_factory=dict)
    solution_blocks: list[ContentBlock] = Field(default_factory=list)
    source_label: str | None = Field(default=None, max_length=255)
    match_status: str = "matched"
    warnings_json: list[dict[str, Any]] = Field(default_factory=list)
    taxonomy_node_ids: list[uuid.UUID] = Field(default_factory=list)
    tag_names: list[str] = Field(default_factory=list)


class DirectCommitRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    mode: Literal["docx", "tex", "ocr_markdown", "unified_markdown"] = "unified_markdown"
    validation_profile_code: str = Field(default="cv_7991_thpt", max_length=64)
    markdown: str = ""
    ocr_session_id: str | None = None
    items: list[DirectCommitItemIn] = Field(default_factory=list)
    create_exam: bool = False
    exam_title: str | None = Field(default=None, max_length=255)


class DirectCommitOut(BaseModel):
    import_job_id: uuid.UUID
    created_count: int
    question_ids: list[uuid.UUID] = Field(default_factory=list)
    exam_id: uuid.UUID | None = None

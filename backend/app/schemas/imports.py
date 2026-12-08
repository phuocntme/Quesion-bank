"""DOCX import job and staging item schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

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

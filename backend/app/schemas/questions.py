"""Question, version history, and asset schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.blocks import ContentBlock
from app.schemas.payloads import CognitiveLevel, QuestionStatus, QuestionType


class AssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    file_path: str | None
    url: str | None = None
    sha256: str | None
    mime_type: str | None
    byte_size: int | None
    width_px: int | None
    height_px: int | None
    width_cm: float | None
    caption: str | None
    created_at: datetime


class QAWarningsItem(BaseModel):
    code: str
    severity: str
    message: str


class QuestionCreate(BaseModel):
    code: str | None = Field(default=None, max_length=64)
    question_type: QuestionType
    cognitive_level: CognitiveLevel = "th"
    status: QuestionStatus = "draft"
    stem_blocks: list[ContentBlock] = Field(default_factory=list)
    payload_json: dict[str, Any] = Field(default_factory=dict)
    solution_blocks: list[ContentBlock] = Field(default_factory=list)
    default_points: float | None = None
    shuffle_options_locked: bool = False
    source_label: str | None = Field(default=None, max_length=255)
    taxonomy_node_ids: list[uuid.UUID] = Field(default_factory=list)
    tag_ids: list[uuid.UUID] = Field(default_factory=list)
    validation_profile_code: str = "cv_7991_thpt"


class QuestionUpdate(BaseModel):
    code: str | None = Field(default=None, max_length=64)
    question_type: QuestionType | None = None
    cognitive_level: CognitiveLevel | None = None
    status: QuestionStatus | None = None
    stem_blocks: list[ContentBlock] | None = None
    payload_json: dict[str, Any] | None = None
    solution_blocks: list[ContentBlock] | None = None
    default_points: float | None = None
    shuffle_options_locked: bool | None = None
    source_label: str | None = Field(default=None, max_length=255)
    taxonomy_node_ids: list[uuid.UUID] | None = None
    tag_ids: list[uuid.UUID] | None = None
    change_note: str | None = Field(default=None, max_length=255)
    validation_profile_code: str = "cv_7991_thpt"


class QuestionVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question_id: uuid.UUID
    version_number: int
    snapshot_json: dict[str, Any]
    change_note: str | None
    created_by: uuid.UUID | None
    created_at: datetime


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str | None
    question_type: str
    cognitive_level: str
    status: str
    stem_blocks: list[dict[str, Any]]
    payload_json: dict[str, Any]
    solution_blocks: list[dict[str, Any]]
    default_points: float | None
    shuffle_options_locked: bool
    source_label: str | None
    ai_generated: bool
    owner_id: uuid.UUID
    search_text: str
    taxonomy_node_ids: list[uuid.UUID] = Field(default_factory=list)
    tag_ids: list[uuid.UUID] = Field(default_factory=list)
    qa_warnings: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class QuestionListOut(BaseModel):
    items: list[QuestionOut]
    total: int
    page: int
    page_size: int


QuestionBulkAction = Literal[
    "set_status",
    "move_to_folder",
    "add_to_folder",
    "remove_from_folder",
    "delete",
]


class QuestionBulkActionRequest(BaseModel):
    question_ids: list[uuid.UUID] = Field(min_length=1, max_length=200)
    action: QuestionBulkAction
    status: QuestionStatus | None = None
    folder_id: uuid.UUID | None = None
    hard: bool = False


class QuestionBulkActionOut(BaseModel):
    action: str
    affected_count: int
    skipped_ids: list[uuid.UUID] = Field(default_factory=list)
    skipped_reasons: list[str] = Field(default_factory=list)

"""ExportJob and TeX toolchain healthcheck DTO schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ExportTargetType = Literal["exam", "variant", "collection", "exam_variants_bundle"]
ExportFormat = Literal["pdf", "tex_zip", "docx", "xlsx", "csv", "bundle_zip"]
ExportMode = Literal["exam_only", "answer_key", "full_solution"]


class ExportCreate(BaseModel):
    target_type: ExportTargetType
    target_id: uuid.UUID
    format: ExportFormat
    mode: ExportMode = "full_solution"
    options_json: dict[str, Any] = Field(default_factory=dict)


class ExportJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job_record_id: uuid.UUID
    target_type: str
    target_id: uuid.UUID
    format: str
    mode: str
    options_json: dict[str, Any]
    status: str
    output_filename: str | None
    output_file_key: str | None
    output_mime_type: str | None
    output_byte_size: int | None
    log_text: str | None
    error_message: str | None
    owner_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class ToolchainToolStatus(BaseModel):
    available: bool
    version: str = ""
    returncode: int = 0


class ToolchainStatusOut(BaseModel):
    mode: str
    container: str | None = None
    healthy: bool
    tools: dict[str, ToolchainToolStatus] = Field(default_factory=dict)


class ExportLogOut(BaseModel):
    id: uuid.UUID
    status: str
    log_text: str | None = None
    error_message: str | None = None

"""ExamCollection and ExamCollectionItem DTO schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SolutionLayout = Literal["interleaved", "end_of_book"]


class ExamCollectionItemIn(BaseModel):
    exam_id: uuid.UUID
    order_index: int = Field(default=0, ge=0)
    display_title_override: str | None = Field(default=None, max_length=255)


class ExamCollectionItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    collection_id: uuid.UUID
    exam_id: uuid.UUID
    order_index: int
    display_title_override: str | None
    created_at: datetime
    updated_at: datetime


class ExamCollectionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    subtitle: str | None = Field(default=None, max_length=255)
    school_year: str | None = Field(default=None, max_length=64)
    cover_config_json: dict[str, Any] = Field(default_factory=dict)
    foreword_markdown: str | None = None
    include_toc: bool = True
    solution_layout: SolutionLayout = "interleaved"
    branding_profile_id: uuid.UUID | None = None
    items: list[ExamCollectionItemIn] = Field(default_factory=list)


class ExamCollectionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    subtitle: str | None = Field(default=None, max_length=255)
    school_year: str | None = Field(default=None, max_length=64)
    cover_config_json: dict[str, Any] | None = None
    foreword_markdown: str | None = None
    include_toc: bool | None = None
    solution_layout: SolutionLayout | None = None
    branding_profile_id: uuid.UUID | None = None


class ExamCollectionItemsUpdate(BaseModel):
    items: list[ExamCollectionItemIn] = Field(default_factory=list)


class ExamCollectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    subtitle: str | None
    school_year: str | None
    cover_config_json: dict[str, Any]
    foreword_markdown: str | None
    include_toc: bool
    solution_layout: str
    branding_profile_id: uuid.UUID | None
    owner_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class ExamCollectionDetailOut(ExamCollectionOut):
    items: list[ExamCollectionItemOut] = Field(default_factory=list)

"""Taxonomy and tag schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TaxonomyCreate(BaseModel):
    parent_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=255)
    code: str | None = Field(default=None, max_length=100)
    level_kind: str = Field(default="topic", max_length=50)
    sort_order: int = 0


class TaxonomyUpdate(BaseModel):
    parent_id: uuid.UUID | None = None
    update_parent: bool = False
    name: str | None = Field(default=None, min_length=1, max_length=255)
    code: str | None = Field(default=None, max_length=100)
    level_kind: str | None = Field(default=None, max_length=50)
    sort_order: int | None = None


class TaxonomyNodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    parent_id: uuid.UUID | None
    name: str
    code: str | None
    level_kind: str
    sort_order: int
    created_at: datetime
    updated_at: datetime
    direct_question_count: int = 0
    total_question_count: int = 0
    children: list[TaxonomyNodeOut] = Field(default_factory=list)


class TaxonomyStatsOut(BaseModel):
    total_questions: int
    unassigned_questions: int
    archived_questions: int


class TagCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    color_hex: str | None = Field(default=None, max_length=16)


class TagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    color_hex: str | None
    created_at: datetime

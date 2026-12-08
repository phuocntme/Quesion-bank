"""Exam blueprint schemas including Phase 3 CRUD."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExamBlueprintCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    duration_minutes: int = Field(default=90, ge=5, le=600)
    total_points: float = Field(default=10.0, gt=0)
    sections_json: list[dict[str, Any]] = Field(default_factory=list)
    scoring_policy_json: dict[str, Any] = Field(default_factory=dict)
    validation_profile_json: dict[str, Any] = Field(default_factory=dict)


class ExamBlueprintUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    duration_minutes: int | None = Field(default=None, ge=5, le=600)
    total_points: float | None = Field(default=None, gt=0)
    sections_json: list[dict[str, Any]] | None = None
    scoring_policy_json: dict[str, Any] | None = None
    validation_profile_json: dict[str, Any] | None = None


class ExamBlueprintOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None
    duration_minutes: int
    total_points: float
    sections_json: list[dict[str, Any]]
    scoring_policy_json: dict[str, Any]
    validation_profile_json: dict[str, Any]
    is_system: bool
    created_at: datetime
    updated_at: datetime

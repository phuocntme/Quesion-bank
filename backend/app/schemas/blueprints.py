"""Exam blueprint schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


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

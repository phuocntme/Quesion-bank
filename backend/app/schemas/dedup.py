"""Schemas for 2-tier offline (pg_trgm + normalized LaTeX shingle) & embedding deduplication."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

MatchKind = Literal["exact", "near_duplicate", "semantic"]


class DuplicateCandidateOut(BaseModel):
    question_id: uuid.UUID
    code: str | None = None
    question_type: str
    similarity: float
    match_kind: MatchKind
    stem_preview: str = ""


class DuplicateCheckRequest(BaseModel):
    text: str = Field(min_length=3)
    question_type: str | None = None
    exclude_question_id: uuid.UUID | None = None
    threshold: float = Field(default=0.55, ge=0.1, le=1.0)
    limit: int = Field(default=5, ge=1, le=20)


class DuplicateCheckOut(BaseModel):
    normalized_signature: str
    candidates: list[DuplicateCandidateOut] = Field(default_factory=list)


class ExamDuplicatePairOut(BaseModel):
    question_a_id: uuid.UUID
    question_b_id: uuid.UUID
    question_a_label: str
    question_b_label: str
    similarity: float
    match_kind: MatchKind
    preview_a: str = ""
    preview_b: str = ""


class ExamDuplicatesOut(BaseModel):
    exam_id: uuid.UUID
    pairs: list[ExamDuplicatePairOut] = Field(default_factory=list)

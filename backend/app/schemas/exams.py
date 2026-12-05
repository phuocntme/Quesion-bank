"""Exam, ExamSection, ExamItem, and from-import DTO schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.payloads import QuestionType

ExamStatus = Literal["draft", "ready", "archived"]


class ExamItemIn(BaseModel):
    question_id: uuid.UUID
    order_index: int = Field(default=0, ge=0)
    points_override: float | None = Field(default=None, ge=0)
    lock_position: bool = False
    lock_inner_shuffle: bool = False


class ExamItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    exam_id: uuid.UUID
    section_id: uuid.UUID
    question_id: uuid.UUID
    order_index: int
    points_override: float | None
    lock_position: bool
    lock_inner_shuffle: bool
    created_at: datetime
    updated_at: datetime


class ExamSectionIn(BaseModel):
    id: uuid.UUID | None = None
    order_index: int = Field(default=0, ge=0)
    part_label: str = Field(default="I", min_length=1, max_length=32)
    title: str = Field(min_length=1, max_length=255)
    instructions: str | None = None
    question_type: QuestionType
    target_points: float | None = Field(default=None, ge=0)
    items: list[ExamItemIn] = Field(default_factory=list)


class ExamSectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    exam_id: uuid.UUID
    order_index: int
    part_label: str
    title: str
    instructions: str | None
    question_type: str
    target_points: float | None
    items: list[ExamItemOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ExamCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    code: str | None = Field(default=None, max_length=64)
    school_year: str | None = Field(default=None, max_length=64)
    subject_label: str = Field(default="Toán", min_length=1, max_length=100)
    grade_label: str | None = Field(default=None, max_length=64)
    duration_minutes: int = Field(default=90, ge=1, le=600)
    total_points: float = Field(default=10.0, gt=0)
    blueprint_id: uuid.UUID | None = None
    branding_profile_id: uuid.UUID | None = None
    status: ExamStatus = "draft"
    notes: str | None = None
    sections: list[ExamSectionIn] = Field(default_factory=list)


class ExamUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    code: str | None = Field(default=None, max_length=64)
    school_year: str | None = Field(default=None, max_length=64)
    subject_label: str | None = Field(default=None, min_length=1, max_length=100)
    grade_label: str | None = Field(default=None, max_length=64)
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    total_points: float | None = Field(default=None, gt=0)
    blueprint_id: uuid.UUID | None = None
    branding_profile_id: uuid.UUID | None = None
    status: ExamStatus | None = None
    notes: str | None = None


class ExamStructureUpdate(BaseModel):
    sections: list[ExamSectionIn] = Field(default_factory=list)


class ExamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    code: str | None
    school_year: str | None
    subject_label: str
    grade_label: str | None
    duration_minutes: int
    total_points: float
    blueprint_id: uuid.UUID | None
    branding_profile_id: uuid.UUID | None
    status: str
    notes: str | None
    owner_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class ExamDetailOut(ExamOut):
    sections: list[ExamSectionOut] = Field(default_factory=list)


class FromImportExamsRequest(BaseModel):
    branding_profile_id: uuid.UUID | None = None
    blueprint_code: str | None = "cv_7991_thpt"
    title_prefix: str = Field(default="Đề số", min_length=1, max_length=120)
    school_year: str | None = Field(default=None, max_length=64)
    create_collection: bool = False
    collection_title: str | None = Field(default=None, max_length=255)


class FromImportExamsOut(BaseModel):
    exams: list[ExamOut] = Field(default_factory=list)
    collection_id: uuid.UUID | None = None

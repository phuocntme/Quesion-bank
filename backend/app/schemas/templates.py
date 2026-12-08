"""Schemas for declarative SymPy question templates and sandbox preview/generation."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.payloads import CognitiveLevel, QuestionType
from app.schemas.questions import QuestionOut

ParamKind = Literal[
    "randint",
    "nonzero_int",
    "choice",
    "rational",
    "grouped_freq_list",
    "uniform_round",
]


class TemplateParamSpec(BaseModel):
    name: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z][a-zA-Z0-9_]*$")
    kind: ParamKind = "randint"
    low: int | float = 1
    high: int | float = 10
    step: int = Field(default=1, ge=1)
    choices: list[Any] = Field(default_factory=list)
    length: int = Field(default=5, ge=2, le=12)
    decimals: int = Field(default=1, ge=0, le=6)


class TemplateExprSpec(BaseModel):
    name: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z][a-zA-Z0-9_]*$")
    expr: str = Field(min_length=1, max_length=500)


class QuestionTemplateBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    question_type: QuestionType
    cognitive_level: CognitiveLevel = "th"
    taxonomy_node_ids: list[uuid.UUID] = Field(default_factory=list)
    tag_names: list[str] = Field(default_factory=list)
    params_schema_json: list[TemplateParamSpec] = Field(default_factory=list)
    expressions_json: list[TemplateExprSpec] = Field(default_factory=list)
    constraints_json: list[str] = Field(default_factory=list)
    stem_template: list[dict[str, Any]] = Field(default_factory=list)
    payload_template: dict[str, Any] = Field(default_factory=dict)
    solution_template: list[dict[str, Any]] = Field(default_factory=list)
    figure_templates_json: list[dict[str, Any]] = Field(default_factory=list)
    validation_profile_code: str = Field(default="cv_7991_thpt", max_length=64)


class QuestionTemplateCreate(QuestionTemplateBase):
    pass


class QuestionTemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    question_type: QuestionType | None = None
    cognitive_level: CognitiveLevel | None = None
    taxonomy_node_ids: list[uuid.UUID] | None = None
    tag_names: list[str] | None = None
    params_schema_json: list[TemplateParamSpec] | None = None
    expressions_json: list[TemplateExprSpec] | None = None
    constraints_json: list[str] | None = None
    stem_template: list[dict[str, Any]] | None = None
    payload_template: dict[str, Any] | None = None
    solution_template: list[dict[str, Any]] | None = None
    figure_templates_json: list[dict[str, Any]] | None = None
    validation_profile_code: str | None = Field(default=None, max_length=64)


class QuestionTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    question_type: str
    cognitive_level: str
    taxonomy_node_ids: list[uuid.UUID]
    tag_names: list[str]
    params_schema_json: list[dict[str, Any]]
    expressions_json: list[dict[str, Any]]
    constraints_json: list[str]
    stem_template: list[dict[str, Any]]
    payload_template: dict[str, Any]
    solution_template: list[dict[str, Any]]
    figure_templates_json: list[dict[str, Any]]
    validation_profile_code: str
    owner_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class TemplatePreviewDraftRequest(BaseModel):
    template: QuestionTemplateBase
    count: int = Field(default=5, ge=1, le=25)
    seed: int = 42


class TemplateRunRequest(BaseModel):
    count: int = Field(default=5, ge=1, le=50)
    seed: int = 42


class TemplateGeneratedSampleOut(BaseModel):
    sample_index: int
    variables: dict[str, Any]
    stem_blocks: list[dict[str, Any]]
    payload_json: dict[str, Any]
    solution_blocks: list[dict[str, Any]]
    warnings: list[dict[str, Any]] = Field(default_factory=list)


class TemplatePreviewOut(BaseModel):
    samples: list[TemplateGeneratedSampleOut] = Field(default_factory=list)
    attempts_used: int


class TemplateGenerateQuestionsOut(BaseModel):
    created_count: int
    questions: list[QuestionOut] = Field(default_factory=list)

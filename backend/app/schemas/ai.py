"""Schemas for BYOK Multi-Provider AI configurations and 5 structured workflows."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.payloads import CognitiveLevel, QuestionType
from app.schemas.questions import QuestionOut
from app.schemas.templates import QuestionTemplateBase

AiProviderKind = Literal["gemini", "openai", "anthropic", "openai_compatible"]


class AiProviderCreate(BaseModel):
    provider: AiProviderKind
    display_name: str = Field(min_length=1, max_length=200)
    base_url: str | None = Field(default=None, max_length=512)
    model_name: str = Field(min_length=1, max_length=200)
    embedding_model: str | None = Field(default=None, max_length=200)
    api_key: str | None = None
    is_default: bool = False
    enabled: bool = True


class AiProviderUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    base_url: str | None = Field(default=None, max_length=512)
    model_name: str | None = Field(default=None, min_length=1, max_length=200)
    embedding_model: str | None = Field(default=None, max_length=200)
    api_key: str | None = None
    is_default: bool | None = None
    enabled: bool | None = None


class AiProviderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider: str
    display_name: str
    base_url: str | None
    model_name: str
    embedding_model: str | None
    has_api_key: bool
    api_key_masked: str
    is_default: bool
    enabled: bool
    created_at: datetime
    updated_at: datetime


class AiStatusOut(BaseModel):
    enabled: bool
    active_provider: AiProviderOut | None = None
    total_configs: int = 0


class AiTestOut(BaseModel):
    ok: bool
    provider: str
    model_name: str
    message: str


class AiGenerateVariantRequest(BaseModel):
    question_id: uuid.UUID
    target_question_type: QuestionType | None = None
    instruction: str | None = None
    save_to_bank: bool = True
    provider_id: uuid.UUID | None = None


class AiGenerateFromSlotRequest(BaseModel):
    question_type: QuestionType = "mcq"
    cognitive_level: CognitiveLevel = "th"
    topic_name: str = Field(min_length=1, max_length=255)
    taxonomy_node_ids: list[uuid.UUID] = Field(default_factory=list)
    context_hint: str | None = None
    sample_question_ids: list[uuid.UUID] = Field(default_factory=list)
    validation_profile_code: str = "cv_7991_thpt"
    save_to_bank: bool = True
    provider_id: uuid.UUID | None = None


class AiSuggestTagsRequest(BaseModel):
    import_item_id: uuid.UUID | None = None
    question_id: uuid.UUID | None = None
    stem_text: str | None = None
    provider_id: uuid.UUID | None = None


class AiSuggestTagsOut(BaseModel):
    taxonomy_node_ids: list[uuid.UUID] = Field(default_factory=list)
    taxonomy_names: list[str] = Field(default_factory=list)
    cognitive_level: CognitiveLevel = "th"
    suggested_tags: list[str] = Field(default_factory=list)
    rationale: str = ""


class AiSolveQuestionRequest(BaseModel):
    question_id: uuid.UUID
    apply_to_question: bool = False
    provider_id: uuid.UUID | None = None


class AiSolveQuestionOut(BaseModel):
    question_id: uuid.UUID
    payload_json: dict[str, Any]
    solution_blocks: list[dict[str, Any]]
    warnings: list[dict[str, Any]] = Field(default_factory=list)
    applied: bool = False


class AiDraftTemplateRequest(BaseModel):
    question_id: uuid.UUID | None = None
    prompt_text: str | None = None
    question_type: QuestionType | None = None
    provider_id: uuid.UUID | None = None


class AiDraftTemplateOut(BaseModel):
    template: QuestionTemplateBase
    rationale: str = ""


class AiGeneratedQuestionOut(BaseModel):
    question: QuestionOut | None = None
    draft: dict[str, Any]
    warnings: list[dict[str, Any]] = Field(default_factory=list)


class AiEmbedQuestionsRequest(BaseModel):
    limit: int = Field(default=50, ge=1, le=200)
    provider_id: uuid.UUID | None = None


class AiEmbedQuestionsOut(BaseModel):
    embedded_count: int
    skipped_count: int

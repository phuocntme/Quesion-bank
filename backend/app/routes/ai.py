"""Thin FastAPI routes for BYOK Multi-Provider AI & 5 workflows."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.routes.deps import get_app_settings, get_db
from app.schemas.ai import (
    AiDraftTemplateOut,
    AiDraftTemplateRequest,
    AiEmbedQuestionsOut,
    AiEmbedQuestionsRequest,
    AiGeneratedQuestionOut,
    AiGenerateFromSlotRequest,
    AiGenerateVariantRequest,
    AiProviderCreate,
    AiProviderOut,
    AiProviderUpdate,
    AiSolveQuestionOut,
    AiSolveQuestionRequest,
    AiStatusOut,
    AiSuggestTagsOut,
    AiSuggestTagsRequest,
    AiTestOut,
)
from app.services.ai.service import (
    ai_draft_template as ai_draft_template_svc,
)
from app.services.ai.service import (
    ai_embed_questions as ai_embed_questions_svc,
)
from app.services.ai.service import (
    ai_generate_from_slot as ai_generate_from_slot_svc,
)
from app.services.ai.service import (
    ai_generate_variant as ai_generate_variant_svc,
)
from app.services.ai.service import (
    ai_solve_question as ai_solve_question_svc,
)
from app.services.ai.service import (
    ai_suggest_tags as ai_suggest_tags_svc,
)
from app.services.ai.service import (
    create_ai_provider as create_ai_provider_svc,
)
from app.services.ai.service import (
    delete_ai_provider as delete_ai_provider_svc,
)
from app.services.ai.service import (
    get_ai_status as get_ai_status_svc,
)
from app.services.ai.service import (
    list_ai_providers as list_ai_providers_svc,
)
from app.services.ai.service import (
    test_ai_provider as test_ai_provider_svc,
)
from app.services.ai.service import (
    update_ai_provider as update_ai_provider_svc,
)

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.get("/status", response_model=AiStatusOut)
async def get_status(
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> AiStatusOut:
    return await get_ai_status_svc(db, settings)


@router.get("/providers", response_model=list[AiProviderOut])
async def list_providers(
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> list[AiProviderOut]:
    return await list_ai_providers_svc(db, settings)


@router.post("/providers", response_model=AiProviderOut, status_code=status.HTTP_201_CREATED)
async def create_provider(
    payload: AiProviderCreate,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> AiProviderOut:
    return await create_ai_provider_svc(db, settings, payload)


@router.patch("/providers/{provider_id}", response_model=AiProviderOut)
async def update_provider(
    provider_id: uuid.UUID,
    payload: AiProviderUpdate,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> AiProviderOut:
    return await update_ai_provider_svc(db, settings, provider_id, payload)


@router.delete("/providers/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_provider(
    provider_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    await delete_ai_provider_svc(db, provider_id)


@router.post("/providers/{provider_id}/test", response_model=AiTestOut)
async def test_provider(
    provider_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> AiTestOut:
    return await test_ai_provider_svc(db, settings, provider_id)


@router.post("/generate-variant", response_model=AiGeneratedQuestionOut)
async def generate_variant(
    payload: AiGenerateVariantRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> AiGeneratedQuestionOut:
    return await ai_generate_variant_svc(db, settings, payload)


@router.post("/generate-from-slot", response_model=AiGeneratedQuestionOut)
async def generate_from_slot(
    payload: AiGenerateFromSlotRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> AiGeneratedQuestionOut:
    return await ai_generate_from_slot_svc(db, settings, payload)


@router.post("/suggest-tags", response_model=AiSuggestTagsOut)
async def suggest_tags(
    payload: AiSuggestTagsRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> AiSuggestTagsOut:
    return await ai_suggest_tags_svc(db, settings, payload)


@router.post("/solve-question", response_model=AiSolveQuestionOut)
async def solve_question(
    payload: AiSolveQuestionRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> AiSolveQuestionOut:
    return await ai_solve_question_svc(db, settings, payload)


@router.post("/draft-template", response_model=AiDraftTemplateOut)
async def draft_template(
    payload: AiDraftTemplateRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> AiDraftTemplateOut:
    return await ai_draft_template_svc(db, settings, payload)


@router.post("/embed-questions", response_model=AiEmbedQuestionsOut)
async def embed_questions(
    payload: AiEmbedQuestionsRequest | None = None,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> AiEmbedQuestionsOut:
    return await ai_embed_questions_svc(db, settings, payload or AiEmbedQuestionsRequest())

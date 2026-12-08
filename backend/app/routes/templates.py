"""Thin FastAPI routes for declarative SymPy templates."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.template import QuestionTemplate
from app.routes.deps import get_app_settings, get_db
from app.schemas.templates import (
    QuestionTemplateCreate,
    QuestionTemplateOut,
    QuestionTemplateUpdate,
    TemplateGenerateQuestionsOut,
    TemplatePreviewDraftRequest,
    TemplatePreviewOut,
    TemplateRunRequest,
)
from app.services.templates.service import (
    create_template as create_template_svc,
)
from app.services.templates.service import (
    delete_template as delete_template_svc,
)
from app.services.templates.service import (
    generate_questions_from_template as generate_questions_from_template_svc,
)
from app.services.templates.service import (
    get_template as get_template_svc,
)
from app.services.templates.service import (
    list_templates as list_templates_svc,
)
from app.services.templates.service import (
    preview_saved_template as preview_saved_template_svc,
)
from app.services.templates.service import (
    preview_template_draft as preview_template_draft_svc,
)
from app.services.templates.service import (
    update_template as update_template_svc,
)

router = APIRouter(prefix="/api/templates", tags=["templates"])


@router.get("", response_model=list[QuestionTemplateOut])
async def list_templates(db: AsyncSession = Depends(get_db)) -> list[QuestionTemplate]:
    return await list_templates_svc(db)


@router.post("", response_model=QuestionTemplateOut, status_code=status.HTTP_201_CREATED)
async def create_template(
    payload: QuestionTemplateCreate,
    db: AsyncSession = Depends(get_db),
) -> QuestionTemplate:
    return await create_template_svc(db, payload)


@router.post("/preview-draft", response_model=TemplatePreviewOut)
async def preview_draft(
    payload: TemplatePreviewDraftRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> TemplatePreviewOut:
    return await preview_template_draft_svc(
        db, settings, payload.template, count=payload.count, seed=payload.seed
    )


@router.get("/{template_id}", response_model=QuestionTemplateOut)
async def get_template(
    template_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> QuestionTemplate:
    return await get_template_svc(db, template_id)


@router.patch("/{template_id}", response_model=QuestionTemplateOut)
async def update_template(
    template_id: uuid.UUID,
    payload: QuestionTemplateUpdate,
    db: AsyncSession = Depends(get_db),
) -> QuestionTemplate:
    return await update_template_svc(db, template_id, payload)


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    await delete_template_svc(db, template_id)


@router.post("/{template_id}/preview", response_model=TemplatePreviewOut)
async def preview_template(
    template_id: uuid.UUID,
    payload: TemplateRunRequest | None = None,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> TemplatePreviewOut:
    req = payload or TemplateRunRequest()
    return await preview_saved_template_svc(
        db, settings, template_id, count=req.count, seed=req.seed
    )


@router.post(
    "/{template_id}/generate",
    response_model=TemplateGenerateQuestionsOut,
    status_code=status.HTTP_201_CREATED,
)
async def generate_from_template(
    template_id: uuid.UUID,
    payload: TemplateRunRequest | None = None,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> TemplateGenerateQuestionsOut:
    req = payload or TemplateRunRequest()
    return await generate_questions_from_template_svc(
        db, settings, template_id, count=req.count, seed=req.seed
    )

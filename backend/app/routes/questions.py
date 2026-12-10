"""Questions CRUD, search/filter, and version history routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.question import QuestionVersion
from app.routes.deps import get_db
from app.schemas.questions import (
    QuestionBulkActionOut,
    QuestionBulkActionRequest,
    QuestionCreate,
    QuestionListOut,
    QuestionOut,
    QuestionUpdate,
    QuestionVersionOut,
)
from app.services.questions.service import (
    bulk_questions_action as bulk_questions_action_svc,
)
from app.services.questions.service import (
    create_question as create_question_svc,
)
from app.services.questions.service import (
    delete_question as delete_question_svc,
)
from app.services.questions.service import (
    get_question as get_question_svc,
)
from app.services.questions.service import (
    list_question_versions as list_question_versions_svc,
)
from app.services.questions.service import (
    list_questions as list_questions_svc,
)
from app.services.questions.service import (
    restore_question_version as restore_question_version_svc,
)
from app.services.questions.service import (
    update_question as update_question_svc,
)

router = APIRouter(prefix="/api/questions", tags=["questions"])


@router.get("", response_model=QuestionListOut)
async def list_questions(
    q: str | None = Query(default=None),
    question_type: str | None = Query(default=None),
    cognitive_level: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    taxonomy_node_id: uuid.UUID | None = Query(default=None),
    include_subfolders: bool = Query(default=True),
    unassigned: bool = Query(default=False),
    tag_id: uuid.UUID | None = Query(default=None),
    validation_profile_code: str = Query(default="cv_7991_thpt"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> QuestionListOut:
    return await list_questions_svc(
        db,
        q=q,
        question_type=question_type,
        cognitive_level=cognitive_level,
        status_filter=status_filter,
        taxonomy_node_id=taxonomy_node_id,
        include_subfolders=include_subfolders,
        unassigned=unassigned,
        tag_id=tag_id,
        validation_profile_code=validation_profile_code,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=QuestionOut, status_code=status.HTTP_201_CREATED)
async def create_question(
    payload: QuestionCreate,
    db: AsyncSession = Depends(get_db),
) -> QuestionOut:
    return await create_question_svc(db, payload)


@router.post("/bulk", response_model=QuestionBulkActionOut)
async def bulk_questions(
    payload: QuestionBulkActionRequest,
    db: AsyncSession = Depends(get_db),
) -> QuestionBulkActionOut:
    return await bulk_questions_action_svc(db, payload)


@router.get("/{question_id}", response_model=QuestionOut)
async def get_question(
    question_id: uuid.UUID,
    validation_profile_code: str = Query(default="cv_7991_thpt"),
    db: AsyncSession = Depends(get_db),
) -> QuestionOut:
    return await get_question_svc(
        db,
        question_id,
        validation_profile_code=validation_profile_code,
    )


@router.patch("/{question_id}", response_model=QuestionOut)
async def update_question(
    question_id: uuid.UUID,
    payload: QuestionUpdate,
    db: AsyncSession = Depends(get_db),
) -> QuestionOut:
    return await update_question_svc(db, question_id, payload)


@router.delete("/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_question(
    question_id: uuid.UUID,
    hard: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> None:
    await delete_question_svc(db, question_id, hard=hard)


@router.get("/{question_id}/versions", response_model=list[QuestionVersionOut])
async def list_question_versions(
    question_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> list[QuestionVersion]:
    return await list_question_versions_svc(db, question_id)


@router.post("/{question_id}/versions/{version_id}/restore", response_model=QuestionOut)
async def restore_question_version(
    question_id: uuid.UUID,
    version_id: uuid.UUID,
    validation_profile_code: str = Query(default="cv_7991_thpt"),
    db: AsyncSession = Depends(get_db),
) -> QuestionOut:
    return await restore_question_version_svc(
        db,
        question_id,
        version_id,
        validation_profile_code=validation_profile_code,
    )

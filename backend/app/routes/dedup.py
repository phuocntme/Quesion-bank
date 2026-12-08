"""Thin FastAPI routes for offline/semantic near-duplicate detection."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.routes.deps import get_db
from app.schemas.dedup import (
    DuplicateCandidateOut,
    DuplicateCheckOut,
    DuplicateCheckRequest,
    ExamDuplicatesOut,
)
from app.services.dedup.service import (
    check_exam_duplicates as check_exam_duplicates_svc,
)
from app.services.dedup.service import (
    find_duplicates_for_question as find_duplicates_for_question_svc,
)
from app.services.dedup.service import (
    find_duplicates_for_text as find_duplicates_for_text_svc,
)
from app.services.dedup.service import (
    normalize_math_for_dedup,
)

router = APIRouter(prefix="/api/dedup", tags=["dedup"])


@router.post("/check", response_model=DuplicateCheckOut)
async def check_text_duplicates(
    payload: DuplicateCheckRequest,
    db: AsyncSession = Depends(get_db),
) -> DuplicateCheckOut:
    excl = {payload.exclude_question_id} if payload.exclude_question_id else None
    candidates = await find_duplicates_for_text_svc(
        db,
        payload.text,
        question_type=payload.question_type,
        exclude_ids=excl,
        threshold=payload.threshold,
        limit=payload.limit,
    )
    return DuplicateCheckOut(
        normalized_signature=normalize_math_for_dedup(payload.text),
        candidates=candidates,
    )


@router.get("/questions/{question_id}", response_model=list[DuplicateCandidateOut])
async def get_question_duplicates(
    question_id: uuid.UUID,
    threshold: float = Query(default=0.55, ge=0.1, le=1.0),
    limit: int = Query(default=8, ge=1, le=20),
    db: AsyncSession = Depends(get_db),
) -> list[DuplicateCandidateOut]:
    return await find_duplicates_for_question_svc(
        db,
        question_id,
        threshold=threshold,
        limit=limit,
    )


@router.get("/exams/{exam_id}", response_model=ExamDuplicatesOut)
async def get_exam_duplicates(
    exam_id: uuid.UUID,
    threshold: float = Query(default=0.58, ge=0.1, le=1.0),
    db: AsyncSession = Depends(get_db),
) -> ExamDuplicatesOut:
    pairs = await check_exam_duplicates_svc(db, exam_id, threshold=threshold)
    return ExamDuplicatesOut(exam_id=exam_id, pairs=pairs)

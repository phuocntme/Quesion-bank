"""Exam CRUD, structure builder, and one-click creation from approved DOCX imports."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.routes.deps import get_db
from app.schemas.exams import (
    ExamCreate,
    ExamDetailOut,
    ExamStructureUpdate,
    ExamUpdate,
    FromImportExamsOut,
    FromImportExamsRequest,
)
from app.services.exams.service import (
    create_exam as create_exam_svc,
)
from app.services.exams.service import (
    create_exams_from_import as create_exams_from_import_svc,
)
from app.services.exams.service import (
    delete_exam as delete_exam_svc,
)
from app.services.exams.service import (
    get_exam as get_exam_svc,
)
from app.services.exams.service import (
    list_exams as list_exams_svc,
)
from app.services.exams.service import (
    update_exam as update_exam_svc,
)
from app.services.exams.service import (
    update_exam_structure as update_exam_structure_svc,
)

router = APIRouter(prefix="/api/exams", tags=["exams"])


@router.get("", response_model=list[ExamDetailOut])
async def list_exams(
    q: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    db: AsyncSession = Depends(get_db),
) -> list[ExamDetailOut]:
    return await list_exams_svc(db, q=q, status_filter=status_filter)


@router.post("", response_model=ExamDetailOut, status_code=status.HTTP_201_CREATED)
async def create_exam(
    payload: ExamCreate,
    db: AsyncSession = Depends(get_db),
) -> ExamDetailOut:
    return await create_exam_svc(db, payload)


@router.post(
    "/from-import/{import_job_id}",
    response_model=FromImportExamsOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_exams_from_import(
    import_job_id: uuid.UUID,
    payload: FromImportExamsRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> FromImportExamsOut:
    return await create_exams_from_import_svc(db, import_job_id, payload)


@router.get("/{exam_id}", response_model=ExamDetailOut)
async def get_exam(
    exam_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ExamDetailOut:
    return await get_exam_svc(db, exam_id)


@router.patch("/{exam_id}", response_model=ExamDetailOut)
async def update_exam(
    exam_id: uuid.UUID,
    payload: ExamUpdate,
    db: AsyncSession = Depends(get_db),
) -> ExamDetailOut:
    return await update_exam_svc(db, exam_id, payload)


@router.put("/{exam_id}/structure", response_model=ExamDetailOut)
async def update_exam_structure(
    exam_id: uuid.UUID,
    payload: ExamStructureUpdate,
    db: AsyncSession = Depends(get_db),
) -> ExamDetailOut:
    return await update_exam_structure_svc(db, exam_id, payload)


@router.delete("/{exam_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_exam(
    exam_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    await delete_exam_svc(db, exam_id)

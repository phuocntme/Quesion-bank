"""Exam CRUD, matrix auto-generator, 1-click swap, multi-variant shuffler & from-import routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.exam_variant import ExamVariant
from app.routes.deps import get_db
from app.schemas.exams import (
    ExamCreate,
    ExamDetailOut,
    ExamGenerateOut,
    ExamGenerateRequest,
    ExamItemSwapRequest,
    ExamStructureUpdate,
    ExamUpdate,
    ExamVariantOut,
    ExamVariantsGenerateRequest,
    FromImportExamsOut,
    FromImportExamsRequest,
)
from app.services.exams.generator import (
    generate_exam_from_matrix as generate_exam_from_matrix_svc,
)
from app.services.exams.generator import (
    swap_exam_item as swap_exam_item_svc,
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
from app.services.exams.shuffler import (
    delete_exam_variant as delete_exam_variant_svc,
)
from app.services.exams.shuffler import (
    generate_exam_variants as generate_exam_variants_svc,
)
from app.services.exams.shuffler import (
    get_exam_variant as get_exam_variant_svc,
)
from app.services.exams.shuffler import (
    list_exam_variants as list_exam_variants_svc,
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


@router.post("/generate", response_model=ExamGenerateOut, status_code=status.HTTP_201_CREATED)
async def generate_exam(
    payload: ExamGenerateRequest,
    db: AsyncSession = Depends(get_db),
) -> ExamGenerateOut:
    return await generate_exam_from_matrix_svc(db, payload)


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


@router.post("/{exam_id}/items/{item_id}/swap", response_model=ExamDetailOut)
async def swap_item(
    exam_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: ExamItemSwapRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> ExamDetailOut:
    return await swap_exam_item_svc(db, exam_id, item_id, payload)


@router.post(
    "/{exam_id}/variants",
    response_model=list[ExamVariantOut],
    status_code=status.HTTP_201_CREATED,
)
async def generate_variants(
    exam_id: uuid.UUID,
    payload: ExamVariantsGenerateRequest,
    db: AsyncSession = Depends(get_db),
) -> list[ExamVariant]:
    return await generate_exam_variants_svc(db, exam_id, payload)


@router.get("/{exam_id}/variants", response_model=list[ExamVariantOut])
async def list_variants(
    exam_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> list[ExamVariant]:
    return await list_exam_variants_svc(db, exam_id)


@router.get("/{exam_id}/variants/{variant_id}", response_model=ExamVariantOut)
async def get_variant(
    exam_id: uuid.UUID,
    variant_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ExamVariant:
    return await get_exam_variant_svc(db, exam_id, variant_id)


@router.delete("/{exam_id}/variants/{variant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_variant(
    exam_id: uuid.UUID,
    variant_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    await delete_exam_variant_svc(db, exam_id, variant_id)


@router.delete("/{exam_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_exam(
    exam_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    await delete_exam_svc(db, exam_id)

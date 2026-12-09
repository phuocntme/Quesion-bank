"""DOCX 2-stream import routes & Staging Review approval workflow."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.storage import StorageBackend
from app.models.import_job import ImportItem, ImportJob
from app.routes.deps import get_app_settings, get_db, get_storage
from app.schemas.imports import (
    ApproveCleanResult,
    DirectCommitOut,
    DirectCommitRequest,
    ImportItemOut,
    ImportItemUpdate,
    ImportJobOut,
    UnifiedConvertOut,
    UnifiedPreviewOut,
    UnifiedPreviewRequest,
)
from app.schemas.questions import QuestionOut
from app.services.imports.service import (
    approve_clean_items as approve_clean_items_svc,
)
from app.services.imports.service import (
    approve_import_item as approve_import_item_svc,
)
from app.services.imports.service import (
    get_import_job as get_import_job_svc,
)
from app.services.imports.service import (
    list_import_items as list_import_items_svc,
)
from app.services.imports.service import (
    list_import_jobs as list_import_jobs_svc,
)
from app.services.imports.service import (
    reject_import_item as reject_import_item_svc,
)
from app.services.imports.service import (
    start_docx_import as start_docx_import_svc,
)
from app.services.imports.service import (
    update_import_item as update_import_item_svc,
)
from app.services.imports.unified_service import (
    convert_document_to_workspace as convert_document_svc,
)
from app.services.imports.unified_service import (
    direct_commit_questions as direct_commit_svc,
)
from app.services.imports.unified_service import (
    preview_markdown_questions as preview_markdown_svc,
)

router = APIRouter(prefix="/api/imports", tags=["imports"])


@router.post("/docx", response_model=ImportJobOut, status_code=status.HTTP_202_ACCEPTED)
async def start_docx_import(
    request: Request,
    mode: Literal["combined", "split_pair"] = Form(...),
    validation_profile_code: str = Form(default="cv_7991_thpt"),
    exam_file: UploadFile = File(...),
    solution_file: UploadFile | None = File(default=None),
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> ImportJob:
    exam_bytes = await exam_file.read()
    sol_bytes = await solution_file.read() if solution_file is not None else None
    return await start_docx_import_svc(
        db,
        storage,
        settings,
        request.app.state.sessionmaker,
        mode=mode,
        validation_profile_code=validation_profile_code,
        exam_filename=exam_file.filename,
        exam_bytes=exam_bytes,
        solution_filename=solution_file.filename if solution_file is not None else None,
        solution_bytes=sol_bytes,
    )


@router.post("/convert-document", response_model=UnifiedConvertOut)
async def convert_document(
    file: UploadFile = File(...),
    solution_file: UploadFile | None = File(default=None),
    validation_profile_code: str = Form(default="cv_7991_thpt"),
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> UnifiedConvertOut:
    raw = await file.read()
    sol_raw = await solution_file.read() if solution_file is not None else None
    return await convert_document_svc(
        db,
        storage,
        filename=file.filename,
        raw_bytes=raw,
        solution_filename=solution_file.filename if solution_file is not None else None,
        solution_bytes=sol_raw,
        validation_profile_code=validation_profile_code,
    )


@router.post("/preview-markdown", response_model=UnifiedPreviewOut)
async def preview_markdown(
    body: UnifiedPreviewRequest,
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> UnifiedPreviewOut:
    return await preview_markdown_svc(
        db,
        storage,
        settings,
        markdown=body.markdown,
        ocr_session_id=body.ocr_session_id,
        validation_profile_code=body.validation_profile_code,
        source_label=body.source_label,
    )


@router.post("/direct-commit", response_model=DirectCommitOut, status_code=status.HTTP_201_CREATED)
async def direct_commit(
    body: DirectCommitRequest,
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> DirectCommitOut:
    return await direct_commit_svc(db, storage, settings, body)


@router.get("", response_model=list[ImportJobOut])
async def list_import_jobs(db: AsyncSession = Depends(get_db)) -> list[ImportJob]:
    return await list_import_jobs_svc(db)


@router.get("/{job_id}", response_model=ImportJobOut)
async def get_import_job(job_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> ImportJob:
    return await get_import_job_svc(db, job_id)


@router.get("/{job_id}/items", response_model=list[ImportItemOut])
async def list_import_items(
    job_id: uuid.UUID,
    status_filter: str | None = Query(default=None, alias="status"),
    match_status: str | None = Query(default=None),
    has_warnings: bool | None = Query(default=None),
    question_type: str | None = Query(default=None),
    exam_index: int | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> list[ImportItem]:
    return await list_import_items_svc(
        db,
        job_id,
        status_filter=status_filter,
        match_status=match_status,
        has_warnings=has_warnings,
        question_type=question_type,
        exam_index=exam_index,
    )


@router.patch("/{job_id}/items/{item_id}", response_model=ImportItemOut)
async def update_import_item(
    job_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: ImportItemUpdate,
    db: AsyncSession = Depends(get_db),
) -> ImportItem:
    return await update_import_item_svc(db, job_id, item_id, payload)


@router.post("/{job_id}/items/{item_id}/approve", response_model=QuestionOut)
async def approve_import_item(
    job_id: uuid.UUID,
    item_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> QuestionOut:
    return await approve_import_item_svc(db, job_id, item_id)


@router.post("/{job_id}/items/{item_id}/reject", response_model=ImportItemOut)
async def reject_import_item(
    job_id: uuid.UUID,
    item_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ImportItem:
    return await reject_import_item_svc(db, job_id, item_id)


@router.post("/{job_id}/approve-clean", response_model=ApproveCleanResult)
async def approve_clean_items(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ApproveCleanResult:
    return await approve_clean_items_svc(db, job_id)

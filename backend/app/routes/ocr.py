"""Thin FastAPI controller routes integrating standalone OCR service into Question Bank."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.storage import StorageBackend
from app.routes.deps import get_app_settings, get_db, get_storage
from app.schemas.ocr import (
    OcrCommitImportOut,
    OcrCommitImportRequest,
    OcrHealthOut,
    OcrInspectOut,
    OcrPageOut,
    OcrPageRequest,
    OcrPostprocessOut,
    OcrPostprocessRequest,
    OcrRegionOut,
    OcrRegionRequest,
    OcrSaveDraftOut,
    OcrSaveDraftRequest,
    OcrSessionOut,
    OcrSessionSummaryOut,
)
from app.services.ocr.service import (
    check_ocr_health as check_ocr_health_svc,
)
from app.services.ocr.service import (
    commit_ocr_to_import_job as commit_ocr_to_import_job_svc,
)
from app.services.ocr.service import (
    create_ocr_session as create_ocr_session_svc,
)
from app.services.ocr.service import (
    delete_ocr_session as delete_ocr_session_svc,
)
from app.services.ocr.service import (
    fetch_ocr_session_file as fetch_ocr_session_file_svc,
)
from app.services.ocr.service import (
    get_ocr_session_detail as get_ocr_session_detail_svc,
)
from app.services.ocr.service import (
    inspect_ocr_upload as inspect_ocr_upload_svc,
)
from app.services.ocr.service import (
    list_ocr_sessions as list_ocr_sessions_svc,
)
from app.services.ocr.service import (
    postprocess_ocr_session as postprocess_ocr_session_svc,
)
from app.services.ocr.service import (
    run_ocr_page as run_ocr_page_svc,
)
from app.services.ocr.service import (
    run_ocr_region as run_ocr_region_svc,
)
from app.services.ocr.service import (
    save_ocr_draft as save_ocr_draft_svc,
)

router = APIRouter(prefix="/api/ocr", tags=["ocr"])


@router.get("/health", response_model=OcrHealthOut)
async def get_ocr_health(
    settings: Settings = Depends(get_app_settings),
) -> OcrHealthOut:
    return await check_ocr_health_svc(settings)


@router.post("/inspect", response_model=OcrInspectOut)
async def inspect_upload(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_app_settings),
) -> dict:
    raw = await file.read()
    return await inspect_ocr_upload_svc(
        settings,
        filename=file.filename,
        content_type=file.content_type,
        raw_bytes=raw,
    )


@router.get("/sessions", response_model=list[OcrSessionSummaryOut])
async def list_sessions(
    settings: Settings = Depends(get_app_settings),
) -> list[dict]:
    return await list_ocr_sessions_svc(settings)


@router.post("/sessions", response_model=OcrSessionOut, status_code=status.HTTP_201_CREATED)
async def create_session(
    file: UploadFile = File(...),
    pages: str = Form(default=""),
    settings: Settings = Depends(get_app_settings),
) -> dict:
    raw = await file.read()
    return await create_ocr_session_svc(
        settings,
        filename=file.filename,
        content_type=file.content_type,
        raw_bytes=raw,
        pages=pages,
    )


@router.get("/sessions/{session_id}", response_model=OcrSessionOut)
async def get_session(
    session_id: str,
    settings: Settings = Depends(get_app_settings),
) -> dict:
    return await get_ocr_session_detail_svc(settings, session_id)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: str,
    settings: Settings = Depends(get_app_settings),
) -> None:
    await delete_ocr_session_svc(settings, session_id)


@router.post("/sessions/{session_id}/pages/{page_no}/ocr", response_model=OcrPageOut)
async def ocr_page(
    session_id: str,
    page_no: int,
    payload: OcrPageRequest,
    settings: Settings = Depends(get_app_settings),
) -> dict:
    return await run_ocr_page_svc(settings, session_id, page_no, payload)


@router.post("/sessions/{session_id}/pages/{page_no}/region", response_model=OcrRegionOut)
async def ocr_region(
    session_id: str,
    page_no: int,
    payload: OcrRegionRequest,
    settings: Settings = Depends(get_app_settings),
) -> dict:
    return await run_ocr_region_svc(settings, session_id, page_no, payload)


@router.post("/sessions/{session_id}/postprocess", response_model=OcrPostprocessOut)
async def postprocess_session(
    session_id: str,
    payload: OcrPostprocessRequest,
    settings: Settings = Depends(get_app_settings),
) -> dict:
    return await postprocess_ocr_session_svc(settings, session_id, payload)


@router.put("/sessions/{session_id}/markdown", response_model=OcrSaveDraftOut)
async def save_draft(
    session_id: str,
    payload: OcrSaveDraftRequest,
    settings: Settings = Depends(get_app_settings),
) -> dict:
    return await save_ocr_draft_svc(settings, session_id, payload.markdown)


@router.get("/sessions/{session_id}/files/{filename:path}")
async def get_session_file(
    session_id: str,
    filename: str,
    settings: Settings = Depends(get_app_settings),
) -> Response:
    content, media_type = await fetch_ocr_session_file_svc(settings, session_id, filename)
    return Response(
        content=content,
        media_type=media_type,
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.post(
    "/sessions/{session_id}/commit-import",
    response_model=OcrCommitImportOut,
    status_code=status.HTTP_201_CREATED,
)
async def commit_to_import(
    session_id: str,
    payload: OcrCommitImportRequest,
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> OcrCommitImportOut:
    return await commit_ocr_to_import_job_svc(db, storage, settings, session_id, payload)

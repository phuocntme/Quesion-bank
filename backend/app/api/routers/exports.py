"""Export job creation, status/log polling, protected download, and toolchain health."""

from __future__ import annotations

import re
import urllib.parse
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DEFAULT_OWNER_ID, get_app_settings, get_db, get_storage
from app.core.config import Settings
from app.core.storage import StorageBackend
from app.core.tasks import enqueue_export_job
from app.models.collection import ExamCollection
from app.models.exam import Exam
from app.models.export_job import ExportJob
from app.models.job_record import JobRecord
from app.schemas.exports import ExportCreate, ExportJobOut, ToolchainStatusOut
from app.services.export.toolchain import ToolchainRunner

router = APIRouter(prefix="/api/exports", tags=["exports"])

_SAFE_ASCII_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]")


class ExportLogOut(BaseModel):
    id: uuid.UUID
    status: str
    log_text: str | None = None
    error_message: str | None = None


@router.get("/toolchain-status", response_model=ToolchainStatusOut)
async def get_toolchain_status(
    settings: Settings = Depends(get_app_settings),
) -> dict:
    """Return availability and versions of xelatex, dvisvgm, pandoc, and rsvg-convert."""
    return await ToolchainRunner(settings).check_health()


@router.post("", response_model=ExportJobOut, status_code=status.HTTP_202_ACCEPTED)
async def start_export(
    request: Request,
    payload: ExportCreate,
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> ExportJob:
    """Validate target exam/collection, queue ExportJob + JobRecord, and launch worker."""
    if payload.target_type == "exam":
        target = await db.get(Exam, payload.target_id)
        if target is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy đề thi để xuất.",
            )
    else:
        target = await db.get(ExamCollection, payload.target_id)
        if target is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy tuyển tập để xuất.",
            )

    job_record = JobRecord(
        id=uuid.uuid4(),
        job_type="export",
        status="queued",
        progress_pct=0,
        stage_message="Đã tiếp nhận yêu cầu xuất tệp, đang chờ xử lý...",
    )
    export_job = ExportJob(
        id=uuid.uuid4(),
        job_record_id=job_record.id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        format=payload.format,
        mode=payload.mode,
        options_json=dict(payload.options_json),
        status="queued",
        owner_id=DEFAULT_OWNER_ID,
    )
    db.add(job_record)
    await db.flush()
    db.add(export_job)
    await db.commit()
    await db.refresh(export_job)

    await enqueue_export_job(
        export_job.id,
        job_record.id,
        settings=settings,
        session_factory=request.app.state.sessionmaker,
        storage=storage,
    )
    return export_job


@router.get("", response_model=list[ExportJobOut])
async def list_export_jobs(
    target_type: str | None = Query(default=None),
    target_id: uuid.UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    db: AsyncSession = Depends(get_db),
) -> list[ExportJob]:
    """List up to 50 most recent export jobs with optional filters."""
    stmt = select(ExportJob)
    if target_type:
        stmt = stmt.where(ExportJob.target_type == target_type)
    if target_id is not None:
        stmt = stmt.where(ExportJob.target_id == target_id)
    if status_filter:
        stmt = stmt.where(ExportJob.status == status_filter)
    res = await db.execute(stmt.order_by(ExportJob.created_at.desc()).limit(50))
    return list(res.scalars().all())


@router.get("/{export_id}", response_model=ExportJobOut)
async def get_export_job(
    export_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ExportJob:
    job = await db.get(ExportJob, export_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tác vụ xuất tệp.",
        )
    return job


@router.get("/{export_id}/log", response_model=ExportLogOut)
async def get_export_log(
    export_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ExportLogOut:
    job = await db.get(ExportJob, export_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tác vụ xuất tệp.",
        )
    return ExportLogOut(
        id=job.id,
        status=job.status,
        log_text=job.log_text,
        error_message=job.error_message,
    )


@router.get("/{export_id}/download")
async def download_export_output(
    export_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> Response:
    """Serve completed export file with attachment headers (never exposed via /media/*)."""
    job = await db.get(ExportJob, export_id)
    if job is None or job.status != "completed" or not job.output_file_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tệp xuất bản không tồn tại hoặc chưa hoàn tất.",
        )

    try:
        file_path = storage.get_path(job.output_file_key)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tệp kết quả trên hệ thống lưu trữ.",
        )

    raw_name = job.output_filename or file_path.name
    ascii_name = _SAFE_ASCII_FILENAME_RE.sub("_", raw_name)
    utf8_quoted = urllib.parse.quote(raw_name)
    disposition = f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{utf8_quoted}"

    headers = {
        "Content-Disposition": disposition,
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
    }
    media_type = job.output_mime_type or "application/octet-stream"

    if settings.media_serve_mode == "x_accel":
        return Response(
            status_code=status.HTTP_200_OK,
            headers={
                "X-Accel-Redirect": f"/_internal_media/{job.output_file_key}",
                "Content-Type": media_type,
                **headers,
            },
        )
    return FileResponse(path=file_path, media_type=media_type, headers=headers)

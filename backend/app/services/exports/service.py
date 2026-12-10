"""Export job creation, status/log polling, protected download resolution, and toolchain health."""

from __future__ import annotations

import re
import urllib.parse
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import DEFAULT_OWNER_ID, Settings
from app.core.exceptions import BadRequestError, NotFoundError
from app.core.storage import StorageBackend
from app.core.toolchain import ToolchainRunner
from app.models.collection import ExamCollection
from app.models.exam import Exam, ExamItem
from app.models.exam_variant import ExamVariant
from app.models.export_job import ExportJob
from app.models.job_record import JobRecord
from app.schemas.exports import ExportCreate, ExportLogOut
from app.services.jobs.dispatcher import enqueue_export_job

_SAFE_ASCII_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]")


@dataclass(slots=True)
class ExportDownloadResolution:
    file_path: Path
    media_type: str
    headers: dict[str, str]
    x_accel_redirect: str | None = None


async def get_toolchain_status(settings: Settings) -> dict[str, Any]:
    """Return availability and versions of xelatex, dvisvgm, pandoc, and rsvg-convert."""
    return await ToolchainRunner(settings).check_health()


async def start_export(
    db: AsyncSession,
    storage: StorageBackend,
    settings: Settings,
    session_factory: Callable[[], AsyncSession],
    payload: ExportCreate,
    *,
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> ExportJob:
    """Validate target exam/variant/collection, queue ExportJob + JobRecord, and launch worker."""
    if payload.target_type == "exam":
        target = await db.get(Exam, payload.target_id)
        if target is None:
            raise NotFoundError("Không tìm thấy đề thi để xuất.")
        has_item = (
            await db.execute(
                select(ExamItem.id).where(ExamItem.exam_id == payload.target_id).limit(1)
            )
        ).first()
        if has_item is None:
            raise BadRequestError(
                "Đề thi chưa có câu hỏi nào để xuất. "
                "Hãy thêm câu hỏi và bấm 'Lưu cấu trúc' trước khi xuất tệp."
            )
    elif payload.target_type == "variant":
        target = await db.get(ExamVariant, payload.target_id)
        if target is None:
            raise NotFoundError("Không tìm thấy mã đề để xuất.")
        perm_items = sum(
            len(sec.get("items") or [])
            for sec in ((target.permutation_json or {}).get("sections") or [])
        )
        has_item = (
            await db.execute(select(ExamItem.id).where(ExamItem.exam_id == target.exam_id).limit(1))
        ).first()
        if has_item is None or perm_items == 0:
            raise BadRequestError(
                "Mã đề này chưa có câu hỏi nào. "
                "Hãy thêm câu hỏi vào đề gốc, lưu cấu trúc và trộn lại mã đề trước khi xuất."
            )
    elif payload.target_type == "exam_variants_bundle":
        if payload.format != "bundle_zip":
            raise BadRequestError("Xuất gộp nhiều mã đề yêu cầu định dạng 'bundle_zip'.")
        target = await db.get(Exam, payload.target_id)
        if target is None:
            raise NotFoundError("Không tìm thấy đề thi để xuất gộp mã đề.")
        has_item = (
            await db.execute(
                select(ExamItem.id).where(ExamItem.exam_id == payload.target_id).limit(1)
            )
        ).first()
        if has_item is None:
            raise BadRequestError(
                "Đề thi chưa có câu hỏi nào để xuất. "
                "Hãy thêm câu hỏi và bấm 'Lưu cấu trúc' trước khi xuất tệp."
            )
        v_res = await db.execute(
            select(ExamVariant.id).where(ExamVariant.exam_id == payload.target_id).limit(1)
        )
        if v_res.first() is None:
            raise BadRequestError("Đề thi chưa có mã đề nào. Hãy trộn mã đề trước khi xuất gộp.")
    else:
        target = await db.get(ExamCollection, payload.target_id)
        if target is None:
            raise NotFoundError("Không tìm thấy tuyển tập để xuất.")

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
        owner_id=owner_id,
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
        session_factory=session_factory,
        storage=storage,
    )
    return export_job


async def list_export_jobs(
    db: AsyncSession,
    *,
    target_type: str | None = None,
    target_id: uuid.UUID | None = None,
    status_filter: str | None = None,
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


async def get_export_job(db: AsyncSession, export_id: uuid.UUID) -> ExportJob:
    """Fetch ExportJob by ID or raise NotFoundError."""
    job = await db.get(ExportJob, export_id)
    if job is None:
        raise NotFoundError("Không tìm thấy tác vụ xuất tệp.")
    return job


async def get_export_log(db: AsyncSession, export_id: uuid.UUID) -> ExportLogOut:
    """Return ExportLogOut for a given ExportJob."""
    job = await get_export_job(db, export_id)
    return ExportLogOut(
        id=job.id,
        status=job.status,
        log_text=job.log_text,
        error_message=job.error_message,
    )


async def resolve_export_download(
    db: AsyncSession,
    export_id: uuid.UUID,
    storage: StorageBackend,
    settings: Settings,
) -> ExportDownloadResolution:
    """Validate completed export file and return attachment headers + X-Accel metadata."""
    job = await db.get(ExportJob, export_id)
    if job is None or job.status != "completed" or not job.output_file_key:
        raise NotFoundError("Tệp xuất bản không tồn tại hoặc chưa hoàn tất.")

    try:
        file_path = storage.get_path(job.output_file_key)
    except ValueError as exc:
        raise BadRequestError(str(exc)) from exc

    if not file_path.is_file():
        raise NotFoundError("Không tìm thấy tệp kết quả trên hệ thống lưu trữ.")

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
        return ExportDownloadResolution(
            file_path=file_path,
            media_type=media_type,
            headers={
                "X-Accel-Redirect": f"/_internal_media/{job.output_file_key}",
                "Content-Type": media_type,
                **headers,
            },
            x_accel_redirect=f"/_internal_media/{job.output_file_key}",
        )

    return ExportDownloadResolution(
        file_path=file_path,
        media_type=media_type,
        headers=headers,
        x_accel_redirect=None,
    )

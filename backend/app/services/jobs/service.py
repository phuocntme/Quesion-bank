"""JobRecord lookup, progress updates, and SSE streaming service."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.job_record import JobRecord


async def get_job_record(db: AsyncSession, job_id: uuid.UUID) -> JobRecord:
    """Fetch JobRecord by ID or raise NotFoundError."""
    job = await db.get(JobRecord, job_id)
    if job is None:
        raise NotFoundError("Không tìm thấy job.")
    return job


async def ensure_job_exists(
    session_factory: Callable[[], Any],
    job_id: uuid.UUID,
) -> None:
    """Verify JobRecord exists in an independent short-lived session."""
    async with session_factory() as check_db:
        initial = await check_db.get(JobRecord, job_id)
        if initial is None:
            raise NotFoundError("Không tìm thấy job.")


async def update_job_record(
    session: AsyncSession,
    job_record: JobRecord,
    *,
    status: str,
    progress_pct: int,
    stage_message: str,
    result_json: dict[str, Any] | None = None,
    error_message: str | None = None,
    commit: bool = True,
) -> None:
    """Update JobRecord progress fields and optionally commit."""
    job_record.status = status
    job_record.progress_pct = progress_pct
    job_record.stage_message = stage_message
    if result_json is not None:
        job_record.result_json = result_json
    if error_message is not None:
        job_record.error_message = error_message
    if commit:
        await session.commit()


async def stream_job_progress_events(
    job_id: uuid.UUID,
    session_factory: Callable[[], Any],
    is_disconnected: Callable[[], Awaitable[bool]],
) -> AsyncIterator[str]:
    """Yield SSE formatted progress and heartbeat frames until terminal state or disconnect."""
    last_snapshot: tuple[str, int, str] | None = None
    last_heartbeat = time.monotonic()

    while True:
        if await is_disconnected():
            break

        async with session_factory() as db:
            job = await db.get(JobRecord, job_id)
            if job is None:
                break
            snap = (job.status, job.progress_pct, job.stage_message)
            if snap != last_snapshot:
                last_snapshot = snap
                payload = {
                    "id": str(job.id),
                    "job_type": job.job_type,
                    "status": job.status,
                    "progress_pct": job.progress_pct,
                    "stage_message": job.stage_message,
                    "result_json": job.result_json,
                    "error_message": job.error_message,
                }
                yield f"event: progress\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
                last_heartbeat = time.monotonic()

            if job.status in ("completed", "failed"):
                break

        now = time.monotonic()
        if now - last_heartbeat >= 15.0:
            yield ": heartbeat\n\n"
            last_heartbeat = now

        await asyncio.sleep(0.35)

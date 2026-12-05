"""Job progress polling and Server-Sent Events (SSE) router."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.models.job_record import JobRecord
from app.schemas.jobs import JobRecordOut

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("/{job_id}", response_model=JobRecordOut)
async def get_job_status(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> JobRecord:
    job = await db.get(JobRecord, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy job.")
    return job


@router.get("/{job_id}/events")
async def stream_job_events(job_id: uuid.UUID, request: Request) -> StreamingResponse:
    session_factory = request.app.state.sessionmaker

    async with session_factory() as check_db:
        initial = await check_db.get(JobRecord, job_id)
        if initial is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy job.")

    async def event_generator() -> AsyncIterator[str]:
        last_snapshot: tuple[str, int, str] | None = None
        last_heartbeat = time.monotonic()

        while True:
            if await request.is_disconnected():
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

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

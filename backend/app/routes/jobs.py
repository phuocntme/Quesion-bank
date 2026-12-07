"""Job progress polling and Server-Sent Events (SSE) routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job_record import JobRecord
from app.routes.deps import get_db
from app.schemas.jobs import JobRecordOut
from app.services.jobs.service import (
    ensure_job_exists,
    get_job_record,
    stream_job_progress_events,
)

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("/{job_id}", response_model=JobRecordOut)
async def get_job_status(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> JobRecord:
    return await get_job_record(db, job_id)


@router.get("/{job_id}/events")
async def stream_job_events(job_id: uuid.UUID, request: Request) -> StreamingResponse:
    session_factory = request.app.state.sessionmaker
    await ensure_job_exists(session_factory, job_id)

    return StreamingResponse(
        stream_job_progress_events(job_id, session_factory, request.is_disconnected),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

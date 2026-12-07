"""Export job creation, status/log polling, protected download, and toolchain health routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.storage import StorageBackend
from app.models.export_job import ExportJob
from app.routes.deps import get_app_settings, get_db, get_storage
from app.schemas.exports import (
    ExportCreate,
    ExportJobOut,
    ExportLogOut,
    ToolchainStatusOut,
)
from app.services.exports.service import (
    get_export_job as get_export_job_svc,
)
from app.services.exports.service import (
    get_export_log as get_export_log_svc,
)
from app.services.exports.service import (
    get_toolchain_status as get_toolchain_status_svc,
)
from app.services.exports.service import (
    list_export_jobs as list_export_jobs_svc,
)
from app.services.exports.service import (
    resolve_export_download,
)
from app.services.exports.service import (
    start_export as start_export_svc,
)

router = APIRouter(prefix="/api/exports", tags=["exports"])


@router.get("/toolchain-status", response_model=ToolchainStatusOut)
async def get_toolchain_status(
    settings: Settings = Depends(get_app_settings),
) -> dict:
    """Return availability and versions of xelatex, dvisvgm, pandoc, and rsvg-convert."""
    return await get_toolchain_status_svc(settings)


@router.post("", response_model=ExportJobOut, status_code=status.HTTP_202_ACCEPTED)
async def start_export(
    request: Request,
    payload: ExportCreate,
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> ExportJob:
    """Validate target exam/collection, queue ExportJob + JobRecord, and launch worker."""
    return await start_export_svc(
        db,
        storage,
        settings,
        request.app.state.sessionmaker,
        payload,
    )


@router.get("", response_model=list[ExportJobOut])
async def list_export_jobs(
    target_type: str | None = Query(default=None),
    target_id: uuid.UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    db: AsyncSession = Depends(get_db),
) -> list[ExportJob]:
    """List up to 50 most recent export jobs with optional filters."""
    return await list_export_jobs_svc(
        db,
        target_type=target_type,
        target_id=target_id,
        status_filter=status_filter,
    )


@router.get("/{export_id}", response_model=ExportJobOut)
async def get_export_job(
    export_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ExportJob:
    return await get_export_job_svc(db, export_id)


@router.get("/{export_id}/log", response_model=ExportLogOut)
async def get_export_log(
    export_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ExportLogOut:
    return await get_export_log_svc(db, export_id)


@router.get("/{export_id}/download")
async def download_export_output(
    export_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> Response:
    """Serve completed export file with attachment headers (never exposed via /media/*)."""
    res = await resolve_export_download(db, export_id, storage, settings)
    if res.x_accel_redirect is not None:
        return Response(status_code=status.HTTP_200_OK, headers=res.headers)
    return FileResponse(path=res.file_path, media_type=res.media_type, headers=res.headers)

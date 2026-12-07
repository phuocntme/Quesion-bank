"""Protected media serving (/media/*) and asset upload (/api/assets/upload) routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.storage import StorageBackend
from app.routes.deps import get_app_settings, get_db, get_storage
from app.schemas.questions import AssetOut
from app.services.assets.media_service import resolve_media_asset_response, upload_media_asset

router = APIRouter(tags=["media"])


@router.get("/media/{key:path}")
async def serve_media(
    key: str,
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> Response:
    res = resolve_media_asset_response(key, storage, settings)
    if res.x_accel_redirect is not None:
        return Response(status_code=status.HTTP_200_OK, headers=res.headers)
    return FileResponse(path=res.file_path, media_type=res.media_type, headers=res.headers)


@router.post("/api/assets/upload", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
async def upload_asset(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> AssetOut:
    raw = await file.read()
    return await upload_media_asset(
        db,
        storage,
        filename=file.filename,
        content_type=file.content_type,
        raw=raw,
    )

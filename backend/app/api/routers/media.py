"""Protected media serving (/media/*) and asset upload (/api/assets/upload)."""

from __future__ import annotations

import io
import mimetypes
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from PIL import Image
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings, get_db, get_storage
from app.core.config import Settings
from app.core.storage import StorageBackend, sanitize_svg
from app.models.asset import Asset
from app.schemas.questions import AssetOut

router = APIRouter(tags=["media"])

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB per figure upload
_ALLOWED_EXTS = {"png", "jpg", "jpeg", "webp", "gif", "svg"}
_SERVABLE_MEDIA_EXTS = {
    "png",
    "jpg",
    "jpeg",
    "webp",
    "gif",
    "svg",
    "bmp",
    "tif",
    "tiff",
    "emf",
    "wmf",
}


@router.get("/media/{key:path}")
async def serve_media(
    key: str,
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> Response:
    try:
        file_path = storage.get_path(key)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    ext = file_path.suffix.lstrip(".").lower()
    if ext not in _SERVABLE_MEDIA_EXTS or not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tệp không tồn tại.")

    if ext == "svg":
        media_type = "image/svg+xml"
    else:
        mime, _ = mimetypes.guess_type(str(file_path))
        media_type = mime or "application/octet-stream"

    sec_headers: dict[str, str] = {"X-Content-Type-Options": "nosniff"}
    if media_type == "image/svg+xml":
        sec_headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'unsafe-inline'; sandbox"
        )

    if settings.media_serve_mode == "x_accel":
        return Response(
            status_code=status.HTTP_200_OK,
            headers={
                "X-Accel-Redirect": f"/_internal_media/{key}",
                "Content-Type": media_type,
                "Cache-Control": "private, max-age=86400",
                **sec_headers,
            },
        )
    return FileResponse(path=file_path, media_type=media_type, headers=sec_headers)


@router.post("/api/assets/upload", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
async def upload_asset(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> AssetOut:
    filename = file.filename or "upload.png"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in _ALLOWED_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Chỉ hỗ trợ ảnh PNG, JPG, WebP, GIF hoặc SVG.",
        )

    raw = await file.read()
    if not raw or len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tệp ảnh rỗng hoặc vượt quá giới hạn 10MB.",
        )

    if ext == "svg" or file.content_type == "image/svg+xml":
        try:
            cleaned = sanitize_svg(raw)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        stored = storage.put_bytes(cleaned, "svg", "image/svg+xml")
        svg_stmt = (
            pg_insert(Asset)
            .values(
                id=uuid.uuid4(),
                kind="svg",
                source_code=cleaned.decode("utf-8"),
                file_path=stored.key,
                rendered_svg_path=stored.key,
                sha256=stored.sha256,
                mime_type="image/svg+xml",
                byte_size=stored.byte_size,
            )
            .on_conflict_do_nothing(
                index_elements=["sha256"],
                index_where=text("kind = 'svg' AND sha256 IS NOT NULL"),
            )
        )
        await db.execute(svg_stmt)
        await db.commit()

        existing_res = await db.execute(
            select(Asset).where(Asset.kind == "svg", Asset.sha256 == stored.sha256)
        )
        asset = existing_res.scalar_one()
        return AssetOut(
            id=asset.id,
            kind=asset.kind,
            file_path=asset.file_path,
            url=storage.url(asset.file_path) if asset.file_path else None,
            sha256=asset.sha256,
            mime_type=asset.mime_type,
            byte_size=asset.byte_size,
            width_px=asset.width_px,
            height_px=asset.height_px,
            width_cm=asset.width_cm,
            caption=asset.caption,
            created_at=asset.created_at,
        )

    mime_map = {
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "webp": "image/webp",
        "gif": "image/gif",
    }
    mime = mime_map[ext]
    try:
        with Image.open(io.BytesIO(raw)) as img:
            width_px, height_px = img.size
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không thể đọc dữ liệu ảnh hợp lệ.",
        ) from exc

    stored = storage.put_bytes(raw, ext, mime)
    stmt = (
        pg_insert(Asset)
        .values(
            id=uuid.uuid4(),
            kind="image",
            file_path=stored.key,
            sha256=stored.sha256,
            mime_type=stored.mime_type,
            byte_size=stored.byte_size,
            width_px=width_px,
            height_px=height_px,
        )
        .on_conflict_do_nothing(
            index_elements=["sha256"],
            index_where=text("kind = 'image' AND sha256 IS NOT NULL"),
        )
    )
    await db.execute(stmt)
    await db.commit()

    res = await db.execute(
        select(Asset).where(Asset.kind == "image", Asset.sha256 == stored.sha256)
    )
    asset = res.scalar_one()
    return AssetOut(
        id=asset.id,
        kind=asset.kind,
        file_path=asset.file_path,
        url=storage.url(asset.file_path) if asset.file_path else None,
        sha256=asset.sha256,
        mime_type=asset.mime_type,
        byte_size=asset.byte_size,
        width_px=asset.width_px,
        height_px=asset.height_px,
        width_cm=asset.width_cm,
        caption=asset.caption,
        created_at=asset.created_at,
    )

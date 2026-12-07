"""Media serving validation, upload handling, SVG sanitization, and SHA-256 dedup upsert."""

from __future__ import annotations

import io
import logging
import mimetypes
import uuid
from dataclasses import dataclass
from pathlib import Path

from PIL import Image
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import BadRequestError, NotFoundError
from app.core.storage import StorageBackend, sanitize_svg
from app.models.asset import Asset
from app.schemas.questions import AssetOut

logger = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB per figure upload
ALLOWED_UPLOAD_EXTS = frozenset({"png", "jpg", "jpeg", "webp", "gif", "svg"})
SERVABLE_MEDIA_EXTS = frozenset(
    {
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
)
_RASTER_MIME_MAP: dict[str, str] = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
}


@dataclass(slots=True)
class MediaServeResolution:
    file_path: Path
    media_type: str
    headers: dict[str, str]
    x_accel_redirect: str | None = None


def resolve_media_asset_response(
    key: str,
    storage: StorageBackend,
    settings: Settings,
) -> MediaServeResolution:
    """Validate media key, extension whitelist, and build secure HTTP serve metadata."""
    try:
        file_path = storage.get_path(key)
    except ValueError as exc:
        raise BadRequestError(str(exc)) from exc

    ext = file_path.suffix.lstrip(".").lower()
    if ext not in SERVABLE_MEDIA_EXTS or not file_path.is_file():
        raise NotFoundError("Tệp không tồn tại.")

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
        return MediaServeResolution(
            file_path=file_path,
            media_type=media_type,
            headers={
                "X-Accel-Redirect": f"/_internal_media/{key}",
                "Content-Type": media_type,
                "Cache-Control": "private, max-age=86400",
                **sec_headers,
            },
            x_accel_redirect=f"/_internal_media/{key}",
        )

    return MediaServeResolution(
        file_path=file_path,
        media_type=media_type,
        headers=sec_headers,
        x_accel_redirect=None,
    )


async def upsert_image_or_svg_bytes(
    db: AsyncSession,
    storage: StorageBackend,
    *,
    raw: bytes,
    ext: str,
    mime_type: str | None = None,
    width_px: int | None = None,
    height_px: int | None = None,
    commit: bool = True,
    raise_on_unsafe_svg: bool = True,
) -> Asset | None:
    """Sanitize SVG or store raster image and dedup-upsert into assets via SHA-256."""
    clean_ext = ext.lower().lstrip(".")
    is_svg = clean_ext == "svg" or mime_type == "image/svg+xml"

    if is_svg:
        try:
            cleaned = sanitize_svg(raw)
        except ValueError as exc:
            if raise_on_unsafe_svg:
                raise BadRequestError(str(exc)) from exc
            logger.warning("Skipped invalid/unsafe embedded SVG: %s", exc)
            return None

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
        if commit:
            await db.commit()
        else:
            await db.flush()

        existing_res = await db.execute(
            select(Asset).where(Asset.kind == "svg", Asset.sha256 == stored.sha256)
        )
        return existing_res.scalar_one()

    resolved_mime = mime_type or _RASTER_MIME_MAP.get(clean_ext, "application/octet-stream")
    stored = storage.put_bytes(raw, clean_ext, resolved_mime)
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
    if commit:
        await db.commit()
    else:
        await db.flush()

    res = await db.execute(
        select(Asset).where(Asset.kind == "image", Asset.sha256 == stored.sha256)
    )
    return res.scalar_one()


async def upload_media_asset(
    db: AsyncSession,
    storage: StorageBackend,
    *,
    filename: str | None,
    content_type: str | None,
    raw: bytes,
) -> AssetOut:
    """Validate uploaded image/SVG file, deduplicate by SHA-256, and return AssetOut."""
    resolved_name = filename or "upload.png"
    ext = resolved_name.rsplit(".", 1)[-1].lower() if "." in resolved_name else ""
    if ext not in ALLOWED_UPLOAD_EXTS:
        raise BadRequestError("Chỉ hỗ trợ ảnh PNG, JPG, WebP, GIF hoặc SVG.")

    if not raw or len(raw) > MAX_UPLOAD_BYTES:
        raise BadRequestError("Tệp ảnh rỗng hoặc vượt quá giới hạn 10MB.")

    is_svg = ext == "svg" or content_type == "image/svg+xml"
    width_px: int | None = None
    height_px: int | None = None
    mime: str | None = "image/svg+xml" if is_svg else _RASTER_MIME_MAP[ext]

    if not is_svg:
        try:
            with Image.open(io.BytesIO(raw)) as img:
                width_px, height_px = img.size
        except Exception as exc:
            raise BadRequestError("Không thể đọc dữ liệu ảnh hợp lệ.") from exc

    asset = await upsert_image_or_svg_bytes(
        db,
        storage,
        raw=raw,
        ext="svg" if is_svg else ext,
        mime_type=mime,
        width_px=width_px,
        height_px=height_px,
        commit=True,
        raise_on_unsafe_svg=True,
    )
    assert asset is not None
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

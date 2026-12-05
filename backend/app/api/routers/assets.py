"""Vector figure assets (variation table, 2D plot, TikZ, SVG) & TikZ preview endpoints."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings, get_db, get_storage
from app.core.config import Settings
from app.core.storage import StorageBackend, sanitize_svg
from app.models.asset import Asset
from app.schemas.figures import (
    FunctionPlot2DSpec,
    TikzPreviewRequest,
    TikzPreviewResponse,
    TikzTemplateOut,
    VariationTableSpec,
    VectorAssetCreate,
    VectorAssetOut,
    VectorAssetUpdate,
)
from app.services.export.font_map import validate_font_key
from app.services.export.toolchain import ToolchainRunner, assert_safe_latex
from app.services.figures.expr_parser import validate_math_expr
from app.services.figures.function_plot_2d import render_function_plot_svg
from app.services.figures.tikz_compiler import compile_tikz_to_svg, compute_tikz_cache_key
from app.services.figures.tikz_templates import list_tikz_templates
from app.services.figures.variation_table import render_variation_table_svg

router = APIRouter(prefix="/api/assets", tags=["assets"])

VectorAssetKind = Literal["variation_table", "function_plot_2d", "tikz", "svg"]
_VECTOR_KINDS = ("variation_table", "function_plot_2d", "tikz", "svg")
_TIKZ_PREVIEW_CACHE: dict[str, tuple[bytes, str]] = {}
_MAX_PREVIEW_CACHE = 128


def _to_vector_asset_out(asset: Asset) -> VectorAssetOut:
    url = f"/media/{asset.file_path}" if asset.file_path else None
    rendered_url = f"/media/{asset.rendered_svg_path}" if asset.rendered_svg_path else None
    return VectorAssetOut(
        id=asset.id,
        kind=asset.kind,
        spec_json=asset.spec_json,
        source_code=asset.source_code,
        file_path=asset.file_path,
        rendered_svg_path=asset.rendered_svg_path,
        url=url,
        rendered_svg_url=rendered_url,
        sha256=asset.sha256,
        mime_type=asset.mime_type,
        byte_size=asset.byte_size,
        width_px=asset.width_px,
        height_px=asset.height_px,
        width_cm=asset.width_cm,
        caption=asset.caption,
        created_at=asset.created_at,
        updated_at=asset.updated_at,
    )


def _store_tikz_cache(cache_key: str, svg_bytes: bytes, log_text: str) -> None:
    if len(_TIKZ_PREVIEW_CACHE) >= _MAX_PREVIEW_CACHE:
        oldest_key = next(iter(_TIKZ_PREVIEW_CACHE))
        _TIKZ_PREVIEW_CACHE.pop(oldest_key, None)
    _TIKZ_PREVIEW_CACHE[cache_key] = (svg_bytes, log_text)


def _render_variation_svg_bytes(spec_json: dict | None) -> tuple[VariationTableSpec, bytes]:
    if not isinstance(spec_json, dict):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Thiếu spec_json hợp lệ cho bảng biến thiên.",
        )
    try:
        spec = VariationTableSpec.model_validate(spec_json)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    svg_text = render_variation_table_svg(spec)
    return spec, sanitize_svg(svg_text.encode("utf-8"))


def _render_plot_svg_bytes(spec_json: dict | None) -> tuple[FunctionPlot2DSpec, bytes]:
    if not isinstance(spec_json, dict):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Thiếu spec_json hợp lệ cho đồ thị hàm số.",
        )
    try:
        spec = FunctionPlot2DSpec.model_validate(spec_json)
        for curve in spec.curves:
            validate_math_expr(curve.expr)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    svg_text = render_function_plot_svg(spec)
    return spec, sanitize_svg(svg_text.encode("utf-8"))


async def _resolve_tikz_svg(
    source_code: str,
    db: AsyncSession,
    storage: StorageBackend,
    settings: Settings,
) -> tuple[str | None, str | None, str | None, int | None]:
    cache_key = compute_tikz_cache_key(source_code)
    cached = _TIKZ_PREVIEW_CACHE.get(cache_key)
    if cached is not None:
        svg_bytes, _ = cached
        stored = storage.put_bytes(svg_bytes, "svg", "image/svg+xml")
        return stored.key, stored.sha256, stored.mime_type, stored.byte_size

    existing_res = await db.execute(
        select(Asset)
        .where(
            Asset.kind == "tikz",
            Asset.source_code == source_code,
            Asset.rendered_svg_path.isnot(None),
        )
        .order_by(Asset.created_at.desc())
        .limit(1)
    )
    existing = existing_res.scalar_one_or_none()
    if existing and existing.rendered_svg_path:
        try:
            existing_path = storage.get_path(existing.rendered_svg_path)
            if existing_path.is_file():
                return (
                    existing.rendered_svg_path,
                    existing.sha256,
                    existing.mime_type or "image/svg+xml",
                    existing.byte_size,
                )
        except ValueError:
            pass

    try:
        res = await compile_tikz_to_svg(source_code, ToolchainRunner(settings))
    except Exception:
        return None, None, None, None

    if res.ok and res.svg_bytes:
        stored = storage.put_bytes(res.svg_bytes, "svg", "image/svg+xml")
        _store_tikz_cache(cache_key, res.svg_bytes, res.log)
        return stored.key, stored.sha256, stored.mime_type, stored.byte_size
    return None, None, None, None


@router.get("/vector", response_model=list[VectorAssetOut])
async def list_vector_assets(
    kind: VectorAssetKind | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> list[VectorAssetOut]:
    stmt = select(Asset)
    if kind is not None:
        stmt = stmt.where(Asset.kind == kind)
    else:
        stmt = stmt.where(Asset.kind.in_(_VECTOR_KINDS))
    res = await db.execute(stmt.order_by(Asset.created_at.desc()))
    return [_to_vector_asset_out(asset) for asset in res.scalars().all()]


@router.post("/vector", response_model=VectorAssetOut, status_code=status.HTTP_201_CREATED)
async def create_vector_asset(
    payload: VectorAssetCreate,
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> VectorAssetOut:
    if payload.kind == "variation_table":
        spec, clean_svg = _render_variation_svg_bytes(payload.spec_json)
        stored = storage.put_bytes(clean_svg, "svg", "image/svg+xml")
        asset = Asset(
            id=uuid.uuid4(),
            kind="variation_table",
            spec_json=spec.model_dump(),
            file_path=stored.key,
            rendered_svg_path=stored.key,
            sha256=stored.sha256,
            mime_type="image/svg+xml",
            byte_size=stored.byte_size,
            width_px=spec.width_px,
            width_cm=payload.width_cm,
            caption=payload.caption,
        )
        db.add(asset)
        await db.commit()
        await db.refresh(asset)
        return _to_vector_asset_out(asset)

    if payload.kind == "function_plot_2d":
        spec, clean_svg = _render_plot_svg_bytes(payload.spec_json)
        stored = storage.put_bytes(clean_svg, "svg", "image/svg+xml")
        asset = Asset(
            id=uuid.uuid4(),
            kind="function_plot_2d",
            spec_json=spec.model_dump(),
            file_path=stored.key,
            rendered_svg_path=stored.key,
            sha256=stored.sha256,
            mime_type="image/svg+xml",
            byte_size=stored.byte_size,
            width_px=spec.width_px,
            height_px=spec.height_px,
            width_cm=payload.width_cm,
            caption=payload.caption,
        )
        db.add(asset)
        await db.commit()
        await db.refresh(asset)
        return _to_vector_asset_out(asset)

    if payload.kind == "svg":
        if not payload.source_code or not payload.source_code.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Thiếu mã nguồn SVG.",
            )
        try:
            clean_svg = sanitize_svg(payload.source_code.encode("utf-8"))
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        stored = storage.put_bytes(clean_svg, "svg", "image/svg+xml")
        stmt = (
            pg_insert(Asset)
            .values(
                id=uuid.uuid4(),
                kind="svg",
                source_code=clean_svg.decode("utf-8"),
                file_path=stored.key,
                rendered_svg_path=stored.key,
                sha256=stored.sha256,
                mime_type="image/svg+xml",
                byte_size=stored.byte_size,
                width_cm=payload.width_cm,
                caption=payload.caption,
            )
            .on_conflict_do_nothing(
                index_elements=["sha256"],
                index_where=text("kind = 'svg' AND sha256 IS NOT NULL"),
            )
        )
        await db.execute(stmt)
        await db.commit()
        res = await db.execute(
            select(Asset).where(Asset.kind == "svg", Asset.sha256 == stored.sha256)
        )
        return _to_vector_asset_out(res.scalar_one())

    # kind == "tikz"
    if not payload.source_code or not payload.source_code.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Thiếu mã nguồn TikZ.",
        )
    src = payload.source_code.strip()
    try:
        assert_safe_latex(src)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    svg_key, sha, mime, bsize = await _resolve_tikz_svg(src, db, storage, settings)
    asset = Asset(
        id=uuid.uuid4(),
        kind="tikz",
        source_code=src,
        file_path=svg_key,
        rendered_svg_path=svg_key,
        sha256=sha,
        mime_type=mime,
        byte_size=bsize,
        width_cm=payload.width_cm,
        caption=payload.caption,
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return _to_vector_asset_out(asset)


@router.get("/tikz/templates", response_model=list[TikzTemplateOut])
async def get_tikz_templates() -> list[TikzTemplateOut]:
    return [TikzTemplateOut(**tpl) for tpl in list_tikz_templates()]


@router.post("/tikz/preview", response_model=TikzPreviewResponse)
async def preview_tikz(
    body: TikzPreviewRequest,
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> TikzPreviewResponse:
    try:
        assert_safe_latex(body.source_code)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    try:
        font_key = validate_font_key(body.font_family or "tex_gyre_termes")
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    cache_key = compute_tikz_cache_key(body.source_code, font_key=font_key)
    cached = _TIKZ_PREVIEW_CACHE.get(cache_key)
    if cached is not None:
        svg_bytes, cached_log = cached
        stored = storage.put_bytes(svg_bytes, "svg", "image/svg+xml")
        return TikzPreviewResponse(
            success=True,
            svg_url=f"/media/{stored.key}",
            svg_content=svg_bytes.decode("utf-8"),
            asset_id=None,
            log_text=cached_log,
            error_message=None,
        )

    res = await compile_tikz_to_svg(
        body.source_code,
        ToolchainRunner(settings),
        font_key=font_key,
    )
    if res.ok and res.svg_bytes:
        stored = storage.put_bytes(res.svg_bytes, "svg", "image/svg+xml")
        _store_tikz_cache(cache_key, res.svg_bytes, res.log)
        return TikzPreviewResponse(
            success=True,
            svg_url=f"/media/{stored.key}",
            svg_content=res.svg_bytes.decode("utf-8"),
            asset_id=None,
            log_text=res.log,
            error_message=None,
        )

    return TikzPreviewResponse(
        success=False,
        svg_url=None,
        svg_content=None,
        asset_id=None,
        log_text=res.log,
        error_message=res.error or "Biên dịch TikZ thất bại.",
    )


@router.patch("/vector/{asset_id}", response_model=VectorAssetOut)
async def update_vector_asset(
    asset_id: uuid.UUID,
    payload: VectorAssetUpdate,
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> VectorAssetOut:
    asset = await db.get(Asset, asset_id)
    if asset is None or asset.kind not in _VECTOR_KINDS:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tài nguyên vector.",
        )

    fields = payload.model_fields_set
    if "width_cm" in fields:
        asset.width_cm = payload.width_cm
    if "caption" in fields:
        asset.caption = payload.caption

    if asset.kind == "variation_table" and "spec_json" in fields:
        spec, clean_svg = _render_variation_svg_bytes(payload.spec_json)
        stored = storage.put_bytes(clean_svg, "svg", "image/svg+xml")
        asset.spec_json = spec.model_dump()
        asset.file_path = stored.key
        asset.rendered_svg_path = stored.key
        asset.sha256 = stored.sha256
        asset.mime_type = "image/svg+xml"
        asset.byte_size = stored.byte_size
        asset.width_px = spec.width_px
    elif asset.kind == "function_plot_2d" and "spec_json" in fields:
        spec, clean_svg = _render_plot_svg_bytes(payload.spec_json)
        stored = storage.put_bytes(clean_svg, "svg", "image/svg+xml")
        asset.spec_json = spec.model_dump()
        asset.file_path = stored.key
        asset.rendered_svg_path = stored.key
        asset.sha256 = stored.sha256
        asset.mime_type = "image/svg+xml"
        asset.byte_size = stored.byte_size
        asset.width_px = spec.width_px
        asset.height_px = spec.height_px
    elif asset.kind == "svg" and "source_code" in fields:
        if not payload.source_code or not payload.source_code.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Thiếu mã nguồn SVG.",
            )
        try:
            clean_svg = sanitize_svg(payload.source_code.encode("utf-8"))
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        stored = storage.put_bytes(clean_svg, "svg", "image/svg+xml")
        dup_res = await db.execute(
            select(Asset).where(
                Asset.kind == "svg",
                Asset.sha256 == stored.sha256,
                Asset.id != asset.id,
            )
        )
        if dup_res.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ảnh SVG trùng lặp với tệp SVG đã tồn tại.",
            )
        asset.source_code = clean_svg.decode("utf-8")
        asset.file_path = stored.key
        asset.rendered_svg_path = stored.key
        asset.sha256 = stored.sha256
        asset.mime_type = "image/svg+xml"
        asset.byte_size = stored.byte_size
    elif asset.kind == "tikz" and "source_code" in fields:
        if not payload.source_code or not payload.source_code.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Thiếu mã nguồn TikZ.",
            )
        src = payload.source_code.strip()
        try:
            assert_safe_latex(src)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        svg_key, sha, mime, bsize = await _resolve_tikz_svg(src, db, storage, settings)
        asset.source_code = src
        asset.file_path = svg_key
        asset.rendered_svg_path = svg_key
        asset.sha256 = sha
        asset.mime_type = mime
        asset.byte_size = bsize

    await db.commit()
    await db.refresh(asset)
    return _to_vector_asset_out(asset)


@router.get("/{asset_id}", response_model=VectorAssetOut)
async def get_asset(
    asset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> VectorAssetOut:
    asset = await db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tài nguyên.",
        )
    return _to_vector_asset_out(asset)

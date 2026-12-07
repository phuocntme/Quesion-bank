"""Vector figure assets & TikZ preview routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.storage import StorageBackend
from app.routes.deps import get_app_settings, get_db, get_storage
from app.schemas.figures import (
    TikzPreviewRequest,
    TikzPreviewResponse,
    TikzTemplateOut,
    VectorAssetCreate,
    VectorAssetOut,
    VectorAssetUpdate,
)
from app.services.assets.vector_service import (
    VectorAssetKind,
    get_vector_asset,
    list_templates,
)
from app.services.assets.vector_service import (
    create_vector_asset as create_vector_asset_svc,
)
from app.services.assets.vector_service import (
    list_vector_assets as list_vector_assets_svc,
)
from app.services.assets.vector_service import (
    preview_tikz as preview_tikz_svc,
)
from app.services.assets.vector_service import (
    update_vector_asset as update_vector_asset_svc,
)

router = APIRouter(prefix="/api/assets", tags=["assets"])


@router.get("/vector", response_model=list[VectorAssetOut])
async def list_vector_assets(
    kind: VectorAssetKind | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> list[VectorAssetOut]:
    return await list_vector_assets_svc(db, kind=kind)


@router.post("/vector", response_model=VectorAssetOut, status_code=status.HTTP_201_CREATED)
async def create_vector_asset(
    payload: VectorAssetCreate,
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> VectorAssetOut:
    return await create_vector_asset_svc(db, storage, settings, payload)


@router.get("/tikz/templates", response_model=list[TikzTemplateOut])
async def get_tikz_templates() -> list[TikzTemplateOut]:
    return list_templates()


@router.post("/tikz/preview", response_model=TikzPreviewResponse)
async def preview_tikz(
    body: TikzPreviewRequest,
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> TikzPreviewResponse:
    return await preview_tikz_svc(storage, settings, body)


@router.patch("/vector/{asset_id}", response_model=VectorAssetOut)
async def update_vector_asset(
    asset_id: uuid.UUID,
    payload: VectorAssetUpdate,
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> VectorAssetOut:
    return await update_vector_asset_svc(db, storage, settings, asset_id, payload)


@router.get("/{asset_id}", response_model=VectorAssetOut)
async def get_asset(
    asset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> VectorAssetOut:
    return await get_vector_asset(db, asset_id)

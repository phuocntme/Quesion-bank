"""Healthcheck route."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.routes.deps import get_app_settings, get_db
from app.services.health.service import check_health

router = APIRouter(tags=["health"])


@router.get("/api/health")
async def healthcheck(
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> dict[str, str]:
    return await check_health(db, settings)

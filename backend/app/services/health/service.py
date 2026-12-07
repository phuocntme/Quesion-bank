"""Database and runtime healthcheck service."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings


async def check_health(db: AsyncSession, settings: Settings) -> dict[str, str]:
    """Verify DB connectivity and return service health status."""
    await db.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "database": "ok",
        "task_mode": settings.task_execution_mode,
    }

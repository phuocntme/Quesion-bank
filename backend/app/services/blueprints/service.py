"""Exam blueprints and validation profile loader service."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.blueprint import ExamBlueprint
from app.services.ingestion.qa_validator import DEFAULT_CV_7991_PROFILE


async def list_blueprints(db: AsyncSession) -> list[ExamBlueprint]:
    """Return all exam blueprints ordered by code."""
    res = await db.execute(select(ExamBlueprint).order_by(ExamBlueprint.code.asc()))
    return list(res.scalars().all())


async def get_blueprint(db: AsyncSession, code: str) -> ExamBlueprint:
    """Fetch a single exam blueprint by code or raise NotFoundError."""
    res = await db.execute(select(ExamBlueprint).where(ExamBlueprint.code == code))
    bp = res.scalar_one_or_none()
    if bp is None:
        raise NotFoundError("Không tìm thấy blueprint.")
    return bp


async def load_validation_profile(db: AsyncSession, code: str) -> dict[str, Any]:
    """Return validation_profile_json for code, or fallback to DEFAULT_CV_7991_PROFILE."""
    res = await db.execute(select(ExamBlueprint).where(ExamBlueprint.code == code))
    bp = res.scalar_one_or_none()
    return bp.validation_profile_json if bp else DEFAULT_CV_7991_PROFILE

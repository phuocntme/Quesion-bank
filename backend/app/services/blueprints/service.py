"""Exam blueprints CRUD and validation profile loader service."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.blueprint import ExamBlueprint
from app.schemas.blueprints import ExamBlueprintCreate, ExamBlueprintUpdate
from app.services.ingestion.qa_validator import DEFAULT_CV_7991_PROFILE


async def list_blueprints(db: AsyncSession) -> list[ExamBlueprint]:
    """Return all exam blueprints ordered by system flag then code."""
    res = await db.execute(
        select(ExamBlueprint).order_by(ExamBlueprint.is_system.desc(), ExamBlueprint.code.asc())
    )
    return list(res.scalars().all())


async def get_blueprint(db: AsyncSession, code: str) -> ExamBlueprint:
    """Fetch a single exam blueprint by code or raise NotFoundError."""
    res = await db.execute(select(ExamBlueprint).where(ExamBlueprint.code == code))
    bp = res.scalar_one_or_none()
    if bp is None:
        raise NotFoundError("Không tìm thấy blueprint.")
    return bp


async def get_blueprint_by_id(db: AsyncSession, blueprint_id: uuid.UUID) -> ExamBlueprint:
    """Fetch a single exam blueprint by UUID or raise NotFoundError."""
    bp = await db.get(ExamBlueprint, blueprint_id)
    if bp is None:
        raise NotFoundError("Không tìm thấy blueprint.")
    return bp


async def create_blueprint(db: AsyncSession, payload: ExamBlueprintCreate) -> ExamBlueprint:
    """Create a custom reusable exam blueprint."""
    existing = await db.execute(select(ExamBlueprint.id).where(ExamBlueprint.code == payload.code))
    if existing.scalar_one_or_none() is not None:
        raise ConflictError(f"Mã blueprint '{payload.code}' đã tồn tại.")

    bp = ExamBlueprint(
        id=uuid.uuid4(),
        code=payload.code,
        name=payload.name.strip(),
        description=payload.description,
        duration_minutes=payload.duration_minutes,
        total_points=payload.total_points,
        sections_json=list(payload.sections_json),
        scoring_policy_json=dict(payload.scoring_policy_json),
        validation_profile_json=dict(payload.validation_profile_json or DEFAULT_CV_7991_PROFILE),
        is_system=False,
    )
    db.add(bp)
    await db.commit()
    await db.refresh(bp)
    return bp


async def update_blueprint(
    db: AsyncSession,
    blueprint_id: uuid.UUID,
    payload: ExamBlueprintUpdate,
) -> ExamBlueprint:
    """Update fields of an existing blueprint."""
    bp = await get_blueprint_by_id(db, blueprint_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, val in updates.items():
        if val is not None or field == "description":
            setattr(bp, field, val)
    await db.commit()
    await db.refresh(bp)
    return bp


async def delete_blueprint(db: AsyncSession, blueprint_id: uuid.UUID) -> None:
    """Delete a custom blueprint (system presets are protected)."""
    bp = await get_blueprint_by_id(db, blueprint_id)
    if bp.is_system:
        raise ConflictError("Không thể xóa mẫu blueprint hệ thống.")
    await db.delete(bp)
    await db.commit()


async def load_validation_profile(db: AsyncSession, code: str) -> dict[str, Any]:
    """Return validation_profile_json for code, or fallback to DEFAULT_CV_7991_PROFILE."""
    res = await db.execute(select(ExamBlueprint).where(ExamBlueprint.code == code))
    bp = res.scalar_one_or_none()
    return bp.validation_profile_json if bp else DEFAULT_CV_7991_PROFILE

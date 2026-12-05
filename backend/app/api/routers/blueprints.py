"""Exam blueprints (presets and validation profiles) read endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.models.blueprint import ExamBlueprint
from app.schemas.blueprints import ExamBlueprintOut

router = APIRouter(prefix="/api/blueprints", tags=["blueprints"])


@router.get("", response_model=list[ExamBlueprintOut])
async def list_blueprints(db: AsyncSession = Depends(get_db)) -> list[ExamBlueprint]:
    res = await db.execute(select(ExamBlueprint).order_by(ExamBlueprint.code.asc()))
    return list(res.scalars().all())


@router.get("/{code}", response_model=ExamBlueprintOut)
async def get_blueprint(code: str, db: AsyncSession = Depends(get_db)) -> ExamBlueprint:
    res = await db.execute(select(ExamBlueprint).where(ExamBlueprint.code == code))
    bp = res.scalar_one_or_none()
    if bp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy blueprint.",
        )
    return bp

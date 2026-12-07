"""Exam blueprints read routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.blueprint import ExamBlueprint
from app.routes.deps import get_db
from app.schemas.blueprints import ExamBlueprintOut
from app.services.blueprints.service import (
    get_blueprint as get_blueprint_svc,
)
from app.services.blueprints.service import (
    list_blueprints as list_blueprints_svc,
)

router = APIRouter(prefix="/api/blueprints", tags=["blueprints"])


@router.get("", response_model=list[ExamBlueprintOut])
async def list_blueprints(db: AsyncSession = Depends(get_db)) -> list[ExamBlueprint]:
    return await list_blueprints_svc(db)


@router.get("/{code}", response_model=ExamBlueprintOut)
async def get_blueprint(code: str, db: AsyncSession = Depends(get_db)) -> ExamBlueprint:
    return await get_blueprint_svc(db, code)

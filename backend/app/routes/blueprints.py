"""Exam blueprints CRUD & read routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.blueprint import ExamBlueprint
from app.routes.deps import get_db
from app.schemas.blueprints import ExamBlueprintCreate, ExamBlueprintOut, ExamBlueprintUpdate
from app.services.blueprints.service import (
    create_blueprint as create_blueprint_svc,
)
from app.services.blueprints.service import (
    delete_blueprint as delete_blueprint_svc,
)
from app.services.blueprints.service import (
    get_blueprint as get_blueprint_svc,
)
from app.services.blueprints.service import (
    list_blueprints as list_blueprints_svc,
)
from app.services.blueprints.service import (
    update_blueprint as update_blueprint_svc,
)

router = APIRouter(prefix="/api/blueprints", tags=["blueprints"])


@router.get("", response_model=list[ExamBlueprintOut])
async def list_blueprints(db: AsyncSession = Depends(get_db)) -> list[ExamBlueprint]:
    return await list_blueprints_svc(db)


@router.post("", response_model=ExamBlueprintOut, status_code=status.HTTP_201_CREATED)
async def create_blueprint(
    payload: ExamBlueprintCreate,
    db: AsyncSession = Depends(get_db),
) -> ExamBlueprint:
    return await create_blueprint_svc(db, payload)


@router.patch("/id/{blueprint_id}", response_model=ExamBlueprintOut)
async def update_blueprint(
    blueprint_id: uuid.UUID,
    payload: ExamBlueprintUpdate,
    db: AsyncSession = Depends(get_db),
) -> ExamBlueprint:
    return await update_blueprint_svc(db, blueprint_id, payload)


@router.delete("/id/{blueprint_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_blueprint(
    blueprint_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    await delete_blueprint_svc(db, blueprint_id)


@router.get("/{code}", response_model=ExamBlueprintOut)
async def get_blueprint(code: str, db: AsyncSession = Depends(get_db)) -> ExamBlueprint:
    return await get_blueprint_svc(db, code)

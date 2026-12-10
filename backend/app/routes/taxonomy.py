"""Unlimited-depth self-managed taxonomy tree routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.routes.deps import get_db
from app.schemas.taxonomy import TaxonomyCreate, TaxonomyNodeOut, TaxonomyStatsOut, TaxonomyUpdate
from app.services.taxonomy.service import (
    create_taxonomy_node as create_taxonomy_node_svc,
)
from app.services.taxonomy.service import (
    delete_taxonomy_node as delete_taxonomy_node_svc,
)
from app.services.taxonomy.service import (
    get_taxonomy_stats as get_taxonomy_stats_svc,
)
from app.services.taxonomy.service import (
    get_taxonomy_tree as get_taxonomy_tree_svc,
)
from app.services.taxonomy.service import (
    update_taxonomy_node as update_taxonomy_node_svc,
)

router = APIRouter(prefix="/api/taxonomy", tags=["taxonomy"])


@router.get("/tree", response_model=list[TaxonomyNodeOut])
async def get_taxonomy_tree(db: AsyncSession = Depends(get_db)) -> list[TaxonomyNodeOut]:
    return await get_taxonomy_tree_svc(db)


@router.get("/stats", response_model=TaxonomyStatsOut)
async def get_taxonomy_stats(db: AsyncSession = Depends(get_db)) -> TaxonomyStatsOut:
    return await get_taxonomy_stats_svc(db)


@router.post("", response_model=TaxonomyNodeOut, status_code=status.HTTP_201_CREATED)
async def create_taxonomy_node(
    payload: TaxonomyCreate,
    db: AsyncSession = Depends(get_db),
) -> TaxonomyNodeOut:
    return await create_taxonomy_node_svc(db, payload)


@router.patch("/{node_id}", response_model=TaxonomyNodeOut)
async def update_taxonomy_node(
    node_id: uuid.UUID,
    payload: TaxonomyUpdate,
    db: AsyncSession = Depends(get_db),
) -> TaxonomyNodeOut:
    return await update_taxonomy_node_svc(db, node_id, payload)


@router.delete("/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_taxonomy_node(
    node_id: uuid.UUID,
    cascade: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> None:
    await delete_taxonomy_node_svc(db, node_id, cascade=cascade)

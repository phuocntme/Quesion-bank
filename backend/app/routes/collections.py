"""ExamCollection (booklet) CRUD and ordered exam membership routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.routes.deps import get_db
from app.schemas.collections import (
    ExamCollectionCreate,
    ExamCollectionDetailOut,
    ExamCollectionItemsUpdate,
    ExamCollectionUpdate,
)
from app.services.collections.service import (
    create_collection as create_collection_svc,
)
from app.services.collections.service import (
    delete_collection as delete_collection_svc,
)
from app.services.collections.service import (
    get_collection as get_collection_svc,
)
from app.services.collections.service import (
    list_collections as list_collections_svc,
)
from app.services.collections.service import (
    update_collection as update_collection_svc,
)
from app.services.collections.service import (
    update_collection_items as update_collection_items_svc,
)

router = APIRouter(prefix="/api/collections", tags=["collections"])


@router.get("", response_model=list[ExamCollectionDetailOut])
async def list_collections(
    q: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> list[ExamCollectionDetailOut]:
    return await list_collections_svc(db, q=q)


@router.post("", response_model=ExamCollectionDetailOut, status_code=status.HTTP_201_CREATED)
async def create_collection(
    payload: ExamCollectionCreate,
    db: AsyncSession = Depends(get_db),
) -> ExamCollectionDetailOut:
    return await create_collection_svc(db, payload)


@router.get("/{collection_id}", response_model=ExamCollectionDetailOut)
async def get_collection(
    collection_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ExamCollectionDetailOut:
    return await get_collection_svc(db, collection_id)


@router.patch("/{collection_id}", response_model=ExamCollectionDetailOut)
async def update_collection(
    collection_id: uuid.UUID,
    payload: ExamCollectionUpdate,
    db: AsyncSession = Depends(get_db),
) -> ExamCollectionDetailOut:
    return await update_collection_svc(db, collection_id, payload)


@router.put("/{collection_id}/items", response_model=ExamCollectionDetailOut)
async def update_collection_items(
    collection_id: uuid.UUID,
    payload: ExamCollectionItemsUpdate,
    db: AsyncSession = Depends(get_db),
) -> ExamCollectionDetailOut:
    return await update_collection_items_svc(db, collection_id, payload)


@router.delete("/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_collection(
    collection_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    await delete_collection_svc(db, collection_id)

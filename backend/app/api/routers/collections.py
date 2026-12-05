"""ExamCollection (booklet) CRUD and ordered exam membership endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DEFAULT_OWNER_ID, get_db
from app.models.branding import BrandingProfile
from app.models.collection import ExamCollection, ExamCollectionItem
from app.models.exam import Exam
from app.schemas.collections import (
    ExamCollectionCreate,
    ExamCollectionDetailOut,
    ExamCollectionItemIn,
    ExamCollectionItemOut,
    ExamCollectionItemsUpdate,
    ExamCollectionOut,
    ExamCollectionUpdate,
)

router = APIRouter(prefix="/api/collections", tags=["collections"])

_NON_NULLABLE_FIELDS = {"title", "cover_config_json", "include_toc", "solution_layout"}


async def _hydrate_collections(
    db: AsyncSession,
    collections: list[ExamCollection],
) -> list[ExamCollectionDetailOut]:
    if not collections:
        return []
    col_ids = [col.id for col in collections]
    res = await db.execute(
        select(ExamCollectionItem)
        .where(ExamCollectionItem.collection_id.in_(col_ids))
        .order_by(ExamCollectionItem.order_index.asc(), ExamCollectionItem.created_at.asc())
    )
    items_by_col: dict[uuid.UUID, list[ExamCollectionItemOut]] = {cid: [] for cid in col_ids}
    for row in res.scalars().all():
        items_by_col[row.collection_id].append(ExamCollectionItemOut.model_validate(row))

    out: list[ExamCollectionDetailOut] = []
    for col in collections:
        base = ExamCollectionOut.model_validate(col)
        out.append(ExamCollectionDetailOut(**base.model_dump(), items=items_by_col[col.id]))
    return out


async def _verify_collection_refs(
    db: AsyncSession,
    branding_profile_id: uuid.UUID | None,
    items: list[ExamCollectionItemIn],
) -> None:
    if (
        branding_profile_id is not None
        and await db.get(BrandingProfile, branding_profile_id) is None
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Không tìm thấy hồ sơ thương hiệu được chọn.",
        )

    exam_ids = {it.exam_id for it in items}
    if not exam_ids:
        return
    res = await db.execute(select(Exam.id).where(Exam.id.in_(exam_ids)))
    found = set(res.scalars().all())
    missing = exam_ids - found
    if missing:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Không tìm thấy đề thi tham chiếu ({next(iter(missing))}).",
        )


@router.get("", response_model=list[ExamCollectionDetailOut])
async def list_collections(
    q: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> list[ExamCollectionDetailOut]:
    stmt = select(ExamCollection)
    if q and q.strip():
        escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(ExamCollection.title.ilike(f"%{escaped}%", escape="\\"))
    res = await db.execute(stmt.order_by(ExamCollection.created_at.desc()))
    return await _hydrate_collections(db, list(res.scalars().all()))


@router.post("", response_model=ExamCollectionDetailOut, status_code=status.HTTP_201_CREATED)
async def create_collection(
    payload: ExamCollectionCreate,
    db: AsyncSession = Depends(get_db),
) -> ExamCollectionDetailOut:
    await _verify_collection_refs(db, payload.branding_profile_id, payload.items)

    collection = ExamCollection(
        id=uuid.uuid4(),
        title=payload.title,
        subtitle=payload.subtitle,
        school_year=payload.school_year,
        cover_config_json=payload.cover_config_json,
        foreword_markdown=payload.foreword_markdown,
        include_toc=payload.include_toc,
        solution_layout=payload.solution_layout,
        branding_profile_id=payload.branding_profile_id,
        owner_id=DEFAULT_OWNER_ID,
    )
    db.add(collection)
    await db.flush()
    for item_in in payload.items:
        db.add(
            ExamCollectionItem(
                id=uuid.uuid4(),
                collection_id=collection.id,
                exam_id=item_in.exam_id,
                order_index=item_in.order_index,
                display_title_override=item_in.display_title_override,
            )
        )
    await db.commit()
    await db.refresh(collection)
    return (await _hydrate_collections(db, [collection]))[0]


@router.get("/{collection_id}", response_model=ExamCollectionDetailOut)
async def get_collection(
    collection_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ExamCollectionDetailOut:
    collection = await db.get(ExamCollection, collection_id)
    if collection is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tuyển tập đề thi.",
        )
    return (await _hydrate_collections(db, [collection]))[0]


@router.patch("/{collection_id}", response_model=ExamCollectionDetailOut)
async def update_collection(
    collection_id: uuid.UUID,
    payload: ExamCollectionUpdate,
    db: AsyncSession = Depends(get_db),
) -> ExamCollectionDetailOut:
    collection = await db.get(ExamCollection, collection_id)
    if collection is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tuyển tập đề thi.",
        )

    updates = payload.model_dump(exclude_unset=True)
    for key in _NON_NULLABLE_FIELDS:
        if key in updates and updates[key] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Trường '{key}' không được để rỗng.",
            )

    await _verify_collection_refs(db, updates.get("branding_profile_id"), [])
    for key, value in updates.items():
        setattr(collection, key, value)

    await db.commit()
    await db.refresh(collection)
    return (await _hydrate_collections(db, [collection]))[0]


@router.put("/{collection_id}/items", response_model=ExamCollectionDetailOut)
async def update_collection_items(
    collection_id: uuid.UUID,
    payload: ExamCollectionItemsUpdate,
    db: AsyncSession = Depends(get_db),
) -> ExamCollectionDetailOut:
    collection = await db.get(ExamCollection, collection_id)
    if collection is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tuyển tập đề thi.",
        )

    await _verify_collection_refs(db, None, payload.items)

    await db.execute(
        delete(ExamCollectionItem).where(ExamCollectionItem.collection_id == collection_id)
    )
    await db.flush()
    for item_in in payload.items:
        db.add(
            ExamCollectionItem(
                id=uuid.uuid4(),
                collection_id=collection_id,
                exam_id=item_in.exam_id,
                order_index=item_in.order_index,
                display_title_override=item_in.display_title_override,
            )
        )
    await db.commit()
    await db.refresh(collection)
    return (await _hydrate_collections(db, [collection]))[0]


@router.delete("/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_collection(
    collection_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    collection = await db.get(ExamCollection, collection_id)
    if collection is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tuyển tập đề thi.",
        )
    await db.delete(collection)
    await db.commit()

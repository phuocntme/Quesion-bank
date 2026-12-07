"""ExamCollection (booklet) CRUD and ordered exam membership service."""

from __future__ import annotations

import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import DEFAULT_OWNER_ID
from app.core.exceptions import NotFoundError, UnprocessableError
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
from app.services.common.queries import escape_like

_NON_NULLABLE_FIELDS = {"title", "cover_config_json", "include_toc", "solution_layout"}


async def hydrate_collections(
    db: AsyncSession,
    collections: list[ExamCollection],
) -> list[ExamCollectionDetailOut]:
    """Hydrate ExamCollection rows with ordered ExamCollectionItem DTOs."""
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
        raise UnprocessableError("Không tìm thấy hồ sơ thương hiệu được chọn.")

    exam_ids = {it.exam_id for it in items}
    if not exam_ids:
        return
    res = await db.execute(select(Exam.id).where(Exam.id.in_(exam_ids)))
    found = set(res.scalars().all())
    missing = exam_ids - found
    if missing:
        raise UnprocessableError(f"Không tìm thấy đề thi tham chiếu ({next(iter(missing))}).")


async def list_collections(
    db: AsyncSession,
    *,
    q: str | None = None,
) -> list[ExamCollectionDetailOut]:
    """List collections optionally filtered by title."""
    stmt = select(ExamCollection)
    if q and q.strip():
        escaped = escape_like(q.strip())
        stmt = stmt.where(ExamCollection.title.ilike(f"%{escaped}%", escape="\\"))
    res = await db.execute(stmt.order_by(ExamCollection.created_at.desc()))
    return await hydrate_collections(db, list(res.scalars().all()))


async def create_collection(
    db: AsyncSession,
    payload: ExamCollectionCreate,
    *,
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> ExamCollectionDetailOut:
    """Create an ExamCollection and optional ordered exam items."""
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
        owner_id=owner_id,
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
    return (await hydrate_collections(db, [collection]))[0]


async def get_collection(db: AsyncSession, collection_id: uuid.UUID) -> ExamCollectionDetailOut:
    """Fetch a single hydrated collection."""
    collection = await db.get(ExamCollection, collection_id)
    if collection is None:
        raise NotFoundError("Không tìm thấy tuyển tập đề thi.")
    return (await hydrate_collections(db, [collection]))[0]


async def update_collection(
    db: AsyncSession,
    collection_id: uuid.UUID,
    payload: ExamCollectionUpdate,
) -> ExamCollectionDetailOut:
    """Update collection metadata fields."""
    collection = await db.get(ExamCollection, collection_id)
    if collection is None:
        raise NotFoundError("Không tìm thấy tuyển tập đề thi.")

    updates = payload.model_dump(exclude_unset=True)
    for key in _NON_NULLABLE_FIELDS:
        if key in updates and updates[key] is None:
            raise UnprocessableError(f"Trường '{key}' không được để rỗng.")

    await _verify_collection_refs(db, updates.get("branding_profile_id"), [])
    for key, value in updates.items():
        setattr(collection, key, value)

    await db.commit()
    await db.refresh(collection)
    return (await hydrate_collections(db, [collection]))[0]


async def update_collection_items(
    db: AsyncSession,
    collection_id: uuid.UUID,
    payload: ExamCollectionItemsUpdate,
) -> ExamCollectionDetailOut:
    """Replace ordered exam items in a collection."""
    collection = await db.get(ExamCollection, collection_id)
    if collection is None:
        raise NotFoundError("Không tìm thấy tuyển tập đề thi.")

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
    return (await hydrate_collections(db, [collection]))[0]


async def delete_collection(db: AsyncSession, collection_id: uuid.UUID) -> None:
    """Delete an ExamCollection."""
    collection = await db.get(ExamCollection, collection_id)
    if collection is None:
        raise NotFoundError("Không tìm thấy tuyển tập đề thi.")
    await db.delete(collection)
    await db.commit()

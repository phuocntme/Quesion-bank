"""Tags CRUD router."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.models.tag import Tag
from app.schemas.taxonomy import TagCreate, TagOut

router = APIRouter(prefix="/api/tags", tags=["tags"])


def slugify_tag(name: str) -> str:
    s = name.strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s_]+", "-", s).strip("-")
    return s or "tag"


@router.get("", response_model=list[TagOut])
async def list_tags(db: AsyncSession = Depends(get_db)) -> list[Tag]:
    res = await db.execute(select(Tag).order_by(Tag.name.asc()))
    return list(res.scalars().all())


@router.post("", response_model=TagOut, status_code=status.HTTP_201_CREATED)
async def create_tag(
    payload: TagCreate,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> Tag:
    clean_name = payload.name.strip()
    slug = slugify_tag(clean_name)
    existing = await db.execute(select(Tag).where((Tag.name == clean_name) | (Tag.slug == slug)))
    found = existing.scalar_one_or_none()
    if found is not None:
        response.status_code = status.HTTP_200_OK
        return found

    tag = Tag(name=clean_name, slug=slug, color_hex=payload.color_hex)
    db.add(tag)
    await db.commit()
    await db.refresh(tag)
    response.status_code = status.HTTP_201_CREATED
    return tag

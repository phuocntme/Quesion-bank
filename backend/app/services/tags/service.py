"""Tags CRUD and tag resolution helpers."""

from __future__ import annotations

import re
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tag import Tag
from app.schemas.taxonomy import TagCreate


def slugify_tag(name: str) -> str:
    """Normalize a tag name into a URL-friendly slug."""
    s = name.strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s_]+", "-", s).strip("-")
    return s or "tag"


async def list_tags(db: AsyncSession) -> list[Tag]:
    """Return all tags ordered alphabetically."""
    res = await db.execute(select(Tag).order_by(Tag.name.asc()))
    return list(res.scalars().all())


async def get_or_create_tag(db: AsyncSession, payload: TagCreate) -> tuple[Tag, bool]:
    """Return existing tag (created=False) or insert a new tag (created=True)."""
    clean_name = payload.name.strip()
    slug = slugify_tag(clean_name)
    existing = await db.execute(select(Tag).where((Tag.name == clean_name) | (Tag.slug == slug)))
    found = existing.scalar_one_or_none()
    if found is not None:
        return found, False

    tag = Tag(name=clean_name, slug=slug, color_hex=payload.color_hex)
    db.add(tag)
    await db.commit()
    await db.refresh(tag)
    return tag, True


async def ensure_tag_ids(db: AsyncSession, tag_names: list[str]) -> list[uuid.UUID]:
    """Ensure every non-empty tag name exists in DB and return its UUID list."""
    ids: list[uuid.UUID] = []
    for raw_name in tag_names:
        name = raw_name.strip()
        if not name:
            continue
        slug = slugify_tag(name)
        res = await db.execute(select(Tag).where((Tag.name == name) | (Tag.slug == slug)))
        tag = res.scalar_one_or_none()
        if tag is None:
            tag = Tag(name=name, slug=slug)
            db.add(tag)
            await db.flush()
        ids.append(tag.id)
    return ids

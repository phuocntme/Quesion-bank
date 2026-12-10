"""Shared SQLAlchemy query helpers."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.taxonomy import TaxonomyNode


def escape_like(value: str) -> str:
    """Escape SQL LIKE wildcards (\\, %, _) before wrapping with %...%."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def expand_taxonomy_subtree(
    db: AsyncSession,
    root_ids: list[uuid.UUID],
) -> set[uuid.UUID]:
    """Return root taxonomy IDs expanded with all descendant folder IDs."""
    if not root_ids:
        return set()
    rows = (await db.execute(select(TaxonomyNode.id, TaxonomyNode.parent_id))).all()
    children: dict[uuid.UUID | None, list[uuid.UUID]] = {}
    for nid, pid in rows:
        children.setdefault(pid, []).append(nid)
    expanded: set[uuid.UUID] = set(root_ids)
    queue = list(root_ids)
    while queue:
        cur = queue.pop(0)
        for ch in children.get(cur, []):
            if ch not in expanded:
                expanded.add(ch)
                queue.append(ch)
    return expanded

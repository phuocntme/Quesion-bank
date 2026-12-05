"""Unlimited-depth self-managed taxonomy tree CRUD with cycle protection."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.models.taxonomy import TaxonomyNode
from app.schemas.taxonomy import TaxonomyCreate, TaxonomyNodeOut, TaxonomyUpdate

router = APIRouter(prefix="/api/taxonomy", tags=["taxonomy"])


def _build_tree(nodes: list[TaxonomyNode]) -> list[TaxonomyNodeOut]:
    by_id: dict[uuid.UUID, TaxonomyNodeOut] = {}
    for n in nodes:
        by_id[n.id] = TaxonomyNodeOut(
            id=n.id,
            parent_id=n.parent_id,
            name=n.name,
            code=n.code,
            level_kind=n.level_kind,
            sort_order=n.sort_order,
            created_at=n.created_at,
            updated_at=n.updated_at,
            children=[],
        )
    roots: list[TaxonomyNodeOut] = []
    for n in nodes:
        dto = by_id[n.id]
        if n.parent_id and n.parent_id in by_id:
            by_id[n.parent_id].children.append(dto)
        else:
            roots.append(dto)
    return roots


@router.get("/tree", response_model=list[TaxonomyNodeOut])
async def get_taxonomy_tree(db: AsyncSession = Depends(get_db)) -> list[TaxonomyNodeOut]:
    res = await db.execute(
        select(TaxonomyNode).order_by(TaxonomyNode.sort_order.asc(), TaxonomyNode.name.asc())
    )
    return _build_tree(list(res.scalars().all()))


@router.post("", response_model=TaxonomyNodeOut, status_code=status.HTTP_201_CREATED)
async def create_taxonomy_node(
    payload: TaxonomyCreate,
    db: AsyncSession = Depends(get_db),
) -> TaxonomyNodeOut:
    if payload.parent_id is not None:
        parent = await db.get(TaxonomyNode, payload.parent_id)
        if parent is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy nút cha.",
            )
    node = TaxonomyNode(
        parent_id=payload.parent_id,
        name=payload.name.strip(),
        code=payload.code.strip() if payload.code else None,
        level_kind=payload.level_kind,
        sort_order=payload.sort_order,
    )
    db.add(node)
    await db.commit()
    await db.refresh(node)
    return TaxonomyNodeOut(
        id=node.id,
        parent_id=node.parent_id,
        name=node.name,
        code=node.code,
        level_kind=node.level_kind,
        sort_order=node.sort_order,
        created_at=node.created_at,
        updated_at=node.updated_at,
        children=[],
    )


@router.patch("/{node_id}", response_model=TaxonomyNodeOut)
async def update_taxonomy_node(
    node_id: uuid.UUID,
    payload: TaxonomyUpdate,
    db: AsyncSession = Depends(get_db),
) -> TaxonomyNodeOut:
    node = await db.get(TaxonomyNode, node_id)
    if node is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nút.")

    if payload.update_parent:
        new_parent_id = payload.parent_id
        if new_parent_id == node_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Không thể di chuyển nút vào chính nó.",
            )
        if new_parent_id is not None:
            # Walk up from new_parent_id to detect cycles
            res = await db.execute(select(TaxonomyNode))
            all_nodes = {n.id: n for n in res.scalars().all()}
            if new_parent_id not in all_nodes:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Không tìm thấy nút cha đích.",
                )
            cur_id: uuid.UUID | None = new_parent_id
            while cur_id is not None:
                if cur_id == node_id:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Không thể di chuyển nút vào nút con/cháu của chính nó (vòng lặp).",
                    )
                cur = all_nodes.get(cur_id)
                cur_id = cur.parent_id if cur else None
        node.parent_id = new_parent_id

    if payload.name is not None:
        node.name = payload.name.strip()
    if payload.code is not None:
        node.code = payload.code.strip() or None
    if payload.level_kind is not None:
        node.level_kind = payload.level_kind
    if payload.sort_order is not None:
        node.sort_order = payload.sort_order

    await db.commit()
    await db.refresh(node)
    return TaxonomyNodeOut(
        id=node.id,
        parent_id=node.parent_id,
        name=node.name,
        code=node.code,
        level_kind=node.level_kind,
        sort_order=node.sort_order,
        created_at=node.created_at,
        updated_at=node.updated_at,
        children=[],
    )


@router.delete("/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_taxonomy_node(
    node_id: uuid.UUID,
    cascade: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> None:
    node = await db.get(TaxonomyNode, node_id)
    if node is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nút.")

    children_res = await db.execute(
        select(TaxonomyNode.id).where(TaxonomyNode.parent_id == node_id).limit(1)
    )
    if children_res.scalar_one_or_none() is not None and not cascade:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Nút đang có nhánh con. Truyền cascade=true để xóa toàn bộ nhánh.",
        )

    await db.delete(node)
    await db.commit()

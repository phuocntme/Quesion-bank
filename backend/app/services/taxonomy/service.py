"""Unlimited-depth self-managed taxonomy tree CRUD with cycle protection."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.question import Question, QuestionTaxonomy
from app.models.taxonomy import TaxonomyNode
from app.schemas.taxonomy import TaxonomyCreate, TaxonomyNodeOut, TaxonomyStatsOut, TaxonomyUpdate


def _node_to_out(node: TaxonomyNode) -> TaxonomyNodeOut:
    return TaxonomyNodeOut(
        id=node.id,
        parent_id=node.parent_id,
        name=node.name,
        code=node.code,
        level_kind=node.level_kind,
        sort_order=node.sort_order,
        created_at=node.created_at,
        updated_at=node.updated_at,
        direct_question_count=0,
        total_question_count=0,
        children=[],
    )


def build_taxonomy_tree(nodes: list[TaxonomyNode]) -> list[TaxonomyNodeOut]:
    """Assemble flat taxonomy rows into nested tree DTOs."""
    by_id: dict[uuid.UUID, TaxonomyNodeOut] = {n.id: _node_to_out(n) for n in nodes}
    roots: list[TaxonomyNodeOut] = []
    for n in nodes:
        dto = by_id[n.id]
        if n.parent_id and n.parent_id in by_id:
            by_id[n.parent_id].children.append(dto)
        else:
            roots.append(dto)
    return roots


def _populate_counts_dfs(
    node: TaxonomyNodeOut,
    direct_map: dict[uuid.UUID, set[uuid.UUID]],
) -> set[uuid.UUID]:
    subtree_qids: set[uuid.UUID] = set(direct_map.get(node.id, set()))
    node.direct_question_count = len(subtree_qids)
    for child in node.children:
        subtree_qids |= _populate_counts_dfs(child, direct_map)
    node.total_question_count = len(subtree_qids)
    return subtree_qids


async def get_taxonomy_tree(db: AsyncSession) -> list[TaxonomyNodeOut]:
    """Fetch all taxonomy nodes and return hierarchical tree with distinct question counts."""
    res = await db.execute(
        select(TaxonomyNode).order_by(TaxonomyNode.sort_order.asc(), TaxonomyNode.name.asc())
    )
    roots = build_taxonomy_tree(list(res.scalars().all()))
    if not roots:
        return roots

    links_res = await db.execute(
        select(QuestionTaxonomy.taxonomy_node_id, QuestionTaxonomy.question_id)
        .join(Question, Question.id == QuestionTaxonomy.question_id)
        .where(Question.status != "archived")
    )
    direct_map: dict[uuid.UUID, set[uuid.UUID]] = {}
    for node_id, q_id in links_res.all():
        direct_map.setdefault(node_id, set()).add(q_id)

    for root in roots:
        _populate_counts_dfs(root, direct_map)
    return roots


async def get_taxonomy_stats(db: AsyncSession) -> TaxonomyStatsOut:
    """Return smart-folder question counts (active total, unassigned, and archived)."""
    total_q = int(
        (
            await db.execute(select(func.count(Question.id)).where(Question.status != "archived"))
        ).scalar_one()
    )
    archived_q = int(
        (
            await db.execute(select(func.count(Question.id)).where(Question.status == "archived"))
        ).scalar_one()
    )
    assigned_subq = select(QuestionTaxonomy.question_id).distinct()
    unassigned_q = int(
        (
            await db.execute(
                select(func.count(Question.id)).where(
                    Question.status != "archived",
                    ~Question.id.in_(assigned_subq),
                )
            )
        ).scalar_one()
    )
    return TaxonomyStatsOut(
        total_questions=total_q,
        unassigned_questions=unassigned_q,
        archived_questions=archived_q,
    )


async def create_taxonomy_node(db: AsyncSession, payload: TaxonomyCreate) -> TaxonomyNodeOut:
    """Create a new taxonomy node under an optional parent."""
    if payload.parent_id is not None:
        parent = await db.get(TaxonomyNode, payload.parent_id)
        if parent is None:
            raise NotFoundError("Không tìm thấy nút cha.")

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
    return _node_to_out(node)


async def update_taxonomy_node(
    db: AsyncSession,
    node_id: uuid.UUID,
    payload: TaxonomyUpdate,
) -> TaxonomyNodeOut:
    """Update a taxonomy node, checking for parent existence and reparenting cycles."""
    node = await db.get(TaxonomyNode, node_id)
    if node is None:
        raise NotFoundError("Không tìm thấy nút.")

    if payload.update_parent:
        new_parent_id = payload.parent_id
        if new_parent_id == node_id:
            raise BadRequestError("Không thể di chuyển nút vào chính nó.")
        if new_parent_id is not None:
            res = await db.execute(select(TaxonomyNode))
            all_nodes = {n.id: n for n in res.scalars().all()}
            if new_parent_id not in all_nodes:
                raise NotFoundError("Không tìm thấy nút cha đích.")
            cur_id: uuid.UUID | None = new_parent_id
            while cur_id is not None:
                if cur_id == node_id:
                    raise BadRequestError(
                        "Không thể di chuyển nút vào nút con/cháu của chính nó (vòng lặp)."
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
    return _node_to_out(node)


async def delete_taxonomy_node(
    db: AsyncSession,
    node_id: uuid.UUID,
    *,
    cascade: bool = False,
) -> None:
    """Delete a taxonomy node, guarding against children unless cascade=True."""
    node = await db.get(TaxonomyNode, node_id)
    if node is None:
        raise NotFoundError("Không tìm thấy nút.")

    children_res = await db.execute(
        select(TaxonomyNode.id).where(TaxonomyNode.parent_id == node_id).limit(1)
    )
    if children_res.scalar_one_or_none() is not None and not cascade:
        raise ConflictError("Nút đang có nhánh con. Truyền cascade=true để xóa toàn bộ nhánh.")

    await db.delete(node)
    await db.commit()

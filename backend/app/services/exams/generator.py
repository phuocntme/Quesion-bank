"""Matrix-based exam auto-generation and 1-click question swapper."""

from __future__ import annotations

import random
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import DEFAULT_OWNER_ID
from app.core.exceptions import BadRequestError, NotFoundError, UnprocessableError
from app.models.blueprint import ExamBlueprint
from app.models.exam import Exam, ExamItem, ExamSection
from app.models.question import Question, QuestionTag, QuestionTaxonomy
from app.models.tag import Tag
from app.models.taxonomy import TaxonomyNode
from app.schemas.exams import (
    ExamDetailOut,
    ExamGenerateOut,
    ExamGenerateRequest,
    ExamItemSwapRequest,
    MatrixDeficitOut,
    MatrixSlotIn,
)
from app.services.dedup.service import compute_similarity
from app.services.exams.service import _DEFAULT_PART_TITLES, _PART_ORDER, hydrate_exams

_SHORT_DEF_PTS = {
    "mcq": 0.25,
    "true_false": 1.0,
    "short_answer": 0.5,
    "essay": 1.0,
}


async def _expand_taxonomy_subtree(
    db: AsyncSession,
    root_ids: list[uuid.UUID],
) -> set[uuid.UUID]:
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


async def _resolve_slots_from_blueprint(
    db: AsyncSession,
    payload: ExamGenerateRequest,
) -> tuple[ExamBlueprint | None, list[MatrixSlotIn]]:
    bp: ExamBlueprint | None = None
    if payload.blueprint_id is not None:
        bp = await db.get(ExamBlueprint, payload.blueprint_id)
        if bp is None:
            raise UnprocessableError("Không tìm thấy blueprint đã chọn.")
    elif payload.blueprint_code:
        bp = (
            await db.execute(
                select(ExamBlueprint).where(ExamBlueprint.code == payload.blueprint_code)
            )
        ).scalar_one_or_none()

    if payload.slots:
        return bp, list(payload.slots)

    if bp is None:
        raise BadRequestError("Cần cung cấp danh sách ô ma trận hoặc mã blueprint hợp lệ.")

    derived: list[MatrixSlotIn] = []
    for sec in bp.sections_json or []:
        part = str(sec.get("part") or sec.get("part_label") or "I")
        q_type = str(sec.get("question_type") or "mcq")
        sec_slots = sec.get("slots")
        if isinstance(sec_slots, list) and sec_slots:
            for sl in sec_slots:
                derived.append(
                    MatrixSlotIn(
                        part_label=part,
                        question_type=sl.get("question_type") or q_type,  # type: ignore[arg-type]
                        taxonomy_node_ids=[
                            uuid.UUID(str(x)) for x in sl.get("taxonomy_node_ids", [])
                        ],
                        cognitive_levels=list(sl.get("cognitive_levels", [])),
                        tag_names=list(sl.get("tag_names", [])),
                        count=int(sl.get("count", 1)),
                        points_each=sl.get("points_each"),
                    )
                )
        else:
            cnt = max(1, int(sec.get("count", 1)))
            pts = sec.get("total_points")
            pts_each = round(float(pts) / cnt, 4) if pts else None
            derived.append(
                MatrixSlotIn(
                    part_label=part,
                    question_type=q_type,  # type: ignore[arg-type]
                    count=cnt,
                    points_each=pts_each,
                )
            )
    if not derived:
        raise BadRequestError("Blueprint không có cấu trúc phần/ô ma trận để sinh đề.")
    return bp, derived


async def _fetch_slot_candidates(
    db: AsyncSession,
    slot: MatrixSlotIn,
    allowed_statuses: list[str],
) -> list[Question]:
    stmt = select(Question).where(
        Question.question_type == slot.question_type,
        Question.status.in_(allowed_statuses or ["approved", "reviewed", "draft"]),
    )
    if slot.cognitive_levels:
        stmt = stmt.where(Question.cognitive_level.in_(slot.cognitive_levels))

    if slot.taxonomy_node_ids:
        tax_ids = await _expand_taxonomy_subtree(db, slot.taxonomy_node_ids)
        if tax_ids:
            q_tax_subq = select(QuestionTaxonomy.question_id).where(
                QuestionTaxonomy.taxonomy_node_id.in_(tax_ids)
            )
            stmt = stmt.where(Question.id.in_(q_tax_subq))

    if slot.tag_names:
        lowered_tags = [t.strip().lower() for t in slot.tag_names if t.strip()]
        if lowered_tags:
            q_tag_subq = (
                select(QuestionTag.question_id)
                .join(Tag, Tag.id == QuestionTag.tag_id)
                .where(Tag.name.in_(lowered_tags) | Tag.slug.in_(lowered_tags))
            )
            stmt = stmt.where(Question.id.in_(q_tag_subq))

    res = await db.execute(stmt.order_by(Question.created_at.desc()))
    return list(res.scalars().all())


def _is_near_dup_of_picked(
    candidate: Question,
    picked: list[Question],
    *,
    threshold: float = 0.65,
) -> bool:
    for prev in picked:
        emb_a = candidate.embedding_json if isinstance(candidate.embedding_json, list) else None
        emb_b = prev.embedding_json if isinstance(prev.embedding_json, list) else None
        score, _ = compute_similarity(
            candidate.search_text,
            prev.search_text,
            emb_a=emb_a,
            emb_b=emb_b,
        )
        if score >= threshold:
            return True
    return False


async def generate_exam_from_matrix(
    db: AsyncSession,
    payload: ExamGenerateRequest,
    *,
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> ExamGenerateOut:
    """Generate an Exam automatically by drawing unique non-duplicate questions per matrix slot."""
    bp, slots = await _resolve_slots_from_blueprint(db, payload)
    rng = random.Random(payload.seed)

    picked_ids: set[uuid.UUID] = set()
    picked_questions: list[Question] = []
    deficits: list[MatrixDeficitOut] = []

    sec_meta: dict[str, dict[str, Any]] = {}
    if bp is not None:
        for s in bp.sections_json or []:
            part = str(s.get("part") or s.get("part_label") or "I")
            sec_meta[part] = s

    section_items_map: dict[str, list[tuple[Question, float | None]]] = {}
    section_types: dict[str, str] = {}

    for slot in slots:
        section_types.setdefault(slot.part_label, slot.question_type)
        candidates = await _fetch_slot_candidates(db, slot, payload.allowed_statuses)
        rng.shuffle(candidates)

        selected_for_slot: list[Question] = []
        deferred_dups: list[Question] = []
        for cand in candidates:
            if cand.id in picked_ids:
                continue
            if payload.avoid_duplicates and _is_near_dup_of_picked(cand, picked_questions):
                deferred_dups.append(cand)
                continue
            selected_for_slot.append(cand)
            picked_ids.add(cand.id)
            picked_questions.append(cand)
            if len(selected_for_slot) >= slot.count:
                break

        if len(selected_for_slot) < slot.count:
            deficits.append(
                MatrixDeficitOut(
                    part_label=slot.part_label,
                    question_type=slot.question_type,
                    taxonomy_node_ids=list(slot.taxonomy_node_ids),
                    cognitive_levels=list(slot.cognitive_levels),
                    requested=slot.count,
                    selected=len(selected_for_slot),
                    missing=slot.count - len(selected_for_slot),
                )
            )

        target_list = section_items_map.setdefault(slot.part_label, [])
        for q in selected_for_slot:
            target_list.append((q, slot.points_each))

    exam = Exam(
        id=uuid.uuid4(),
        title=payload.title.strip(),
        code=payload.code,
        school_year=payload.school_year,
        subject_label=payload.subject_label,
        grade_label=payload.grade_label,
        duration_minutes=payload.duration_minutes or (bp.duration_minutes if bp else 90),
        total_points=payload.total_points or (bp.total_points if bp else 10.0),
        blueprint_id=bp.id if bp else None,
        branding_profile_id=payload.branding_profile_id,
        status="draft",
        owner_id=owner_id,
    )
    db.add(exam)
    await db.flush()

    ordered_parts = sorted(
        section_items_map.keys(),
        key=lambda p: (_PART_ORDER.get(p, 99), p),
    )
    for sec_idx, part in enumerate(ordered_parts):
        meta = sec_meta.get(part, {})
        q_type = section_types.get(part, "mcq")
        title = str(meta.get("title") or _DEFAULT_PART_TITLES.get(part, f"Phần {part}"))
        items_for_sec = section_items_map[part]
        tp = meta.get("total_points")
        if tp is None and items_for_sec:
            tp = round(
                sum(pts or _SHORT_DEF_PTS.get(q_type, 0.25) for _, pts in items_for_sec),
                2,
            )
        sec = ExamSection(
            id=uuid.uuid4(),
            exam_id=exam.id,
            order_index=sec_idx,
            part_label=part,
            title=title,
            instructions=meta.get("instructions"),
            question_type=q_type,
            target_points=float(tp) if tp is not None else None,
        )
        db.add(sec)
        await db.flush()
        for item_idx, (q, pts_override) in enumerate(items_for_sec):
            db.add(
                ExamItem(
                    id=uuid.uuid4(),
                    exam_id=exam.id,
                    section_id=sec.id,
                    question_id=q.id,
                    order_index=item_idx,
                    points_override=pts_override,
                    lock_position=False,
                    lock_inner_shuffle=False,
                )
            )

    await db.commit()
    hydrated = await hydrate_exams(db, [exam])
    return ExamGenerateOut(exam=hydrated[0], deficits=deficits)


async def swap_exam_item(
    db: AsyncSession,
    exam_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: ExamItemSwapRequest | None = None,
) -> ExamDetailOut:
    """Replace an ExamItem question with an explicit ID or an unused bank alternative."""
    req = payload or ExamItemSwapRequest()
    exam = await db.get(Exam, exam_id)
    if exam is None:
        raise NotFoundError("Không tìm thấy đề thi.")

    exam_item = await db.get(ExamItem, item_id)
    if exam_item is None or exam_item.exam_id != exam_id:
        raise NotFoundError("Không tìm thấy câu hỏi trong đề thi.")

    current_q = await db.get(Question, exam_item.question_id)
    if current_q is None:
        raise NotFoundError("Không tìm thấy câu hỏi gốc.")

    existing_rows = (
        (await db.execute(select(ExamItem.question_id).where(ExamItem.exam_id == exam_id)))
        .scalars()
        .all()
    )
    existing_ids = set(existing_rows)

    if req.replacement_question_id is not None:
        rep = await db.get(Question, req.replacement_question_id)
        if rep is None:
            raise UnprocessableError("Không tìm thấy câu hỏi thay thế.")
        if rep.question_type != current_q.question_type:
            raise BadRequestError("Câu hỏi thay thế phải cùng loại câu hỏi với vị trí hiện tại.")
        if rep.id in existing_ids and rep.id != current_q.id:
            raise BadRequestError("Câu hỏi thay thế đã có mặt trong đề thi.")
        exam_item.question_id = rep.id
    else:
        cands = list(
            (
                await db.execute(
                    select(Question).where(
                        Question.question_type == current_q.question_type,
                        Question.status.in_(
                            req.allowed_statuses or ["approved", "reviewed", "draft"]
                        ),
                        ~Question.id.in_(existing_ids),
                    )
                )
            )
            .scalars()
            .all()
        )
        if not cands:
            raise UnprocessableError(
                "Không còn câu hỏi cùng loại phù hợp khác trong kho để hoán đổi."
            )

        existing_qs = list(
            (await db.execute(select(Question).where(Question.id.in_(existing_ids))))
            .scalars()
            .all()
        )
        same_cog = [c for c in cands if c.cognitive_level == current_q.cognitive_level]
        pool = same_cog or cands
        non_dup = [c for c in pool if not _is_near_dup_of_picked(c, existing_qs)]
        final_pool = non_dup or pool

        rng = random.Random(req.seed)
        chosen = rng.choice(final_pool)
        exam_item.question_id = chosen.id

    await db.commit()
    hydrated = await hydrate_exams(db, [exam])
    return hydrated[0]

"""Questions CRUD, search/filter, hydration, QA revalidation, and version history."""

from __future__ import annotations

import copy
import uuid
from typing import Any

from pydantic import ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import DEFAULT_OWNER_ID
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError, UnprocessableError
from app.models.asset import Asset
from app.models.exam import Exam, ExamItem
from app.models.question import Question, QuestionTag, QuestionTaxonomy, QuestionVersion
from app.models.tag import Tag
from app.models.taxonomy import TaxonomyNode
from app.schemas.blocks import extract_search_text
from app.schemas.payloads import validate_payload_for_type
from app.schemas.questions import (
    QuestionBulkActionOut,
    QuestionBulkActionRequest,
    QuestionCreate,
    QuestionListOut,
    QuestionOut,
    QuestionUpdate,
)
from app.services.blueprints.service import load_validation_profile
from app.services.common.blocks import (
    collect_asset_ids,
    inject_asset_urls_in_blocks,
    inject_asset_urls_in_payload,
)
from app.services.common.queries import escape_like, expand_taxonomy_subtree
from app.services.ingestion.qa_validator import validate_question_draft


def make_question_snapshot(
    q: Question,
    taxonomy_node_ids: list[uuid.UUID],
    tag_ids: list[uuid.UUID],
) -> dict[str, Any]:
    """Build an immutable JSON snapshot of a question and its taxonomy/tag links."""
    return {
        "code": q.code,
        "question_type": q.question_type,
        "cognitive_level": q.cognitive_level,
        "status": q.status,
        "stem_blocks": copy.deepcopy(q.stem_blocks),
        "payload_json": copy.deepcopy(q.payload_json),
        "solution_blocks": copy.deepcopy(q.solution_blocks),
        "default_points": q.default_points,
        "shuffle_options_locked": q.shuffle_options_locked,
        "source_label": q.source_label,
        "taxonomy_node_ids": [str(x) for x in taxonomy_node_ids],
        "tag_ids": [str(x) for x in tag_ids],
    }


async def replace_question_links(
    db: AsyncSession,
    question_id: uuid.UUID,
    taxonomy_node_ids: list[uuid.UUID] | None,
    tag_ids: list[uuid.UUID] | None,
) -> None:
    """Replace taxonomy and/or tag link rows for a question."""
    if taxonomy_node_ids is not None:
        await db.execute(
            delete(QuestionTaxonomy).where(QuestionTaxonomy.question_id == question_id)
        )
        if taxonomy_node_ids:
            valid_tax = await db.execute(
                select(TaxonomyNode.id).where(TaxonomyNode.id.in_(taxonomy_node_ids))
            )
            for tid in valid_tax.scalars().all():
                db.add(QuestionTaxonomy(question_id=question_id, taxonomy_node_id=tid))

    if tag_ids is not None:
        await db.execute(delete(QuestionTag).where(QuestionTag.question_id == question_id))
        if tag_ids:
            valid_tags = await db.execute(select(Tag.id).where(Tag.id.in_(tag_ids)))
            for gid in valid_tags.scalars().all():
                db.add(QuestionTag(question_id=question_id, tag_id=gid))


async def hydrate_questions(
    db: AsyncSession,
    questions: list[Question],
    profile_code: str = "cv_7991_thpt",
) -> list[QuestionOut]:
    """Hydrate Question ORM rows with links, figure URLs/specs, and live QA warnings."""
    if not questions:
        return []
    q_ids = [q.id for q in questions]

    tax_res = await db.execute(
        select(QuestionTaxonomy).where(QuestionTaxonomy.question_id.in_(q_ids))
    )
    tax_map: dict[uuid.UUID, list[uuid.UUID]] = {qid: [] for qid in q_ids}
    for row in tax_res.scalars().all():
        tax_map[row.question_id].append(row.taxonomy_node_id)

    tag_res = await db.execute(select(QuestionTag).where(QuestionTag.question_id.in_(q_ids)))
    tag_map: dict[uuid.UUID, list[uuid.UUID]] = {qid: [] for qid in q_ids}
    for row in tag_res.scalars().all():
        tag_map[row.question_id].append(row.tag_id)

    asset_ids: set[uuid.UUID] = set()
    for q in questions:
        asset_ids |= collect_asset_ids(q.stem_blocks, q.payload_json, q.solution_blocks)

    assets_by_id: dict[str, Asset] = {}
    if asset_ids:
        a_res = await db.execute(select(Asset).where(Asset.id.in_(asset_ids)))
        for asset in a_res.scalars().all():
            assets_by_id[str(asset.id)] = asset

    profile = await load_validation_profile(db, profile_code)
    result: list[QuestionOut] = []
    for q in questions:
        stem = inject_asset_urls_in_blocks(q.stem_blocks, assets_by_id)
        payload = inject_asset_urls_in_payload(q.payload_json, assets_by_id)
        sol = inject_asset_urls_in_blocks(q.solution_blocks, assets_by_id)
        warnings = validate_question_draft(
            question_type=q.question_type,
            stem_blocks=stem,
            payload_json=payload,
            solution_blocks=sol,
            default_points=q.default_points,
            profile=profile,
        )
        result.append(
            QuestionOut(
                id=q.id,
                code=q.code,
                question_type=q.question_type,
                cognitive_level=q.cognitive_level,
                status=q.status,
                stem_blocks=stem,
                payload_json=payload,
                solution_blocks=sol,
                default_points=q.default_points,
                shuffle_options_locked=q.shuffle_options_locked,
                source_label=q.source_label,
                ai_generated=q.ai_generated,
                owner_id=q.owner_id,
                search_text=q.search_text,
                taxonomy_node_ids=tax_map[q.id],
                tag_ids=tag_map[q.id],
                qa_warnings=warnings,
                created_at=q.created_at,
                updated_at=q.updated_at,
            )
        )
    return result


async def list_questions(
    db: AsyncSession,
    *,
    q: str | None = None,
    question_type: str | None = None,
    cognitive_level: str | None = None,
    status_filter: str | None = None,
    taxonomy_node_id: uuid.UUID | None = None,
    include_subfolders: bool = True,
    unassigned: bool = False,
    tag_id: uuid.UUID | None = None,
    validation_profile_code: str = "cv_7991_thpt",
    page: int = 1,
    page_size: int = 20,
) -> QuestionListOut:
    """Search, filter, paginate, and hydrate questions."""
    stmt = select(Question)
    count_stmt = select(func.count(Question.id))

    if q and q.strip():
        pattern = f"%{escape_like(q.strip())}%"
        stmt = stmt.where(Question.search_text.ilike(pattern, escape="\\"))
        count_stmt = count_stmt.where(Question.search_text.ilike(pattern, escape="\\"))

    if question_type:
        stmt = stmt.where(Question.question_type == question_type)
        count_stmt = count_stmt.where(Question.question_type == question_type)

    if cognitive_level:
        stmt = stmt.where(Question.cognitive_level == cognitive_level)
        count_stmt = count_stmt.where(Question.cognitive_level == cognitive_level)

    if status_filter:
        stmt = stmt.where(Question.status == status_filter)
        count_stmt = count_stmt.where(Question.status == status_filter)
    else:
        stmt = stmt.where(Question.status != "archived")
        count_stmt = count_stmt.where(Question.status != "archived")

    if taxonomy_node_id is not None:
        target_ids = (
            await expand_taxonomy_subtree(db, [taxonomy_node_id])
            if include_subfolders
            else {taxonomy_node_id}
        )
        sub_tax = select(QuestionTaxonomy.question_id).where(
            QuestionTaxonomy.taxonomy_node_id.in_(target_ids)
        )
        stmt = stmt.where(Question.id.in_(sub_tax))
        count_stmt = count_stmt.where(Question.id.in_(sub_tax))
    elif unassigned:
        assigned_subq = select(QuestionTaxonomy.question_id).distinct()
        stmt = stmt.where(~Question.id.in_(assigned_subq))
        count_stmt = count_stmt.where(~Question.id.in_(assigned_subq))

    if tag_id is not None:
        sub_tag = select(QuestionTag.question_id).where(QuestionTag.tag_id == tag_id)
        stmt = stmt.where(Question.id.in_(sub_tag))
        count_stmt = count_stmt.where(Question.id.in_(sub_tag))

    total = int((await db.execute(count_stmt)).scalar_one())
    offset = (page - 1) * page_size
    rows_res = await db.execute(
        stmt.order_by(Question.created_at.desc()).offset(offset).limit(page_size)
    )
    rows = list(rows_res.scalars().all())
    items = await hydrate_questions(db, rows, validation_profile_code)
    return QuestionListOut(items=items, total=total, page=page, page_size=page_size)


async def create_question(
    db: AsyncSession,
    payload: QuestionCreate,
    *,
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> QuestionOut:
    """Create a question, links, and initial v1 snapshot."""
    try:
        validated_payload = validate_payload_for_type(payload.question_type, payload.payload_json)
    except (ValidationError, ValueError) as exc:
        raise UnprocessableError(str(exc)) from exc

    stem = [b.model_dump() for b in payload.stem_blocks]
    sol = [b.model_dump() for b in payload.solution_blocks]
    search_text = extract_search_text(stem, validated_payload, sol)

    q_obj = Question(
        id=uuid.uuid4(),
        code=payload.code.strip() or None if payload.code else None,
        question_type=payload.question_type,
        cognitive_level=payload.cognitive_level,
        status=payload.status,
        stem_blocks=stem,
        payload_json=validated_payload,
        solution_blocks=sol,
        default_points=payload.default_points,
        shuffle_options_locked=payload.shuffle_options_locked,
        source_label=payload.source_label,
        ai_generated=False,
        owner_id=owner_id,
        search_text=search_text,
    )
    db.add(q_obj)
    await db.flush()
    await replace_question_links(db, q_obj.id, payload.taxonomy_node_ids, payload.tag_ids)

    ver = QuestionVersion(
        question_id=q_obj.id,
        version_number=1,
        snapshot_json=make_question_snapshot(q_obj, payload.taxonomy_node_ids, payload.tag_ids),
        change_note="Tạo mới câu hỏi",
        created_by=owner_id,
    )
    db.add(ver)
    await db.commit()
    await db.refresh(q_obj)
    return (await hydrate_questions(db, [q_obj], payload.validation_profile_code))[0]


async def get_question(
    db: AsyncSession,
    question_id: uuid.UUID,
    *,
    validation_profile_code: str = "cv_7991_thpt",
) -> QuestionOut:
    """Fetch and hydrate a single question."""
    q_obj = await db.get(Question, question_id)
    if q_obj is None:
        raise NotFoundError("Không tìm thấy câu hỏi.")
    return (await hydrate_questions(db, [q_obj], validation_profile_code))[0]


async def update_question(
    db: AsyncSession,
    question_id: uuid.UUID,
    payload: QuestionUpdate,
    *,
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> QuestionOut:
    """Update question fields/links and record a new QuestionVersion snapshot."""
    q_obj = await db.get(Question, question_id)
    if q_obj is None:
        raise NotFoundError("Không tìm thấy câu hỏi.")

    target_qtype = (
        payload.question_type if payload.question_type is not None else q_obj.question_type
    )
    validated_payload: dict[str, Any] | None = None
    if payload.payload_json is not None:
        try:
            validated_payload = validate_payload_for_type(target_qtype, payload.payload_json)
        except (ValidationError, ValueError) as exc:
            raise UnprocessableError(str(exc)) from exc

    if "code" in payload.model_fields_set:
        q_obj.code = payload.code.strip() or None if payload.code is not None else None
    if payload.question_type is not None:
        q_obj.question_type = payload.question_type
    if payload.cognitive_level is not None:
        q_obj.cognitive_level = payload.cognitive_level
    if payload.status is not None:
        q_obj.status = payload.status
    if payload.stem_blocks is not None:
        q_obj.stem_blocks = [b.model_dump() for b in payload.stem_blocks]
    if validated_payload is not None:
        q_obj.payload_json = validated_payload
    if payload.solution_blocks is not None:
        q_obj.solution_blocks = [b.model_dump() for b in payload.solution_blocks]
    if "default_points" in payload.model_fields_set:
        q_obj.default_points = payload.default_points
    if payload.shuffle_options_locked is not None:
        q_obj.shuffle_options_locked = payload.shuffle_options_locked
    if "source_label" in payload.model_fields_set:
        q_obj.source_label = payload.source_label

    q_obj.search_text = extract_search_text(
        q_obj.stem_blocks, q_obj.payload_json, q_obj.solution_blocks
    )

    if payload.taxonomy_node_ids is not None or payload.tag_ids is not None:
        await replace_question_links(db, q_obj.id, payload.taxonomy_node_ids, payload.tag_ids)

    await db.flush()

    tax_ids = list(
        (
            await db.execute(
                select(QuestionTaxonomy.taxonomy_node_id).where(
                    QuestionTaxonomy.question_id == q_obj.id
                )
            )
        )
        .scalars()
        .all()
    )
    tag_ids = list(
        (await db.execute(select(QuestionTag.tag_id).where(QuestionTag.question_id == q_obj.id)))
        .scalars()
        .all()
    )

    max_ver_res = await db.execute(
        select(func.coalesce(func.max(QuestionVersion.version_number), 0)).where(
            QuestionVersion.question_id == q_obj.id
        )
    )
    next_ver = int(max_ver_res.scalar_one()) + 1
    db.add(
        QuestionVersion(
            question_id=q_obj.id,
            version_number=next_ver,
            snapshot_json=make_question_snapshot(q_obj, tax_ids, tag_ids),
            change_note=payload.change_note or f"Cập nhật phiên bản v{next_ver}",
            created_by=owner_id,
        )
    )

    await db.commit()
    await db.refresh(q_obj)
    return (await hydrate_questions(db, [q_obj], payload.validation_profile_code))[0]


async def delete_question(
    db: AsyncSession,
    question_id: uuid.UUID,
    *,
    hard: bool = False,
) -> None:
    """Archive or hard-delete a question (blocking hard delete if referenced in an exam)."""
    q_obj = await db.get(Question, question_id)
    if q_obj is None:
        raise NotFoundError("Không tìm thấy câu hỏi.")
    if hard:
        used_res = await db.execute(
            select(Exam.title)
            .join(ExamItem, ExamItem.exam_id == Exam.id)
            .where(ExamItem.question_id == question_id)
            .distinct()
            .limit(5)
        )
        exam_titles = list(used_res.scalars().all())
        if exam_titles:
            raise ConflictError(
                f"Không thể xóa vĩnh viễn vì câu hỏi đang nằm trong đề thi: "
                f"{', '.join(exam_titles)}. Hãy gỡ khỏi đề thi trước hoặc chuyển sang Lưu trữ."
            )
        await db.delete(q_obj)
    else:
        q_obj.status = "archived"
    await db.commit()


async def bulk_questions_action(
    db: AsyncSession,
    payload: QuestionBulkActionRequest,
) -> QuestionBulkActionOut:
    """Apply a bulk status, folder move/tag, or archive/delete action to selected questions."""
    unique_ids = list(dict.fromkeys(payload.question_ids))
    rows_res = await db.execute(select(Question).where(Question.id.in_(unique_ids)))
    existing: dict[uuid.UUID, Question] = {q.id: q for q in rows_res.scalars().all()}
    found_ids = list(existing.keys())

    if payload.action == "set_status":
        if payload.status is None:
            raise BadRequestError("Cần chọn trạng thái đích.")
        for q_obj in existing.values():
            q_obj.status = payload.status
        await db.commit()
        return QuestionBulkActionOut(action=payload.action, affected_count=len(existing))

    if payload.action == "move_to_folder":
        if payload.folder_id is not None:
            folder = await db.get(TaxonomyNode, payload.folder_id)
            if folder is None:
                raise NotFoundError("Không tìm thấy thư mục đích.")
        if found_ids:
            await db.execute(
                delete(QuestionTaxonomy).where(QuestionTaxonomy.question_id.in_(found_ids))
            )
            if payload.folder_id is not None:
                for qid in found_ids:
                    db.add(QuestionTaxonomy(question_id=qid, taxonomy_node_id=payload.folder_id))
        await db.commit()
        return QuestionBulkActionOut(action=payload.action, affected_count=len(found_ids))

    if payload.action == "add_to_folder":
        if payload.folder_id is None:
            raise BadRequestError("Cần chọn thư mục để gán câu hỏi.")
        folder = await db.get(TaxonomyNode, payload.folder_id)
        if folder is None:
            raise NotFoundError("Không tìm thấy thư mục đích.")
        if found_ids:
            linked_res = await db.execute(
                select(QuestionTaxonomy.question_id).where(
                    QuestionTaxonomy.question_id.in_(found_ids),
                    QuestionTaxonomy.taxonomy_node_id == payload.folder_id,
                )
            )
            already = set(linked_res.scalars().all())
            for qid in found_ids:
                if qid not in already:
                    db.add(QuestionTaxonomy(question_id=qid, taxonomy_node_id=payload.folder_id))
        await db.commit()
        return QuestionBulkActionOut(action=payload.action, affected_count=len(found_ids))

    if payload.action == "remove_from_folder":
        if payload.folder_id is None:
            raise BadRequestError("Cần chọn thư mục cần gỡ.")
        if found_ids:
            await db.execute(
                delete(QuestionTaxonomy).where(
                    QuestionTaxonomy.question_id.in_(found_ids),
                    QuestionTaxonomy.taxonomy_node_id == payload.folder_id,
                )
            )
        await db.commit()
        return QuestionBulkActionOut(action=payload.action, affected_count=len(found_ids))

    # action == "delete"
    if not payload.hard:
        for q_obj in existing.values():
            q_obj.status = "archived"
        await db.commit()
        return QuestionBulkActionOut(action=payload.action, affected_count=len(existing))

    used_map: dict[uuid.UUID, list[str]] = {}
    if found_ids:
        used_res = await db.execute(
            select(ExamItem.question_id, Exam.title)
            .join(Exam, Exam.id == ExamItem.exam_id)
            .where(ExamItem.question_id.in_(found_ids))
        )
        for qid, exam_title in used_res.all():
            titles = used_map.setdefault(qid, [])
            if exam_title not in titles:
                titles.append(exam_title)

    affected = 0
    skipped_ids: list[uuid.UUID] = []
    skipped_reasons: list[str] = []
    for qid, q_obj in existing.items():
        if qid in used_map:
            skipped_ids.append(qid)
            label = q_obj.code or str(qid)[:8]
            skipped_reasons.append(
                f"Câu {label} đang nằm trong đề thi: {', '.join(used_map[qid][:2])}"
            )
        else:
            await db.delete(q_obj)
            affected += 1

    await db.commit()
    return QuestionBulkActionOut(
        action=payload.action,
        affected_count=affected,
        skipped_ids=skipped_ids,
        skipped_reasons=skipped_reasons,
    )


async def list_question_versions(
    db: AsyncSession,
    question_id: uuid.UUID,
) -> list[QuestionVersion]:
    """List version history for a question, newest first."""
    q_obj = await db.get(Question, question_id)
    if q_obj is None:
        raise NotFoundError("Không tìm thấy câu hỏi.")
    res = await db.execute(
        select(QuestionVersion)
        .where(QuestionVersion.question_id == question_id)
        .order_by(QuestionVersion.version_number.desc())
    )
    return list(res.scalars().all())


async def restore_question_version(
    db: AsyncSession,
    question_id: uuid.UUID,
    version_id: uuid.UUID,
    *,
    validation_profile_code: str = "cv_7991_thpt",
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> QuestionOut:
    """Restore question state from a previous QuestionVersion snapshot."""
    q_obj = await db.get(Question, question_id)
    ver = await db.get(QuestionVersion, version_id)
    if q_obj is None or ver is None or ver.question_id != question_id:
        raise NotFoundError("Không tìm thấy câu hỏi hoặc phiên bản.")

    snap = ver.snapshot_json
    q_obj.code = snap.get("code")
    q_obj.question_type = snap.get("question_type", q_obj.question_type)
    q_obj.cognitive_level = snap.get("cognitive_level", q_obj.cognitive_level)
    q_obj.status = snap.get("status", q_obj.status)
    q_obj.stem_blocks = copy.deepcopy(snap.get("stem_blocks", []))
    q_obj.payload_json = copy.deepcopy(snap.get("payload_json", {}))
    q_obj.solution_blocks = copy.deepcopy(snap.get("solution_blocks", []))
    q_obj.default_points = snap.get("default_points")
    q_obj.shuffle_options_locked = bool(snap.get("shuffle_options_locked", False))
    q_obj.source_label = snap.get("source_label")
    q_obj.search_text = extract_search_text(
        q_obj.stem_blocks, q_obj.payload_json, q_obj.solution_blocks
    )

    snap_tax = [uuid.UUID(x) for x in snap.get("taxonomy_node_ids", [])]
    snap_tags = [uuid.UUID(x) for x in snap.get("tag_ids", [])]
    await replace_question_links(db, q_obj.id, snap_tax, snap_tags)

    max_ver_res = await db.execute(
        select(func.coalesce(func.max(QuestionVersion.version_number), 0)).where(
            QuestionVersion.question_id == q_obj.id
        )
    )
    next_ver = int(max_ver_res.scalar_one()) + 1
    db.add(
        QuestionVersion(
            question_id=q_obj.id,
            version_number=next_ver,
            snapshot_json=copy.deepcopy(snap),
            change_note=f"Khôi phục từ phiên bản v{ver.version_number}",
            created_by=owner_id,
        )
    )
    await db.commit()
    await db.refresh(q_obj)
    return (await hydrate_questions(db, [q_obj], validation_profile_code))[0]

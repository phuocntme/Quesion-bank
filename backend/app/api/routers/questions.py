"""Questions CRUD, search/filter, QA revalidation, and version history/restore."""

from __future__ import annotations

import copy
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DEFAULT_OWNER_ID, get_db
from app.models.asset import Asset
from app.models.blueprint import ExamBlueprint
from app.models.question import Question, QuestionTag, QuestionTaxonomy, QuestionVersion
from app.models.tag import Tag
from app.models.taxonomy import TaxonomyNode
from app.schemas.blocks import extract_search_text
from app.schemas.payloads import validate_payload_for_type
from app.schemas.questions import (
    QuestionCreate,
    QuestionListOut,
    QuestionOut,
    QuestionUpdate,
    QuestionVersionOut,
)
from app.services.ingestion.qa_validator import DEFAULT_CV_7991_PROFILE, validate_question_draft

router = APIRouter(prefix="/api/questions", tags=["questions"])


def _escape_like(value: str) -> str:
    """Escape SQL LIKE wildcards (\\\\, %, _) before wrapping with %...%."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _collect_asset_ids(
    stem_blocks: list[dict[str, Any]],
    payload_json: dict[str, Any],
    solution_blocks: list[dict[str, Any]],
) -> set[uuid.UUID]:
    ids: set[uuid.UUID] = set()

    def scan(blocks: list[dict[str, Any]]) -> None:
        for b in blocks:
            if b.get("type") == "figure_ref" and b.get("asset_id"):
                try:
                    ids.add(uuid.UUID(str(b["asset_id"])))
                except ValueError:
                    pass

    scan(stem_blocks)
    for opt in payload_json.get("options", []):
        scan(opt.get("blocks", []))
    for stmt in payload_json.get("statements", []):
        scan(stmt.get("blocks", []))
        scan(stmt.get("explanation_blocks", []))
    for sub in payload_json.get("sub_questions", []):
        scan(sub.get("prompt_blocks", []))
        scan(sub.get("solution_blocks", []))
    scan(solution_blocks)
    return ids


def _inject_urls(
    blocks: list[dict[str, Any]],
    assets_by_id: dict[str, Asset],
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for b in blocks:
        nb = dict(b)
        if nb.get("type") == "figure_ref" and nb.get("asset_id"):
            asset = assets_by_id.get(str(nb["asset_id"]))
            if asset is not None:
                if not nb.get("url") and asset.file_path:
                    nb["url"] = f"/media/{asset.file_path}"
                nb["asset_kind"] = asset.kind
                if (
                    asset.kind in ("variation_table", "function_plot_2d")
                    and asset.spec_json is not None
                ):
                    nb["spec_json"] = asset.spec_json
                if asset.rendered_svg_path:
                    nb["rendered_svg_url"] = f"/media/{asset.rendered_svg_path}"
        out.append(nb)
    return out


def _inject_payload_urls(
    payload: dict[str, Any],
    assets_by_id: dict[str, Asset],
) -> dict[str, Any]:
    out = dict(payload)
    if "options" in out:
        out["options"] = [
            {**opt, "blocks": _inject_urls(opt.get("blocks", []), assets_by_id)}
            for opt in out["options"]
        ]
    if "statements" in out:
        out["statements"] = [
            {
                **stmt,
                "blocks": _inject_urls(stmt.get("blocks", []), assets_by_id),
                "explanation_blocks": _inject_urls(
                    stmt.get("explanation_blocks", []), assets_by_id
                ),
            }
            for stmt in out["statements"]
        ]
    if "sub_questions" in out:
        out["sub_questions"] = [
            {
                **sub,
                "prompt_blocks": _inject_urls(sub.get("prompt_blocks", []), assets_by_id),
                "solution_blocks": _inject_urls(sub.get("solution_blocks", []), assets_by_id),
            }
            for sub in out["sub_questions"]
        ]
    return out


async def _load_validation_profile(db: AsyncSession, code: str) -> dict[str, Any]:
    res = await db.execute(select(ExamBlueprint).where(ExamBlueprint.code == code))
    bp = res.scalar_one_or_none()
    return bp.validation_profile_json if bp else DEFAULT_CV_7991_PROFILE


async def _hydrate_questions(
    db: AsyncSession,
    questions: list[Question],
    profile_code: str = "cv_7991_thpt",
) -> list[QuestionOut]:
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
        asset_ids |= _collect_asset_ids(q.stem_blocks, q.payload_json, q.solution_blocks)

    assets_by_id: dict[str, Asset] = {}
    if asset_ids:
        a_res = await db.execute(select(Asset).where(Asset.id.in_(asset_ids)))
        for asset in a_res.scalars().all():
            assets_by_id[str(asset.id)] = asset

    profile = await _load_validation_profile(db, profile_code)
    result: list[QuestionOut] = []
    for q in questions:
        stem = _inject_urls(q.stem_blocks, assets_by_id)
        payload = _inject_payload_urls(q.payload_json, assets_by_id)
        sol = _inject_urls(q.solution_blocks, assets_by_id)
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


def _make_snapshot(
    q: Question,
    taxonomy_node_ids: list[uuid.UUID],
    tag_ids: list[uuid.UUID],
) -> dict[str, Any]:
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


async def _replace_links(
    db: AsyncSession,
    question_id: uuid.UUID,
    taxonomy_node_ids: list[uuid.UUID] | None,
    tag_ids: list[uuid.UUID] | None,
) -> None:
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


@router.get("", response_model=QuestionListOut)
async def list_questions(
    q: str | None = Query(default=None),
    question_type: str | None = Query(default=None),
    cognitive_level: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    taxonomy_node_id: uuid.UUID | None = Query(default=None),
    tag_id: uuid.UUID | None = Query(default=None),
    validation_profile_code: str = Query(default="cv_7991_thpt"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> QuestionListOut:
    stmt = select(Question)
    count_stmt = select(func.count(Question.id))

    if q and q.strip():
        pattern = f"%{_escape_like(q.strip())}%"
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
        sub_tax = select(QuestionTaxonomy.question_id).where(
            QuestionTaxonomy.taxonomy_node_id == taxonomy_node_id
        )
        stmt = stmt.where(Question.id.in_(sub_tax))
        count_stmt = count_stmt.where(Question.id.in_(sub_tax))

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
    items = await _hydrate_questions(db, rows, validation_profile_code)
    return QuestionListOut(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=QuestionOut, status_code=status.HTTP_201_CREATED)
async def create_question(
    payload: QuestionCreate,
    db: AsyncSession = Depends(get_db),
) -> QuestionOut:
    try:
        validated_payload = validate_payload_for_type(payload.question_type, payload.payload_json)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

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
        owner_id=DEFAULT_OWNER_ID,
        search_text=search_text,
    )
    db.add(q_obj)
    await db.flush()
    await _replace_links(db, q_obj.id, payload.taxonomy_node_ids, payload.tag_ids)

    ver = QuestionVersion(
        question_id=q_obj.id,
        version_number=1,
        snapshot_json=_make_snapshot(q_obj, payload.taxonomy_node_ids, payload.tag_ids),
        change_note="Tạo mới câu hỏi",
        created_by=DEFAULT_OWNER_ID,
    )
    db.add(ver)
    await db.commit()
    await db.refresh(q_obj)
    return (await _hydrate_questions(db, [q_obj], payload.validation_profile_code))[0]


@router.get("/{question_id}", response_model=QuestionOut)
async def get_question(
    question_id: uuid.UUID,
    validation_profile_code: str = Query(default="cv_7991_thpt"),
    db: AsyncSession = Depends(get_db),
) -> QuestionOut:
    q_obj = await db.get(Question, question_id)
    if q_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy câu hỏi.")
    return (await _hydrate_questions(db, [q_obj], validation_profile_code))[0]


@router.patch("/{question_id}", response_model=QuestionOut)
async def update_question(
    question_id: uuid.UUID,
    payload: QuestionUpdate,
    db: AsyncSession = Depends(get_db),
) -> QuestionOut:
    q_obj = await db.get(Question, question_id)
    if q_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy câu hỏi.")

    target_qtype = (
        payload.question_type if payload.question_type is not None else q_obj.question_type
    )
    validated_payload: dict[str, Any] | None = None
    if payload.payload_json is not None:
        try:
            validated_payload = validate_payload_for_type(target_qtype, payload.payload_json)
        except (ValidationError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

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
        await _replace_links(db, q_obj.id, payload.taxonomy_node_ids, payload.tag_ids)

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
            snapshot_json=_make_snapshot(q_obj, tax_ids, tag_ids),
            change_note=payload.change_note or f"Cập nhật phiên bản v{next_ver}",
            created_by=DEFAULT_OWNER_ID,
        )
    )

    await db.commit()
    await db.refresh(q_obj)
    return (await _hydrate_questions(db, [q_obj], payload.validation_profile_code))[0]


@router.delete("/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_question(
    question_id: uuid.UUID,
    hard: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> None:
    q_obj = await db.get(Question, question_id)
    if q_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy câu hỏi.")
    if hard:
        await db.delete(q_obj)
    else:
        q_obj.status = "archived"
    await db.commit()


@router.get("/{question_id}/versions", response_model=list[QuestionVersionOut])
async def list_question_versions(
    question_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> list[QuestionVersion]:
    q_obj = await db.get(Question, question_id)
    if q_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy câu hỏi.")
    res = await db.execute(
        select(QuestionVersion)
        .where(QuestionVersion.question_id == question_id)
        .order_by(QuestionVersion.version_number.desc())
    )
    return list(res.scalars().all())


@router.post("/{question_id}/versions/{version_id}/restore", response_model=QuestionOut)
async def restore_question_version(
    question_id: uuid.UUID,
    version_id: uuid.UUID,
    validation_profile_code: str = Query(default="cv_7991_thpt"),
    db: AsyncSession = Depends(get_db),
) -> QuestionOut:
    q_obj = await db.get(Question, question_id)
    ver = await db.get(QuestionVersion, version_id)
    if q_obj is None or ver is None or ver.question_id != question_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy câu hỏi hoặc phiên bản.",
        )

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
    await _replace_links(db, q_obj.id, snap_tax, snap_tags)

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
            created_by=DEFAULT_OWNER_ID,
        )
    )
    await db.commit()
    await db.refresh(q_obj)
    return (await _hydrate_questions(db, [q_obj], validation_profile_code))[0]

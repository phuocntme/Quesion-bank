"""Exam CRUD, hydration, structure replacement, and one-click creation from imports."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import DEFAULT_OWNER_ID
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError, UnprocessableError
from app.models.blueprint import ExamBlueprint
from app.models.branding import BrandingProfile
from app.models.collection import ExamCollection, ExamCollectionItem
from app.models.exam import Exam, ExamItem, ExamSection
from app.models.import_job import ImportItem, ImportJob
from app.models.question import Question
from app.schemas.exams import (
    ExamCreate,
    ExamDetailOut,
    ExamItemOut,
    ExamOut,
    ExamSectionIn,
    ExamSectionOut,
    ExamStructureUpdate,
    ExamUpdate,
    FromImportExamsOut,
    FromImportExamsRequest,
)
from app.services.common.queries import escape_like

_PART_ORDER: dict[str, int] = {"I": 0, "II": 1, "III": 2, "IV": 3}
_DEFAULT_PART_TITLES: dict[str, str] = {
    "I": "Phần I. Câu trắc nghiệm nhiều phương án lựa chọn",
    "II": "Phần II. Câu trắc nghiệm đúng sai",
    "III": "Phần III. Câu trắc nghiệm trả lời ngắn",
    "IV": "Phần IV. Tự luận",
}
_NON_NULLABLE_FIELDS = {"title", "subject_label", "duration_minutes", "total_points", "status"}


async def hydrate_exams(db: AsyncSession, exams: list[Exam]) -> list[ExamDetailOut]:
    """Hydrate Exam ORM rows with ordered sections and exam items."""
    if not exams:
        return []
    exam_ids = [ex.id for ex in exams]

    sec_res = await db.execute(
        select(ExamSection)
        .where(ExamSection.exam_id.in_(exam_ids))
        .order_by(ExamSection.order_index.asc(), ExamSection.created_at.asc())
    )
    sections = list(sec_res.scalars().all())

    item_res = await db.execute(
        select(ExamItem)
        .where(ExamItem.exam_id.in_(exam_ids))
        .order_by(ExamItem.order_index.asc(), ExamItem.created_at.asc())
    )
    items_by_section: dict[uuid.UUID, list[ExamItemOut]] = {}
    for item in item_res.scalars().all():
        items_by_section.setdefault(item.section_id, []).append(ExamItemOut.model_validate(item))

    sections_by_exam: dict[uuid.UUID, list[ExamSectionOut]] = {eid: [] for eid in exam_ids}
    for sec in sections:
        sec_out = ExamSectionOut(
            id=sec.id,
            exam_id=sec.exam_id,
            order_index=sec.order_index,
            part_label=sec.part_label,
            title=sec.title,
            instructions=sec.instructions,
            question_type=sec.question_type,
            target_points=sec.target_points,
            items=items_by_section.get(sec.id, []),
            created_at=sec.created_at,
            updated_at=sec.updated_at,
        )
        sections_by_exam[sec.exam_id].append(sec_out)

    out: list[ExamDetailOut] = []
    for ex in exams:
        base = ExamOut.model_validate(ex)
        out.append(ExamDetailOut(**base.model_dump(), sections=sections_by_exam[ex.id]))
    return out


async def _verify_refs(
    db: AsyncSession,
    blueprint_id: uuid.UUID | None,
    branding_profile_id: uuid.UUID | None,
) -> None:
    if blueprint_id is not None and await db.get(ExamBlueprint, blueprint_id) is None:
        raise UnprocessableError("Không tìm thấy mẫu blueprint được chọn.")
    if (
        branding_profile_id is not None
        and await db.get(BrandingProfile, branding_profile_id) is None
    ):
        raise UnprocessableError("Không tìm thấy hồ sơ thương hiệu được chọn.")


async def _verify_question_ids(
    db: AsyncSession,
    sections: list[ExamSectionIn],
) -> None:
    q_ids = {item.question_id for sec in sections for item in sec.items}
    if not q_ids:
        return
    res = await db.execute(select(Question.id).where(Question.id.in_(q_ids)))
    found = set(res.scalars().all())
    missing = q_ids - found
    if missing:
        raise UnprocessableError(f"Không tìm thấy câu hỏi tham chiếu ({next(iter(missing))}).")


async def _insert_sections_and_items(
    db: AsyncSession,
    exam_id: uuid.UUID,
    sections: list[ExamSectionIn],
) -> None:
    for sec_in in sections:
        sec = ExamSection(
            id=uuid.uuid4(),
            exam_id=exam_id,
            order_index=sec_in.order_index,
            part_label=sec_in.part_label,
            title=sec_in.title,
            instructions=sec_in.instructions,
            question_type=sec_in.question_type,
            target_points=sec_in.target_points,
        )
        db.add(sec)
        await db.flush()
        for item_in in sec_in.items:
            db.add(
                ExamItem(
                    id=uuid.uuid4(),
                    exam_id=exam_id,
                    section_id=sec.id,
                    question_id=item_in.question_id,
                    order_index=item_in.order_index,
                    points_override=item_in.points_override,
                    lock_position=item_in.lock_position,
                    lock_inner_shuffle=item_in.lock_inner_shuffle,
                )
            )


async def list_exams(
    db: AsyncSession,
    *,
    q: str | None = None,
    status_filter: str | None = None,
) -> list[ExamDetailOut]:
    """List exams filtered by title query and status."""
    stmt = select(Exam)
    if q and q.strip():
        escaped = escape_like(q.strip())
        stmt = stmt.where(Exam.title.ilike(f"%{escaped}%", escape="\\"))
    if status_filter:
        stmt = stmt.where(Exam.status == status_filter)
    res = await db.execute(stmt.order_by(Exam.created_at.desc()))
    return await hydrate_exams(db, list(res.scalars().all()))


async def create_exam(
    db: AsyncSession,
    payload: ExamCreate,
    *,
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> ExamDetailOut:
    """Create an exam and optional sections/items."""
    await _verify_refs(db, payload.blueprint_id, payload.branding_profile_id)
    await _verify_question_ids(db, payload.sections)

    sections_to_insert = list(payload.sections)
    if not sections_to_insert and payload.blueprint_id is not None:
        bp = await db.get(ExamBlueprint, payload.blueprint_id)
        if bp and bp.sections_json:
            roman = ["I", "II", "III", "IV", "V", "VI"]
            for idx, sec in enumerate(bp.sections_json):
                part = str(
                    sec.get("part_label")
                    or sec.get("part")
                    or (roman[idx] if idx < len(roman) else str(idx + 1))
                )
                q_type = str(sec.get("question_type") or "mcq")
                sec_title = str(sec.get("title") or _DEFAULT_PART_TITLES.get(part, f"Phần {part}"))
                raw_pts = (
                    sec.get("target_points")
                    if sec.get("target_points") is not None
                    else sec.get("total_points")
                )
                sections_to_insert.append(
                    ExamSectionIn(
                        order_index=int(sec.get("order_index", idx)),
                        part_label=part,
                        title=sec_title,
                        instructions=sec.get("instructions"),
                        question_type=q_type,  # type: ignore[arg-type]
                        target_points=float(raw_pts) if raw_pts is not None else None,
                        items=[],
                    )
                )

    exam = Exam(
        id=uuid.uuid4(),
        title=payload.title,
        code=payload.code,
        school_year=payload.school_year,
        subject_label=payload.subject_label,
        grade_label=payload.grade_label,
        duration_minutes=payload.duration_minutes,
        total_points=payload.total_points,
        blueprint_id=payload.blueprint_id,
        branding_profile_id=payload.branding_profile_id,
        status=payload.status,
        notes=payload.notes,
        owner_id=owner_id,
    )
    db.add(exam)
    await db.flush()
    if sections_to_insert:
        await _insert_sections_and_items(db, exam.id, sections_to_insert)
    await db.commit()
    await db.refresh(exam)
    return (await hydrate_exams(db, [exam]))[0]


async def create_exams_from_import(
    db: AsyncSession,
    import_job_id: uuid.UUID,
    payload: FromImportExamsRequest | None = None,
    *,
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> FromImportExamsOut:
    """Create exams grouped by exam_index/part_label and optional collection from import."""
    req = payload or FromImportExamsRequest()
    import_job = await db.get(ImportJob, import_job_id)
    if import_job is None:
        raise NotFoundError("Không tìm thấy phiên import.")

    item_res = await db.execute(
        select(ImportItem)
        .where(
            ImportItem.import_job_id == import_job_id,
            ImportItem.status == "approved",
            ImportItem.approved_question_id.isnot(None),
        )
        .order_by(
            ImportItem.exam_index.asc(),
            ImportItem.question_number.asc(),
            ImportItem.item_index.asc(),
        )
    )
    approved_items = list(item_res.scalars().all())
    if not approved_items:
        raise BadRequestError("Chưa có câu hỏi nào được duyệt trong phiên import này.")

    q_ids = {it.approved_question_id for it in approved_items if it.approved_question_id}
    existing_q_res = await db.execute(select(Question.id).where(Question.id.in_(q_ids)))
    existing_q_ids = set(existing_q_res.scalars().all())
    if existing_q_ids != q_ids:
        raise UnprocessableError(
            "Một số câu hỏi đã duyệt không còn tồn tại trong ngân hàng câu hỏi."
        )

    bp_code = (
        req.blueprint_code
        if "blueprint_code" in req.model_fields_set and req.blueprint_code
        else import_job.validation_profile_code
    )
    bp_res = await db.execute(select(ExamBlueprint).where(ExamBlueprint.code == bp_code))
    bp = bp_res.scalar_one_or_none()
    if bp is None and bp_code != import_job.validation_profile_code:
        bp_res = await db.execute(
            select(ExamBlueprint).where(ExamBlueprint.code == import_job.validation_profile_code)
        )
        bp = bp_res.scalar_one_or_none()

    branding_id = req.branding_profile_id
    if branding_id is not None:
        await _verify_refs(db, None, branding_id)
    else:
        def_res = await db.execute(
            select(BrandingProfile.id).where(BrandingProfile.is_default.is_(True)).limit(1)
        )
        branding_id = def_res.scalar_one_or_none()

    section_pts_map: dict[str, float | None] = {}
    if bp and isinstance(bp.sections_json, list):
        for raw_sec in bp.sections_json:
            if isinstance(raw_sec, dict) and raw_sec.get("part_label"):
                pts_val = raw_sec.get("target_points")
                section_pts_map[str(raw_sec["part_label"])] = (
                    float(pts_val) if isinstance(pts_val, (int, float)) else None
                )

    by_exam: dict[int, list[ImportItem]] = {}
    for item in approved_items:
        by_exam.setdefault(item.exam_index, []).append(item)

    prefix = (req.title_prefix or "Đề số").strip()
    created_exams: list[Exam] = []
    for exam_idx in sorted(by_exam):
        exam_items = by_exam[exam_idx]
        exam = Exam(
            id=uuid.uuid4(),
            title=f"{prefix} {exam_idx}",
            school_year=req.school_year,
            subject_label="Toán",
            duration_minutes=bp.duration_minutes if bp else 90,
            total_points=bp.total_points if bp else 10.0,
            blueprint_id=bp.id if bp else None,
            branding_profile_id=branding_id,
            status="draft",
            owner_id=owner_id,
        )
        db.add(exam)
        await db.flush()

        by_part: dict[str, list[ImportItem]] = {}
        part_first_seen: dict[str, int] = {}
        for idx, it in enumerate(exam_items):
            p_lbl = (it.part_label or "I").strip() or "I"
            if p_lbl not in part_first_seen:
                part_first_seen[p_lbl] = idx
            by_part.setdefault(p_lbl, []).append(it)

        sorted_parts = sorted(
            by_part.keys(),
            key=lambda p: (_PART_ORDER.get(p, 99), part_first_seen[p]),
        )
        for sec_idx, part_lbl in enumerate(sorted_parts):
            part_items = sorted(
                by_part[part_lbl],
                key=lambda it: (it.question_number, it.item_index),
            )
            sec = ExamSection(
                id=uuid.uuid4(),
                exam_id=exam.id,
                order_index=sec_idx,
                part_label=part_lbl,
                title=_DEFAULT_PART_TITLES.get(part_lbl, f"Phần {part_lbl}"),
                question_type=part_items[0].question_type,
                target_points=section_pts_map.get(part_lbl),
            )
            db.add(sec)
            await db.flush()
            for item_idx, it in enumerate(part_items):
                if it.approved_question_id is None:
                    continue
                db.add(
                    ExamItem(
                        id=uuid.uuid4(),
                        exam_id=exam.id,
                        section_id=sec.id,
                        question_id=it.approved_question_id,
                        order_index=item_idx,
                    )
                )
        created_exams.append(exam)

    collection: ExamCollection | None = None
    if req.create_collection:
        raw_col_title = req.collection_title or f"Tuyển tập từ {import_job.exam_filename}"
        col_title = raw_col_title.strip()[:255]
        collection = ExamCollection(
            id=uuid.uuid4(),
            title=col_title,
            school_year=req.school_year,
            branding_profile_id=branding_id,
            owner_id=owner_id,
        )
        db.add(collection)
        await db.flush()
        for col_idx, exam in enumerate(created_exams):
            db.add(
                ExamCollectionItem(
                    id=uuid.uuid4(),
                    collection_id=collection.id,
                    exam_id=exam.id,
                    order_index=col_idx,
                )
            )

    await db.commit()
    for exam in created_exams:
        await db.refresh(exam)

    out_exams: list[Any] = [ExamOut.model_validate(ex) for ex in created_exams]
    return FromImportExamsOut(
        exams=out_exams,
        collection_id=collection.id if collection else None,
    )


async def get_exam(db: AsyncSession, exam_id: uuid.UUID) -> ExamDetailOut:
    """Fetch a single hydrated exam."""
    exam = await db.get(Exam, exam_id)
    if exam is None:
        raise NotFoundError("Không tìm thấy đề thi.")
    return (await hydrate_exams(db, [exam]))[0]


async def update_exam(
    db: AsyncSession,
    exam_id: uuid.UUID,
    payload: ExamUpdate,
) -> ExamDetailOut:
    """Update exam metadata fields."""
    exam = await db.get(Exam, exam_id)
    if exam is None:
        raise NotFoundError("Không tìm thấy đề thi.")

    updates = payload.model_dump(exclude_unset=True)
    for key in _NON_NULLABLE_FIELDS:
        if key in updates and updates[key] is None:
            raise UnprocessableError(f"Trường '{key}' không được để rỗng.")

    await _verify_refs(
        db,
        updates.get("blueprint_id"),
        updates.get("branding_profile_id"),
    )

    for key, value in updates.items():
        setattr(exam, key, value)

    await db.commit()
    await db.refresh(exam)
    return (await hydrate_exams(db, [exam]))[0]


async def update_exam_structure(
    db: AsyncSession,
    exam_id: uuid.UUID,
    payload: ExamStructureUpdate,
) -> ExamDetailOut:
    """Atomically replace all sections and items of an exam."""
    exam = await db.get(Exam, exam_id)
    if exam is None:
        raise NotFoundError("Không tìm thấy đề thi.")

    await _verify_question_ids(db, payload.sections)

    await db.execute(delete(ExamItem).where(ExamItem.exam_id == exam_id))
    await db.execute(delete(ExamSection).where(ExamSection.exam_id == exam_id))
    await db.flush()

    await _insert_sections_and_items(db, exam_id, payload.sections)
    await db.commit()
    await db.refresh(exam)
    return (await hydrate_exams(db, [exam]))[0]


async def delete_exam(db: AsyncSession, exam_id: uuid.UUID) -> None:
    """Delete an exam, returning 409 Conflict if referenced by a collection."""
    exam = await db.get(Exam, exam_id)
    if exam is None:
        raise NotFoundError("Không tìm thấy đề thi.")
    try:
        await db.delete(exam)
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError("Không thể xóa đề thi đang nằm trong một tuyển tập.") from exc

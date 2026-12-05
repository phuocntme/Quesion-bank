"""DOCX 2-stream import endpoints & Staging Review approval workflow."""

from __future__ import annotations

import copy
import uuid
from typing import Any, Literal

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DEFAULT_OWNER_ID, get_app_settings, get_db, get_storage
from app.api.routers.questions import _make_snapshot, _replace_links
from app.api.routers.tags import slugify_tag
from app.core.config import Settings
from app.core.storage import StorageBackend
from app.core.tasks import enqueue_docx_import
from app.models.blueprint import ExamBlueprint
from app.models.import_job import ImportItem, ImportJob
from app.models.job_record import JobRecord
from app.models.question import Question, QuestionVersion
from app.models.tag import Tag
from app.schemas.blocks import extract_search_text
from app.schemas.imports import (
    ApproveCleanResult,
    ImportItemOut,
    ImportItemUpdate,
    ImportJobOut,
)
from app.schemas.payloads import validate_payload_for_type
from app.schemas.questions import QuestionOut
from app.services.ingestion.qa_validator import DEFAULT_CV_7991_PROFILE, validate_question_draft

router = APIRouter(prefix="/api/imports", tags=["imports"])

MAX_DOCX_BYTES = 50 * 1024 * 1024  # 50 MB matching Nginx client_max_body_size
_PERSISTENT_WARNING_CODES = frozenset(
    {
        "LEGACY_OLE_EQUATION",
        "OMML_UNSUPPORTED_TAG",
        "UNSAFE_SVG_SKIPPED",
    }
)


def _has_substantive_blocks(blocks: list[dict[str, Any]]) -> bool:
    for b in blocks:
        btype = b.get("type")
        if btype == "rich_text" and str(b.get("text", "")).strip():
            return True
        if btype == "figure_ref" and (b.get("asset_id") or b.get("asset_sha256") or b.get("url")):
            return True
        if btype == "grouped_stats_table" and (b.get("groups") or b.get("series")):
            return True
        if btype == "generic_table" and (b.get("headers") or b.get("rows")):
            return True
    return False


async def _sync_approved_count(db: AsyncSession, job: ImportJob) -> None:
    res = await db.execute(
        select(func.count(ImportItem.id)).where(
            ImportItem.import_job_id == job.id,
            ImportItem.status == "approved",
        )
    )
    job.approved_items = int(res.scalar_one())


def _validate_docx_bytes(file: UploadFile, raw: bytes) -> None:
    name = (file.filename or "").lower()
    if not name.endswith(".docx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tệp '{file.filename}' phải có định dạng .docx.",
        )
    if not raw or len(raw) > MAX_DOCX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tệp .docx rỗng hoặc vượt quá giới hạn 50MB.",
        )


@router.post("/docx", response_model=ImportJobOut, status_code=status.HTTP_202_ACCEPTED)
async def start_docx_import(
    request: Request,
    mode: Literal["combined", "split_pair"] = Form(...),
    validation_profile_code: str = Form(default="cv_7991_thpt"),
    exam_file: UploadFile = File(...),
    solution_file: UploadFile | None = File(default=None),
    db: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> ImportJob:
    exam_bytes = await exam_file.read()
    _validate_docx_bytes(exam_file, exam_bytes)

    sol_key: str | None = None
    sol_name: str | None = None
    if mode == "split_pair":
        if solution_file is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Chế độ 2 file riêng biệt yêu cầu tệp Đáp án/Lời giải.",
            )
        sol_bytes = await solution_file.read()
        _validate_docx_bytes(solution_file, sol_bytes)
        stored_sol = storage.put_bytes(
            sol_bytes,
            "docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        sol_key = stored_sol.key
        sol_name = solution_file.filename

    stored_exam = storage.put_bytes(
        exam_bytes,
        "docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )

    job_record = JobRecord(
        id=uuid.uuid4(),
        job_type="docx_import",
        status="queued",
        progress_pct=0,
        stage_message="Đã tiếp nhận tệp, đang chờ worker xử lý...",
    )
    import_job = ImportJob(
        id=uuid.uuid4(),
        job_record_id=job_record.id,
        mode=mode,
        validation_profile_code=validation_profile_code,
        exam_filename=exam_file.filename or "exam.docx",
        exam_file_key=stored_exam.key,
        solution_filename=sol_name,
        solution_file_key=sol_key,
        status="queued",
        owner_id=DEFAULT_OWNER_ID,
    )
    db.add(job_record)
    await db.flush()
    db.add(import_job)
    await db.commit()
    await db.refresh(import_job)

    await enqueue_docx_import(
        import_job.id,
        job_record.id,
        settings=settings,
        session_factory=request.app.state.sessionmaker,
        storage=storage,
    )
    return import_job


@router.get("", response_model=list[ImportJobOut])
async def list_import_jobs(db: AsyncSession = Depends(get_db)) -> list[ImportJob]:
    res = await db.execute(select(ImportJob).order_by(ImportJob.created_at.desc()).limit(50))
    return list(res.scalars().all())


@router.get("/{job_id}", response_model=ImportJobOut)
async def get_import_job(job_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> ImportJob:
    job = await db.get(ImportJob, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy phiên import."
        )
    return job


@router.get("/{job_id}/items", response_model=list[ImportItemOut])
async def list_import_items(
    job_id: uuid.UUID,
    status_filter: str | None = Query(default=None, alias="status"),
    match_status: str | None = Query(default=None),
    has_warnings: bool | None = Query(default=None),
    question_type: str | None = Query(default=None),
    exam_index: int | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> list[ImportItem]:
    job = await db.get(ImportJob, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy phiên import."
        )

    stmt = select(ImportItem).where(ImportItem.import_job_id == job_id)
    if status_filter:
        stmt = stmt.where(ImportItem.status == status_filter)
    if match_status:
        stmt = stmt.where(ImportItem.match_status == match_status)
    if question_type:
        stmt = stmt.where(ImportItem.question_type == question_type)
    if exam_index is not None:
        stmt = stmt.where(ImportItem.exam_index == exam_index)

    res = await db.execute(stmt.order_by(ImportItem.item_index.asc()))
    items = list(res.scalars().all())
    if has_warnings is True:
        items = [it for it in items if len(it.warnings_json) > 0]
    elif has_warnings is False:
        items = [it for it in items if len(it.warnings_json) == 0]
    return items


@router.patch("/{job_id}/items/{item_id}", response_model=ImportItemOut)
async def update_import_item(
    job_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: ImportItemUpdate,
    db: AsyncSession = Depends(get_db),
) -> ImportItem:
    job = await db.get(ImportJob, job_id)
    item = await db.get(ImportItem, item_id)
    if job is None or item is None or item.import_job_id != job_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy câu hỏi staging."
        )
    if item.status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Câu hỏi đã được duyệt vào kho, hãy chỉnh sửa trong Kho câu hỏi.",
        )

    target_qtype = (
        payload.question_type if payload.question_type is not None else item.question_type
    )
    validated_payload: dict[str, Any] | None = None
    if payload.payload_json is not None:
        try:
            validated_payload = validate_payload_for_type(target_qtype, payload.payload_json)
        except (ValidationError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    if payload.question_type is not None:
        item.question_type = payload.question_type
    if payload.cognitive_level is not None:
        item.cognitive_level = payload.cognitive_level
    if payload.stem_blocks is not None:
        item.stem_blocks = [b.model_dump() for b in payload.stem_blocks]
    if validated_payload is not None:
        item.payload_json = validated_payload
    if payload.solution_blocks is not None:
        item.solution_blocks = [b.model_dump() for b in payload.solution_blocks]
    if payload.source_label is not None:
        item.source_label = payload.source_label
    if payload.taxonomy_node_ids is not None:
        item.taxonomy_node_ids = [str(x) for x in payload.taxonomy_node_ids]
    if payload.tag_names is not None:
        item.tag_names = payload.tag_names

    dismissed_set = set(payload.dismiss_warning_codes or [])
    preserved = [
        dict(w)
        for w in item.warnings_json
        if w.get("code") in _PERSISTENT_WARNING_CODES and w.get("code") not in dismissed_set
    ]

    bp_res = await db.execute(
        select(ExamBlueprint).where(ExamBlueprint.code == job.validation_profile_code)
    )
    bp = bp_res.scalar_one_or_none()
    profile = bp.validation_profile_json if bp else DEFAULT_CV_7991_PROFILE

    if item.match_status == "orphan_solution" and not _has_substantive_blocks(item.stem_blocks):
        orphan_warnings = [
            dict(w) for w in item.warnings_json if w.get("code") == "ORPHAN_SOLUTION"
        ]
        if not orphan_warnings:
            orphan_warnings = [
                {
                    "code": "ORPHAN_SOLUTION",
                    "severity": "warning",
                    "message": "Lời giải chưa có đề bài tương ứng.",
                }
            ]
        combined: list[dict[str, Any]] = []
        seen_codes: set[str] = set()
        for w in orphan_warnings + preserved:
            code = str(w.get("code", ""))
            if code not in seen_codes:
                seen_codes.add(code)
                combined.append(w)
        item.warnings_json = combined
        item.match_status = "orphan_solution"
    else:
        if item.match_status == "answer_conflict":
            clear_conflict = (
                payload.payload_json is not None
                or payload.solution_blocks is not None
                or "ANSWER_MISMATCH" in dismissed_set
            )
            effective_match_status = "matched" if clear_conflict else "answer_conflict"
        else:
            effective_match_status = "matched"

        validated_warnings = validate_question_draft(
            question_type=item.question_type,
            stem_blocks=item.stem_blocks,
            payload_json=item.payload_json,
            solution_blocks=item.solution_blocks,
            match_status=effective_match_status,
            profile=profile,
        )
        combined = list(validated_warnings)
        seen_codes = {str(w.get("code", "")) for w in combined}
        for w in preserved:
            code = str(w.get("code", ""))
            if code not in seen_codes:
                seen_codes.add(code)
                combined.append(w)
        item.warnings_json = combined

        if effective_match_status == "answer_conflict":
            item.match_status = "answer_conflict"
        else:
            codes = {str(w.get("code", "")) for w in combined}
            if "MISSING_ANSWER" in codes:
                item.match_status = "missing_answer"
            elif "MISSING_SOLUTION" in codes:
                item.match_status = "missing_solution"
            else:
                item.match_status = "matched"

    await db.flush()

    all_items_res = await db.execute(select(ImportItem).where(ImportItem.import_job_id == job_id))
    all_items = list(all_items_res.scalars().all())
    job.clean_items = sum(1 for it in all_items if not it.warnings_json)
    job.warning_items = sum(1 for it in all_items if it.warnings_json)
    job.approved_items = sum(1 for it in all_items if it.status == "approved")

    await db.commit()
    await db.refresh(item)
    return item


async def _ensure_tag_ids(db: AsyncSession, tag_names: list[str]) -> list[uuid.UUID]:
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


async def _approve_single_item(
    db: AsyncSession,
    job: ImportJob,
    item: ImportItem,
) -> Question:
    stem = copy.deepcopy(item.stem_blocks)
    payload = copy.deepcopy(item.payload_json)
    sol = copy.deepcopy(item.solution_blocks)
    search_text = extract_search_text(stem, payload, sol)

    q_obj = Question(
        id=uuid.uuid4(),
        question_type=item.question_type,
        cognitive_level=item.cognitive_level,
        status="draft",  # Per GEMINI.md Rule 6: imported questions start as draft
        stem_blocks=stem,
        payload_json=payload,
        solution_blocks=sol,
        source_label=item.source_label,
        ai_generated=False,
        owner_id=job.owner_id,
        search_text=search_text,
    )
    db.add(q_obj)
    await db.flush()

    tax_ids: list[uuid.UUID] = []
    for raw_tid in item.taxonomy_node_ids:
        try:
            tax_ids.append(uuid.UUID(str(raw_tid)))
        except ValueError:
            pass
    tag_ids = await _ensure_tag_ids(db, [str(t) for t in item.tag_names])
    await _replace_links(db, q_obj.id, tax_ids, tag_ids)

    db.add(
        QuestionVersion(
            question_id=q_obj.id,
            version_number=1,
            snapshot_json=_make_snapshot(q_obj, tax_ids, tag_ids),
            change_note=f"Duyệt nhập từ {job.exam_filename}",
            created_by=job.owner_id,
        )
    )

    item.status = "approved"
    item.approved_question_id = q_obj.id
    return q_obj


@router.post("/{job_id}/items/{item_id}/approve", response_model=QuestionOut)
async def approve_import_item(
    job_id: uuid.UUID,
    item_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> QuestionOut:
    job = await db.get(ImportJob, job_id)
    item = await db.get(ImportItem, item_id)
    if job is None or item is None or item.import_job_id != job_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy câu hỏi staging."
        )
    if item.status == "rejected":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Câu hỏi đã bị từ chối; không thể duyệt trực tiếp.",
        )
    if item.status == "approved" and item.approved_question_id is not None:
        existing = await db.get(Question, item.approved_question_id)
        if existing is not None:
            from app.api.routers.questions import _hydrate_questions

            return (await _hydrate_questions(db, [existing], job.validation_profile_code))[0]

    q_obj = await _approve_single_item(db, job, item)
    await db.flush()
    await _sync_approved_count(db, job)
    await db.commit()
    await db.refresh(q_obj)

    from app.api.routers.questions import _hydrate_questions

    return (await _hydrate_questions(db, [q_obj], job.validation_profile_code))[0]


@router.post("/{job_id}/items/{item_id}/reject", response_model=ImportItemOut)
async def reject_import_item(
    job_id: uuid.UUID,
    item_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ImportItem:
    item = await db.get(ImportItem, item_id)
    if item is None or item.import_job_id != job_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy câu hỏi staging."
        )
    if item.status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Câu hỏi đã được duyệt vào kho; không thể từ chối.",
        )
    if item.status == "rejected":
        return item
    item.status = "rejected"
    await db.commit()
    await db.refresh(item)
    return item


@router.post("/{job_id}/approve-clean", response_model=ApproveCleanResult)
async def approve_clean_items(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ApproveCleanResult:
    job = await db.get(ImportJob, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy phiên import."
        )

    res = await db.execute(
        select(ImportItem)
        .where(ImportItem.import_job_id == job_id, ImportItem.status == "pending")
        .order_by(ImportItem.item_index.asc())
    )
    pending_items = list(res.scalars().all())
    created_ids: list[uuid.UUID] = []
    skipped = 0

    for item in pending_items:
        if item.warnings_json or item.match_status == "orphan_solution":
            skipped += 1
            continue
        q_obj = await _approve_single_item(db, job, item)
        created_ids.append(q_obj.id)

    await db.flush()
    await _sync_approved_count(db, job)
    await db.commit()
    return ApproveCleanResult(
        approved_count=len(created_ids),
        skipped_count=skipped,
        created_question_ids=created_ids,
    )

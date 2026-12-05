"""Background worker task implementation for PDF/TEX/DOCX/XLSX/CSV exports."""

from __future__ import annotations

import asyncio
import logging
import re
import unicodedata
import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.storage import LocalVolumeStorage, StorageBackend
from app.db.session import get_sessionmaker
from app.models.asset import Asset
from app.models.blueprint import ExamBlueprint
from app.models.branding import BrandingProfile
from app.models.collection import ExamCollection, ExamCollectionItem
from app.models.exam import Exam, ExamItem, ExamSection
from app.models.export_job import ExportJob
from app.models.job_record import JobRecord
from app.models.question import Question
from app.services.export.docx_exporter import export_collection_docx, export_exam_docx
from app.services.export.latex_builder import (
    build_collection_latex,
    build_exam_latex,
    build_tex_zip_bytes,
)
from app.services.export.models import (
    ExportAssetData,
    ExportBranding,
    ExportCollectionData,
    ExportExam,
    ExportQuestion,
    ExportSection,
)
from app.services.export.spreadsheet_exporter import export_exams_csv, export_exams_xlsx
from app.services.export.toolchain import MAX_LOG_BYTES, ToolchainRunner
from app.services.export.xelatex_runner import compile_latex_to_pdf

logger = logging.getLogger(__name__)

_NON_ASCII_SLUG_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def _truncate_log(text: str | None, max_bytes: int = MAX_LOG_BYTES) -> str | None:
    if text is None:
        return None
    raw = text.encode("utf-8", errors="replace")
    if len(raw) <= max_bytes:
        return text
    marker = b"\n...[truncated]...\n"
    keep = max(0, max_bytes - len(marker))
    tail = raw[-keep:].decode("utf-8", errors="ignore") if keep else ""
    return marker.decode("utf-8") + tail


def _safe_filename(raw_title: str, ext: str, *, mode: str = "full_solution") -> str:
    replaced = raw_title.replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", replaced)
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii")
    slug = _NON_ASCII_SLUG_RE.sub("-", ascii_only).strip("-_").lower()
    if not slug:
        slug = "export"
    slug = slug[:64].rstrip("-_") or "export"
    clean_ext = ext.lstrip(".").lower()
    return f"{slug}_{mode}.{clean_ext}"


def _collect_asset_refs_from_blocks(
    blocks: list[dict[str, Any]],
    asset_ids: set[uuid.UUID],
    asset_shas: set[str],
) -> None:
    for block in blocks:
        if block.get("type") != "figure_ref":
            continue
        raw_id = block.get("asset_id")
        if raw_id:
            try:
                asset_ids.add(uuid.UUID(str(raw_id)))
            except ValueError:
                pass
        sha = block.get("asset_sha256")
        if isinstance(sha, str) and sha.strip():
            asset_shas.add(sha.strip())


def _collect_question_asset_refs(
    q: Question,
    asset_ids: set[uuid.UUID],
    asset_shas: set[str],
) -> None:
    _collect_asset_refs_from_blocks(q.stem_blocks or [], asset_ids, asset_shas)
    _collect_asset_refs_from_blocks(q.solution_blocks or [], asset_ids, asset_shas)
    payload = q.payload_json or {}
    for opt in payload.get("options") or []:
        if isinstance(opt, dict):
            _collect_asset_refs_from_blocks(opt.get("blocks") or [], asset_ids, asset_shas)
    for stmt in payload.get("statements") or []:
        if isinstance(stmt, dict):
            _collect_asset_refs_from_blocks(stmt.get("blocks") or [], asset_ids, asset_shas)
            _collect_asset_refs_from_blocks(
                stmt.get("explanation_blocks") or [],
                asset_ids,
                asset_shas,
            )
    for sub in payload.get("sub_questions") or []:
        if isinstance(sub, dict):
            _collect_asset_refs_from_blocks(sub.get("prompt_blocks") or [], asset_ids, asset_shas)
            _collect_asset_refs_from_blocks(
                sub.get("solution_blocks") or [],
                asset_ids,
                asset_shas,
            )


async def _resolve_export_branding(
    session: AsyncSession,
    options_json: dict[str, Any],
    target_branding_id: uuid.UUID | None,
) -> tuple[ExportBranding, set[uuid.UUID]]:
    bp: BrandingProfile | None = None
    raw_opt_id = options_json.get("branding_profile_id")
    if raw_opt_id:
        try:
            bp = await session.get(BrandingProfile, uuid.UUID(str(raw_opt_id)))
        except ValueError:
            bp = None

    if bp is None and target_branding_id is not None:
        bp = await session.get(BrandingProfile, target_branding_id)

    if bp is None:
        res = await session.execute(
            select(BrandingProfile).where(BrandingProfile.is_default.is_(True)).limit(1)
        )
        bp = res.scalar_one_or_none()

    if bp is None:
        return ExportBranding(name="Mặc định"), set()

    extra_asset_ids: set[uuid.UUID] = set()
    if bp.logo_asset_id is not None:
        extra_asset_ids.add(bp.logo_asset_id)
    if bp.watermark_logo_asset_id is not None:
        extra_asset_ids.add(bp.watermark_logo_asset_id)

    branding = ExportBranding(
        name=bp.name,
        org_name=bp.org_name,
        author_name=bp.author_name,
        contact_info=bp.contact_info,
        website=bp.website,
        font_family=bp.font_family,
        primary_color_hex=bp.primary_color_hex,
        accent_color_hex=bp.accent_color_hex,
        logo_asset_id=str(bp.logo_asset_id) if bp.logo_asset_id else None,
        watermark_text=bp.watermark_text,
        watermark_logo_asset_id=(
            str(bp.watermark_logo_asset_id) if bp.watermark_logo_asset_id else None
        ),
        watermark_opacity=float(bp.watermark_opacity),
        header_template=bp.header_template,
        footer_template=bp.footer_template,
    )
    return branding, extra_asset_ids


async def _build_export_exam(
    session: AsyncSession,
    exam_orm: Exam,
    *,
    title_override: str | None = None,
) -> tuple[ExportExam, set[uuid.UUID], set[str]]:
    sec_res = await session.execute(
        select(ExamSection)
        .where(ExamSection.exam_id == exam_orm.id)
        .order_by(ExamSection.order_index.asc())
    )
    sections_orm = list(sec_res.scalars().all())

    item_res = await session.execute(
        select(ExamItem).where(ExamItem.exam_id == exam_orm.id).order_by(ExamItem.order_index.asc())
    )
    items_orm = list(item_res.scalars().all())

    q_ids = {it.question_id for it in items_orm}
    q_map: dict[uuid.UUID, Question] = {}
    if q_ids:
        q_res = await session.execute(select(Question).where(Question.id.in_(q_ids)))
        q_map = {q.id: q for q in q_res.scalars().all()}

    items_by_sec: dict[uuid.UUID, list[ExamItem]] = {}
    for it in items_orm:
        items_by_sec.setdefault(it.section_id, []).append(it)

    scoring_policy: dict[str, Any] | None = None
    sa_max_cells = 4
    if exam_orm.blueprint_id is not None:
        bp = await session.get(ExamBlueprint, exam_orm.blueprint_id)
        if bp is not None:
            scoring_policy = bp.scoring_policy_json
            val_prof = bp.validation_profile_json or {}
            if val_prof.get("short_answer_max_cells") is not None:
                sa_max_cells = int(val_prof["short_answer_max_cells"])

    asset_ids: set[uuid.UUID] = set()
    asset_shas: set[str] = set()
    export_sections: list[ExportSection] = []

    for sec in sections_orm:
        sec_items = items_by_sec.get(sec.id, [])
        export_questions: list[ExportQuestion] = []
        for idx, item in enumerate(sec_items, start=1):
            q = q_map.get(item.question_id)
            if q is None:
                continue
            _collect_question_asset_refs(q, asset_ids, asset_shas)
            pts = item.points_override if item.points_override is not None else q.default_points
            export_questions.append(
                ExportQuestion(
                    id=str(q.id),
                    number=idx,
                    question_type=q.question_type,
                    stem_blocks=list(q.stem_blocks or []),
                    payload_json=dict(q.payload_json or {}),
                    solution_blocks=list(q.solution_blocks or []),
                    points=pts,
                    source_label=q.source_label,
                    code=q.code,
                )
            )
        export_sections.append(
            ExportSection(
                part_label=sec.part_label,
                title=sec.title,
                question_type=sec.question_type,
                instructions=sec.instructions,
                target_points=sec.target_points,
                questions=export_questions,
            )
        )

    export_exam = ExportExam(
        id=str(exam_orm.id),
        title=(title_override or exam_orm.title).strip() or exam_orm.title,
        code=exam_orm.code,
        school_year=exam_orm.school_year,
        subject_label=exam_orm.subject_label,
        grade_label=exam_orm.grade_label,
        duration_minutes=exam_orm.duration_minutes,
        total_points=exam_orm.total_points,
        short_answer_max_cells=sa_max_cells,
        sections=export_sections,
        scoring_policy_json=scoring_policy,
    )
    return export_exam, asset_ids, asset_shas


def _safe_read_storage(store: StorageBackend, key: str | None) -> bytes | None:
    if not key:
        return None
    try:
        return store.get_bytes(key)
    except (FileNotFoundError, ValueError):
        return None


async def _load_assets_map(
    session: AsyncSession,
    store: StorageBackend,
    asset_ids: set[uuid.UUID],
    asset_shas: set[str],
) -> dict[str, ExportAssetData]:
    if not asset_ids and not asset_shas:
        return {}

    filters = []
    if asset_ids:
        filters.append(Asset.id.in_(asset_ids))
    if asset_shas:
        filters.append(Asset.sha256.in_(asset_shas))

    res = await session.execute(select(Asset).where(or_(*filters)))
    assets_orm = list(res.scalars().all())

    assets_map: dict[str, ExportAssetData] = {}
    for asset in assets_orm:
        file_bytes = _safe_read_storage(store, asset.file_path)
        if asset.rendered_svg_path and asset.rendered_svg_path == asset.file_path:
            rendered_svg_bytes = file_bytes
        else:
            rendered_svg_bytes = _safe_read_storage(store, asset.rendered_svg_path)
        if rendered_svg_bytes is None and asset.kind == "svg" and asset.source_code:
            rendered_svg_bytes = asset.source_code.encode("utf-8")

        if asset.file_path and "." in asset.file_path:
            ext = asset.file_path.rsplit(".", 1)[-1].lower()
        elif asset.kind != "image":
            ext = "svg"
        else:
            ext = "png"

        data = ExportAssetData(
            id=str(asset.id),
            kind=asset.kind,
            spec_json=asset.spec_json,
            source_code=asset.source_code,
            file_bytes=file_bytes,
            ext=ext,
            mime_type=asset.mime_type,
            rendered_svg_bytes=rendered_svg_bytes,
            sha256=asset.sha256,
            width_cm=asset.width_cm,
            caption=asset.caption,
        )
        assets_map[str(asset.id)] = data
        if asset.sha256:
            assets_map[asset.sha256] = data

    return assets_map


async def _update_job(
    session: AsyncSession,
    job_record: JobRecord,
    export_job: ExportJob,
    *,
    status: str,
    progress_pct: int,
    stage_message: str,
    result_json: dict[str, Any] | None = None,
    error_message: str | None = None,
) -> None:
    job_record.status = status
    job_record.progress_pct = progress_pct
    job_record.stage_message = stage_message
    if result_json is not None:
        job_record.result_json = result_json
    if error_message is not None:
        job_record.error_message = error_message
    if status in ("running", "completed", "failed"):
        export_job.status = status
    await session.commit()


async def run_export_job(
    export_job_id: uuid.UUID,
    job_record_id: uuid.UUID,
    *,
    session_factory: Callable[[], AsyncSession] | None = None,
    storage: StorageBackend | None = None,
    settings: Settings | None = None,
) -> None:
    """Execute an ExportJob end-to-end, updating job_records progress for SSE clients."""
    cfg = settings or get_settings()
    make_session = session_factory or get_sessionmaker()
    store = storage or LocalVolumeStorage(cfg.media_root)

    captured_log: str | None = None

    async with make_session() as session:
        export_job = await session.get(ExportJob, export_job_id)
        job_record = await session.get(JobRecord, job_record_id)
        if export_job is None or job_record is None:
            return

        try:
            await _update_job(
                session,
                job_record,
                export_job,
                status="running",
                progress_pct=10,
                stage_message="Đang nạp dữ liệu đề thi và hồ sơ thương hiệu...",
            )

            options = dict(export_job.options_json or {})
            bw_mode = bool(options.get("bw_mode", False))
            csv_preset = str(options.get("csv_preset") or "general")
            mode = export_job.mode
            fmt = export_job.format

            asset_ids: set[uuid.UUID] = set()
            asset_shas: set[str] = set()
            export_exam: ExportExam | None = None
            export_collection: ExportCollectionData | None = None
            target_branding_id: uuid.UUID | None = None
            base_title = "export"

            if export_job.target_type == "exam":
                exam_orm = await session.get(Exam, export_job.target_id)
                if exam_orm is None:
                    raise ValueError("Không tìm thấy đề thi cần xuất.")
                target_branding_id = exam_orm.branding_profile_id
                base_title = exam_orm.code or exam_orm.title
                export_exam, ex_ids, ex_shas = await _build_export_exam(session, exam_orm)
                asset_ids |= ex_ids
                asset_shas |= ex_shas
                exams_list = [export_exam]
            elif export_job.target_type == "collection":
                col_orm = await session.get(ExamCollection, export_job.target_id)
                if col_orm is None:
                    raise ValueError("Không tìm thấy tuyển tập cần xuất.")
                target_branding_id = col_orm.branding_profile_id
                base_title = col_orm.title

                ci_res = await session.execute(
                    select(ExamCollectionItem)
                    .where(ExamCollectionItem.collection_id == col_orm.id)
                    .order_by(ExamCollectionItem.order_index.asc())
                )
                col_items = list(ci_res.scalars().all())
                exam_ids = [ci.exam_id for ci in col_items]
                exams_map: dict[uuid.UUID, Exam] = {}
                if exam_ids:
                    ex_res = await session.execute(select(Exam).where(Exam.id.in_(exam_ids)))
                    exams_map = {e.id: e for e in ex_res.scalars().all()}

                exams_list = []
                for ci in col_items:
                    ex_orm = exams_map.get(ci.exam_id)
                    if ex_orm is None:
                        continue
                    ex_data, ex_ids, ex_shas = await _build_export_exam(
                        session,
                        ex_orm,
                        title_override=ci.display_title_override,
                    )
                    asset_ids |= ex_ids
                    asset_shas |= ex_shas
                    exams_list.append(ex_data)

                export_collection = ExportCollectionData(
                    id=str(col_orm.id),
                    title=col_orm.title,
                    subtitle=col_orm.subtitle,
                    school_year=col_orm.school_year,
                    cover_config_json=dict(col_orm.cover_config_json or {}),
                    foreword_markdown=col_orm.foreword_markdown,
                    include_toc=col_orm.include_toc,
                    solution_layout=col_orm.solution_layout,
                    exams=exams_list,
                )
            else:
                raise ValueError(f"target_type không hợp lệ: {export_job.target_type}")

            export_branding, branding_asset_ids = await _resolve_export_branding(
                session, options, target_branding_id
            )
            asset_ids |= branding_asset_ids

            await _update_job(
                session,
                job_record,
                export_job,
                status="running",
                progress_pct=35,
                stage_message="Đang tải hình ảnh và tài nguyên vector...",
            )

            assets_map = await _load_assets_map(session, store, asset_ids, asset_shas)

            await _update_job(
                session,
                job_record,
                export_job,
                status="running",
                progress_pct=70,
                stage_message="Đang dựng tài liệu và biên dịch...",
            )

            runner = ToolchainRunner(cfg)
            out_bytes: bytes
            ext: str
            mime: str

            if fmt == "pdf":
                if export_collection is not None:
                    tex_source, asset_files = build_collection_latex(
                        export_collection,
                        export_branding,
                        assets_map,
                        mode=mode,
                        bw_mode=bw_mode,
                    )
                else:
                    assert export_exam is not None
                    tex_source, asset_files = build_exam_latex(
                        export_exam,
                        export_branding,
                        assets_map,
                        mode=mode,
                        bw_mode=bw_mode,
                    )
                pdf_res = await compile_latex_to_pdf(
                    tex_source,
                    asset_files,
                    runner,
                    two_pass=True,
                )
                captured_log = _truncate_log(pdf_res.log)
                export_job.log_text = captured_log
                if not pdf_res.ok or pdf_res.pdf_bytes is None:
                    raise RuntimeError(pdf_res.error or "Biên dịch XeLaTeX thất bại.")
                out_bytes = pdf_res.pdf_bytes
                ext = "pdf"
                mime = "application/pdf"

            elif fmt == "tex_zip":
                if export_collection is not None:
                    tex_source, asset_files = build_collection_latex(
                        export_collection,
                        export_branding,
                        assets_map,
                        mode=mode,
                        bw_mode=bw_mode,
                    )
                else:
                    assert export_exam is not None
                    tex_source, asset_files = build_exam_latex(
                        export_exam,
                        export_branding,
                        assets_map,
                        mode=mode,
                        bw_mode=bw_mode,
                    )
                out_bytes = await asyncio.to_thread(
                    build_tex_zip_bytes,
                    tex_source,
                    asset_files,
                    title=base_title,
                )
                ext = "zip"
                mime = "application/zip"

            elif fmt == "docx":
                if export_collection is not None:
                    out_bytes = await export_collection_docx(
                        export_collection,
                        export_branding,
                        assets_map,
                        runner=runner,
                        mode=mode,
                        bw_mode=bw_mode,
                    )
                else:
                    assert export_exam is not None
                    out_bytes = await export_exam_docx(
                        export_exam,
                        export_branding,
                        assets_map,
                        runner=runner,
                        mode=mode,
                        bw_mode=bw_mode,
                    )
                ext = "docx"
                mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

            elif fmt == "xlsx":
                out_bytes = await asyncio.to_thread(
                    export_exams_xlsx,
                    exams_list,
                    preset=csv_preset,
                    primary_color_hex=export_branding.primary_color_hex,
                )
                ext = "xlsx"
                mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

            elif fmt == "csv":
                out_bytes = await asyncio.to_thread(
                    export_exams_csv,
                    exams_list,
                    preset=csv_preset,
                )
                ext = "csv"
                mime = "text/csv; charset=utf-8"

            else:
                raise ValueError(f"Định dạng xuất '{fmt}' không được hỗ trợ.")

            await _update_job(
                session,
                job_record,
                export_job,
                status="running",
                progress_pct=90,
                stage_message="Đang lưu tệp xuất bản...",
            )

            stored = store.put_bytes(out_bytes, ext, mime)
            filename = _safe_filename(base_title, ext, mode=mode)
            export_job.output_filename = filename
            export_job.output_file_key = stored.key
            export_job.output_mime_type = mime
            export_job.output_byte_size = stored.byte_size
            export_job.error_message = None

            await _update_job(
                session,
                job_record,
                export_job,
                status="completed",
                progress_pct=100,
                stage_message="Hoàn tất xuất tệp.",
                result_json={
                    "export_job_id": str(export_job.id),
                    "output_filename": filename,
                    "output_byte_size": stored.byte_size,
                },
            )

        except Exception as exc:
            await session.rollback()
            export_job = await session.get(ExportJob, export_job_id)
            job_record = await session.get(JobRecord, job_record_id)
            if export_job is not None:
                export_job.status = "failed"
                export_job.error_message = str(exc)
                if captured_log is not None:
                    export_job.log_text = captured_log
            if job_record is not None:
                job_record.status = "failed"
                job_record.progress_pct = 100
                job_record.stage_message = "Xuất tệp thất bại."
                job_record.error_message = str(exc)
            await session.commit()
            raise


async def process_export_task(
    ctx: dict[str, Any],
    export_job_id_str: str,
    job_record_id_str: str,
) -> None:
    """ARQ worker entrypoint for export jobs."""
    await run_export_job(
        uuid.UUID(export_job_id_str),
        uuid.UUID(job_record_id_str),
    )

"""DOCX import background pipeline runner (used by both ARQ worker and inline mode)."""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.storage import LocalVolumeStorage, StorageBackend
from app.db.session import get_sessionmaker
from app.models.asset import Asset
from app.models.blueprint import ExamBlueprint
from app.models.import_job import ImportItem, ImportJob
from app.models.job_record import JobRecord
from app.services.assets.media_service import upsert_image_or_svg_bytes
from app.services.common.blocks import (
    question_references_shas,
    rewrite_blocks_assets,
    rewrite_payload_assets,
)
from app.services.dedup.service import build_import_duplicate_map
from app.services.ingestion.matcher import (
    ParsedImportResult,
    parse_docx_combined,
    parse_docx_split_pair,
)
from app.services.jobs.service import update_job_record

logger = logging.getLogger(__name__)


async def run_docx_import_job(
    import_job_id: uuid.UUID,
    job_record_id: uuid.UUID,
    *,
    session_factory: Callable[[], AsyncSession] | None = None,
    storage: StorageBackend | None = None,
    settings: Settings | None = None,
) -> None:
    """Execute DOCX import end-to-end, updating job_records progress for SSE clients."""
    cfg = settings or get_settings()
    make_session = session_factory or get_sessionmaker()
    store = storage or LocalVolumeStorage(cfg.media_root)

    async with make_session() as session:
        import_job = await session.get(ImportJob, import_job_id)
        job_record = await session.get(JobRecord, job_record_id)
        if import_job is None or job_record is None:
            return

        try:
            import_job.status = "processing"
            await update_job_record(
                session,
                job_record,
                status="running",
                progress_pct=10,
                stage_message="Đang đọc tệp DOCX và kiểm tra hồ sơ kiểm định...",
            )

            bp_res = await session.execute(
                select(ExamBlueprint).where(
                    ExamBlueprint.code == import_job.validation_profile_code
                )
            )
            blueprint = bp_res.scalar_one_or_none()
            profile = blueprint.validation_profile_json if blueprint else None
            scoring_policy = blueprint.scoring_policy_json if blueprint else None

            exam_bytes = store.get_bytes(import_job.exam_file_key)
            sol_bytes = (
                store.get_bytes(import_job.solution_file_key)
                if import_job.solution_file_key
                else None
            )

            await update_job_record(
                session,
                job_record,
                status="running",
                progress_pct=40,
                stage_message="Đang phân tách câu hỏi, chuyển đổi OMML -> LaTeX và đối chiếu...",
            )

            if import_job.mode == "split_pair" and sol_bytes is not None:
                parsed: ParsedImportResult = await asyncio.to_thread(
                    parse_docx_split_pair,
                    exam_bytes,
                    sol_bytes,
                    profile,
                    scoring_policy,
                )
            else:
                parsed = await asyncio.to_thread(
                    parse_docx_combined,
                    exam_bytes,
                    profile,
                    scoring_policy,
                )

            await update_job_record(
                session,
                job_record,
                status="running",
                progress_pct=70,
                stage_message=(
                    f"Đang lưu {len(parsed.images)} ảnh khử trùng lặp và "
                    f"{len(parsed.items)} câu hỏi vào hàng đợi duyệt..."
                ),
            )

            asset_map: dict[str, Asset] = {}
            skipped_svg_shas: set[str] = set()
            for sha, img in parsed.images.items():
                asset = await upsert_image_or_svg_bytes(
                    session,
                    store,
                    raw=img.data,
                    ext=img.ext,
                    mime_type=img.mime_type,
                    width_px=img.width_px,
                    height_px=img.height_px,
                    commit=False,
                    raise_on_unsafe_svg=False,
                )
                if asset is None:
                    skipped_svg_shas.add(sha)
                else:
                    asset_map[sha] = asset

            dup_map = await build_import_duplicate_map(session, parsed.items)
            clean_count = 0
            warn_count = 0
            for draft in parsed.items:
                warnings = list(draft.warnings_json)
                if skipped_svg_shas and question_references_shas(draft, skipped_svg_shas):
                    warnings.append(
                        {
                            "code": "UNSAFE_SVG_SKIPPED",
                            "severity": "warning",
                            "message": (
                                "Phát hiện tệp SVG nhúng không hợp lệ/không an toàn "
                                "trong DOCX và đã bỏ qua."
                            ),
                        }
                    )
                if warnings:
                    warn_count += 1
                else:
                    clean_count += 1
                item = ImportItem(
                    import_job_id=import_job.id,
                    item_index=draft.item_index,
                    exam_index=draft.exam_index,
                    part_label=draft.part_label,
                    question_number=draft.question_number,
                    question_type=draft.question_type,
                    cognitive_level=draft.cognitive_level,
                    stem_blocks=rewrite_blocks_assets(draft.stem_blocks, asset_map),
                    payload_json=rewrite_payload_assets(draft.payload_json, asset_map),
                    solution_blocks=rewrite_blocks_assets(draft.solution_blocks, asset_map),
                    source_label=draft.source_label,
                    match_status=draft.match_status,
                    warnings_json=warnings,
                    duplicate_candidates_json=dup_map.get(draft.item_index, []),
                    taxonomy_node_ids=[],
                    tag_names=[],
                    status="pending",
                )
                session.add(item)

            import_job.status = "ready_for_review"
            import_job.total_items = len(parsed.items)
            import_job.clean_items = clean_count
            import_job.warning_items = warn_count
            import_job.summary_json = parsed.summary

            await update_job_record(
                session,
                job_record,
                status="completed",
                progress_pct=100,
                stage_message="Hoàn tất tách câu hỏi và kiểm định QA.",
                result_json={
                    "import_job_id": str(import_job.id),
                    "total_items": len(parsed.items),
                    "clean_items": clean_count,
                    "warning_items": warn_count,
                    "unique_images": len(asset_map),
                },
            )
        except Exception as exc:
            await session.rollback()
            import_job = await session.get(ImportJob, import_job_id)
            job_record = await session.get(JobRecord, job_record_id)
            if import_job is not None:
                import_job.status = "failed"
                import_job.error_message = str(exc)
            if job_record is not None:
                job_record.status = "failed"
                job_record.progress_pct = 100
                job_record.stage_message = "Xử lý import thất bại."
                job_record.error_message = str(exc)
            await session.commit()
            raise

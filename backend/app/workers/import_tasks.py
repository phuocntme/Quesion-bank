"""Background worker task implementation for DOCX import (used by both ARQ and inline modes)."""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.storage import LocalVolumeStorage, StorageBackend, sanitize_svg
from app.db.session import get_sessionmaker
from app.models.asset import Asset
from app.models.blueprint import ExamBlueprint
from app.models.import_job import ImportItem, ImportJob
from app.models.job_record import JobRecord
from app.services.ingestion.docx_reader import ExtractedImage
from app.services.ingestion.matcher import (
    ParsedImportResult,
    ParsedQuestionDraft,
    parse_docx_combined,
    parse_docx_split_pair,
)

logger = logging.getLogger(__name__)


def _rewrite_blocks_assets(
    blocks: list[dict[str, Any]],
    asset_map: dict[str, Asset],
) -> list[dict[str, Any]]:
    updated: list[dict[str, Any]] = []
    for block in blocks:
        b = dict(block)
        if b.get("type") == "figure_ref":
            sha = b.get("asset_sha256")
            if sha and sha in asset_map:
                asset = asset_map[sha]
                b["asset_id"] = str(asset.id)
                if asset.file_path:
                    b["url"] = f"/media/{asset.file_path}"
        updated.append(b)
    return updated


def _rewrite_payload_assets(
    payload: dict[str, Any],
    asset_map: dict[str, Asset],
) -> dict[str, Any]:
    out = dict(payload)
    if "options" in out:
        out["options"] = [
            {**opt, "blocks": _rewrite_blocks_assets(opt.get("blocks", []), asset_map)}
            for opt in out["options"]
        ]
    if "statements" in out:
        out["statements"] = [
            {
                **stmt,
                "blocks": _rewrite_blocks_assets(stmt.get("blocks", []), asset_map),
                "explanation_blocks": _rewrite_blocks_assets(
                    stmt.get("explanation_blocks", []), asset_map
                ),
            }
            for stmt in out["statements"]
        ]
    if "sub_questions" in out:
        out["sub_questions"] = [
            {
                **sub,
                "prompt_blocks": _rewrite_blocks_assets(sub.get("prompt_blocks", []), asset_map),
                "solution_blocks": _rewrite_blocks_assets(
                    sub.get("solution_blocks", []), asset_map
                ),
            }
            for sub in out["sub_questions"]
        ]
    return out


def _blocks_reference_shas(blocks: list[dict[str, Any]], target_shas: set[str]) -> bool:
    for block in blocks:
        if block.get("type") == "figure_ref":
            sha = block.get("asset_sha256")
            if isinstance(sha, str) and sha in target_shas:
                return True
    return False


def _draft_references_shas(draft: ParsedQuestionDraft, target_shas: set[str]) -> bool:
    if _blocks_reference_shas(draft.stem_blocks, target_shas):
        return True
    if _blocks_reference_shas(draft.solution_blocks, target_shas):
        return True
    payload = draft.payload_json
    for opt in payload.get("options", []):
        if _blocks_reference_shas(opt.get("blocks", []), target_shas):
            return True
    for stmt in payload.get("statements", []):
        if _blocks_reference_shas(stmt.get("blocks", []), target_shas):
            return True
        if _blocks_reference_shas(stmt.get("explanation_blocks", []), target_shas):
            return True
    for sub in payload.get("sub_questions", []):
        if _blocks_reference_shas(sub.get("prompt_blocks", []), target_shas):
            return True
        if _blocks_reference_shas(sub.get("solution_blocks", []), target_shas):
            return True
    return False


async def _upsert_image_asset(
    session: AsyncSession,
    storage: StorageBackend,
    img: ExtractedImage,
) -> Asset | None:
    if img.ext.lower() == "svg" or img.mime_type == "image/svg+xml":
        try:
            cleaned = sanitize_svg(img.data)
        except ValueError as exc:
            logger.warning(
                "Skipped invalid/unsafe embedded SVG in DOCX (sha256=%s): %s",
                img.sha256,
                exc,
            )
            return None
        stored = storage.put_bytes(cleaned, "svg", "image/svg+xml")
        existing_res = await session.execute(
            select(Asset).where(Asset.kind == "svg", Asset.sha256 == stored.sha256).limit(1)
        )
        asset = existing_res.scalar_one_or_none()
        if asset is None:
            asset = Asset(
                id=uuid.uuid4(),
                kind="svg",
                source_code=cleaned.decode("utf-8"),
                file_path=stored.key,
                rendered_svg_path=stored.key,
                sha256=stored.sha256,
                mime_type="image/svg+xml",
                byte_size=stored.byte_size,
            )
            session.add(asset)
            await session.flush()
        return asset

    stored = storage.put_bytes(img.data, img.ext, img.mime_type)
    stmt = (
        pg_insert(Asset)
        .values(
            id=uuid.uuid4(),
            kind="image",
            file_path=stored.key,
            sha256=stored.sha256,
            mime_type=stored.mime_type,
            byte_size=stored.byte_size,
            width_px=img.width_px,
            height_px=img.height_px,
        )
        .on_conflict_do_nothing(
            index_elements=["sha256"],
            index_where=text("kind = 'image' AND sha256 IS NOT NULL"),
        )
    )
    await session.execute(stmt)
    result = await session.execute(
        select(Asset).where(Asset.kind == "image", Asset.sha256 == stored.sha256)
    )
    return result.scalar_one()


async def _update_job(
    session: AsyncSession,
    job_record: JobRecord,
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
    await session.commit()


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
            await _update_job(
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

            await _update_job(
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

            await _update_job(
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
                asset = await _upsert_image_asset(session, store, img)
                if asset is None:
                    skipped_svg_shas.add(sha)
                else:
                    asset_map[sha] = asset

            clean_count = 0
            warn_count = 0
            for draft in parsed.items:
                warnings = list(draft.warnings_json)
                if skipped_svg_shas and _draft_references_shas(draft, skipped_svg_shas):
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
                    stem_blocks=_rewrite_blocks_assets(draft.stem_blocks, asset_map),
                    payload_json=_rewrite_payload_assets(draft.payload_json, asset_map),
                    solution_blocks=_rewrite_blocks_assets(draft.solution_blocks, asset_map),
                    source_label=draft.source_label,
                    match_status=draft.match_status,
                    warnings_json=warnings,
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

            await _update_job(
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


async def process_docx_import_task(
    ctx: dict[str, Any],
    import_job_id_str: str,
    job_record_id_str: str,
) -> None:
    """ARQ worker entrypoint."""
    await run_docx_import_job(
        uuid.UUID(import_job_id_str),
        uuid.UUID(job_record_id_str),
    )

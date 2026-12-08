"""Pure async client bridge to standalone CPU OCR + 300-DPI cropper service."""

from __future__ import annotations

import logging
import mimetypes
import re
import uuid
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import DEFAULT_OWNER_ID, Settings
from app.core.exceptions import AppError, BadRequestError, NotFoundError
from app.core.storage import StorageBackend
from app.models.asset import Asset
from app.models.import_job import ImportItem, ImportJob
from app.models.job_record import JobRecord
from app.schemas.ocr import (
    OcrCommitImportOut,
    OcrCommitImportRequest,
    OcrHealthOut,
    OcrPageRequest,
    OcrPostprocessRequest,
    OcrRegionRequest,
)
from app.services.assets.media_service import upsert_image_or_svg_bytes
from app.services.blueprints.service import load_validation_profile
from app.services.common.blocks import (
    question_references_shas,
    rewrite_blocks_assets,
    rewrite_payload_assets,
)
from app.services.dedup.service import build_import_duplicate_map
from app.services.ocr.markdown_importer import (
    extract_referenced_image_filenames,
    parse_ocr_markdown_to_import_result,
)

logger = logging.getLogger(__name__)

_SESSION_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{4,64}$")
_OCR_SESSION_FILE_URL_RE = re.compile(r"(/api)/sessions/([a-zA-Z0-9_-]{4,64}/files/[^\s)\"']+)")


def _validate_session_id(session_id: str) -> str:
    if not _SESSION_ID_RE.match(session_id):
        raise BadRequestError("session_id OCR không hợp lệ.")
    return session_id


def _rewrite_session_urls(value: Any) -> Any:
    """Rewrite ocr-service internal /api/sessions/.../files/... paths to /api/ocr/sessions/..."""
    if isinstance(value, str):
        return _OCR_SESSION_FILE_URL_RE.sub(r"/api/ocr/sessions/\2", value)
    if isinstance(value, list):
        return [_rewrite_session_urls(v) for v in value]
    if isinstance(value, dict):
        return {k: _rewrite_session_urls(v) for k, v in value.items()}
    return value


def _map_remote_error(resp: httpx.Response, default_msg: str) -> AppError:
    detail = default_msg
    try:
        payload = resp.json()
        if isinstance(payload, dict) and payload.get("detail"):
            detail = str(payload["detail"])
    except Exception:
        if resp.text:
            detail = resp.text[:300]
    code = resp.status_code if 400 <= resp.status_code < 500 else 502
    return AppError(detail, status_code=code)


async def _request_json(
    settings: Settings,
    method: str,
    path: str,
    *,
    timeout: float | None = None,
    **kwargs: Any,
) -> Any:
    base = settings.ocr_service_url.rstrip("/")
    req_timeout = timeout if timeout is not None else float(settings.ocr_timeout_sec)
    try:
        async with httpx.AsyncClient(base_url=base, timeout=req_timeout) as client:
            resp = await client.request(method, path, **kwargs)
    except httpx.HTTPError as exc:
        raise AppError(
            f"Không thể kết nối tới OCR service tại {base}: {exc}",
            status_code=503,
        ) from exc

    if resp.status_code >= 400:
        raise _map_remote_error(resp, f"OCR service trả về lỗi HTTP {resp.status_code}.")
    if not resp.content:
        return {}
    return resp.json()


async def check_ocr_health(settings: Settings) -> OcrHealthOut:
    """Return OCR service health status without raising if the sidecar is offline."""
    base = settings.ocr_service_url.rstrip("/")
    try:
        async with httpx.AsyncClient(base_url=base, timeout=5.0) as client:
            resp = await client.get("/api/health")
        if resp.status_code >= 400:
            return OcrHealthOut(
                available=False,
                status="error",
                service_url=base,
                detail=f"HTTP {resp.status_code}",
            )
        data = resp.json()
        return OcrHealthOut(
            available=True,
            status=str(data.get("status", "ok")),
            service_url=base,
            device=str(data.get("device", "cpu")),
            cpu_threads=int(data.get("cpu_threads", 0)),
            engines=dict(data.get("engines") or {}),
            ai_assist_enabled=bool(data.get("ai_assist_enabled", False)),
            ai_assist_provider=str(data.get("ai_assist_provider", "disabled")),
        )
    except Exception as exc:
        return OcrHealthOut(
            available=False,
            status="unavailable",
            service_url=base,
            detail=str(exc),
        )


async def inspect_ocr_upload(
    settings: Settings,
    *,
    filename: str | None,
    content_type: str | None,
    raw_bytes: bytes,
) -> dict[str, Any]:
    return await _request_json(
        settings,
        "POST",
        "/api/inspect",
        files={
            "file": (
                filename or "upload.pdf",
                raw_bytes,
                content_type or "application/octet-stream",
            )
        },
        timeout=60.0,
    )


async def create_ocr_session(
    settings: Settings,
    *,
    filename: str | None,
    content_type: str | None,
    raw_bytes: bytes,
    pages: str = "",
) -> dict[str, Any]:
    data = await _request_json(
        settings,
        "POST",
        "/api/sessions",
        files={
            "file": (
                filename or "upload.pdf",
                raw_bytes,
                content_type or "application/octet-stream",
            )
        },
        data={"pages": pages},
    )
    return _rewrite_session_urls(data)


async def list_ocr_sessions(settings: Settings) -> list[dict[str, Any]]:
    data = await _request_json(settings, "GET", "/api/sessions", timeout=15.0)
    return list(data) if isinstance(data, list) else []


async def get_ocr_session_detail(settings: Settings, session_id: str) -> dict[str, Any]:
    sid = _validate_session_id(session_id)
    data = await _request_json(settings, "GET", f"/api/sessions/{sid}/files/session.json")
    return _rewrite_session_urls(data)


async def delete_ocr_session(settings: Settings, session_id: str) -> None:
    sid = _validate_session_id(session_id)
    await _request_json(settings, "DELETE", f"/api/sessions/{sid}", timeout=15.0)


async def run_ocr_page(
    settings: Settings,
    session_id: str,
    page_no: int,
    payload: OcrPageRequest,
) -> dict[str, Any]:
    sid = _validate_session_id(session_id)
    data = await _request_json(
        settings,
        "POST",
        f"/api/sessions/{sid}/pages/{page_no}/ocr",
        json=payload.model_dump(mode="json"),
    )
    return _rewrite_session_urls(data)


async def run_ocr_region(
    settings: Settings,
    session_id: str,
    page_no: int,
    payload: OcrRegionRequest,
) -> dict[str, Any]:
    sid = _validate_session_id(session_id)
    data = await _request_json(
        settings,
        "POST",
        f"/api/sessions/{sid}/pages/{page_no}/region",
        json=payload.model_dump(mode="json"),
    )
    return _rewrite_session_urls(data)


async def postprocess_ocr_session(
    settings: Settings,
    session_id: str,
    payload: OcrPostprocessRequest,
) -> dict[str, Any]:
    sid = _validate_session_id(session_id)
    data = await _request_json(
        settings,
        "POST",
        f"/api/sessions/{sid}/postprocess",
        json=payload.model_dump(mode="json"),
    )
    return _rewrite_session_urls(data)


async def save_ocr_draft(
    settings: Settings,
    session_id: str,
    markdown: str,
) -> dict[str, Any]:
    sid = _validate_session_id(session_id)
    data = await _request_json(
        settings,
        "PUT",
        f"/api/sessions/{sid}/markdown",
        json={"markdown": markdown},
    )
    return _rewrite_session_urls(data)


async def fetch_ocr_session_file(
    settings: Settings,
    session_id: str,
    filename: str,
) -> tuple[bytes, str]:
    """Fetch binary image/markdown/json artifact from OCR session safely."""
    sid = _validate_session_id(session_id)
    clean_name = filename.strip().lstrip("/")
    if not clean_name or ".." in clean_name or "\\" in clean_name:
        raise BadRequestError("Tên tệp OCR không hợp lệ.")
    base = settings.ocr_service_url.rstrip("/")
    try:
        async with httpx.AsyncClient(base_url=base, timeout=30.0) as client:
            resp = await client.get(f"/api/sessions/{sid}/files/{clean_name}")
    except httpx.HTTPError as exc:
        raise AppError(
            f"Không thể kết nối tới OCR service tại {base}: {exc}",
            status_code=503,
        ) from exc

    if resp.status_code == 404:
        raise NotFoundError("Không tìm thấy tệp phiên OCR.")
    if resp.status_code >= 400:
        raise _map_remote_error(resp, "Không thể tải tệp phiên OCR.")

    ctype = (
        resp.headers.get("content-type")
        or mimetypes.guess_type(clean_name)[0]
        or "application/octet-stream"
    )
    return resp.content, ctype


async def commit_ocr_to_import_job(
    db: AsyncSession,
    storage: StorageBackend,
    settings: Settings,
    session_id: str,
    payload: OcrCommitImportRequest,
    *,
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> OcrCommitImportOut:
    """Convert reviewed OCR Markdown & cropped figures into a Question Bank ImportJob."""
    sid = _validate_session_id(session_id)
    if not payload.markdown.strip():
        raise BadRequestError("Nội dung Markdown OCR đang trống.")

    referenced_files = extract_referenced_image_filenames(payload.markdown)
    image_blobs: dict[str, bytes] = {}
    for fname in referenced_files:
        try:
            raw_img, _ = await fetch_ocr_session_file(settings, sid, fname)
            image_blobs[fname] = raw_img
        except NotFoundError:
            logger.warning("Skipping missing OCR figure %s in session %s", fname, sid)
        except AppError:
            logger.warning("Failed fetching OCR figure %s from OCR service", fname)

    validation_profile = await load_validation_profile(db, payload.validation_profile_code)
    parsed = parse_ocr_markdown_to_import_result(
        payload.markdown,
        image_blobs=image_blobs,
        validation_profile=validation_profile,
    )
    if not parsed.items:
        raise BadRequestError(
            "Không tách được câu hỏi nào từ Markdown OCR. "
            "Hãy kiểm tra định dạng 'Câu 1.', 'PHẦN I.'."
        )

    asset_map: dict[str, Asset] = {}
    unsafe_svgs: set[str] = set()
    for sha, img in parsed.images.items():
        try:
            asset = await upsert_image_or_svg_bytes(
                db,
                storage,
                raw=img.data,
                ext=img.ext,
                mime_type=img.mime_type,
                width_px=img.width_px,
                height_px=img.height_px,
                commit=False,
                raise_on_unsafe_svg=False,
            )
            if asset is None:
                unsafe_svgs.add(sha)
            else:
                asset_map[sha] = asset
        except ValueError:
            unsafe_svgs.add(sha)

    stored_md = storage.put_bytes(
        payload.markdown.encode("utf-8"),
        "md",
        "text/markdown; charset=utf-8",
    )

    job_record = JobRecord(
        id=uuid.uuid4(),
        job_type="ocr_import",
        status="completed",
        progress_pct=100,
        stage_message="Hoàn tất chuyển kết quả OCR sang hàng đợi Staging Review.",
    )
    import_job = ImportJob(
        id=uuid.uuid4(),
        job_record_id=job_record.id,
        mode="ocr_markdown",
        validation_profile_code=payload.validation_profile_code,
        exam_filename=payload.filename or f"ocr_{sid}.md",
        exam_file_key=stored_md.key,
        solution_filename=None,
        solution_file_key=None,
        status="ready_for_review",
        total_items=len(parsed.items),
        clean_items=0,
        warning_items=0,
        approved_items=0,
        summary_json=parsed.summary,
        owner_id=owner_id,
    )
    db.add(job_record)
    await db.flush()
    db.add(import_job)
    await db.flush()

    dup_map = await build_import_duplicate_map(db, parsed.items)
    clean_count = 0
    warn_count = 0
    for draft in parsed.items:
        warnings = list(draft.warnings_json)
        if unsafe_svgs and question_references_shas(draft, unsafe_svgs):
            warnings.append(
                {
                    "code": "UNSAFE_SVG_SKIPPED",
                    "severity": "warning",
                    "message": "Phát hiện tệp SVG không hợp lệ/không an toàn từ OCR và đã bỏ qua.",
                }
            )
        if warnings:
            warn_count += 1
        else:
            clean_count += 1
        src_label = payload.source_label or draft.source_label
        db.add(
            ImportItem(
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
                source_label=src_label,
                match_status=draft.match_status,
                warnings_json=warnings,
                duplicate_candidates_json=dup_map.get(draft.item_index, []),
                taxonomy_node_ids=[],
                tag_names=[],
                status="pending",
            )
        )

    import_job.clean_items = clean_count
    import_job.warning_items = warn_count
    job_record.result_json = {
        "import_job_id": str(import_job.id),
        "total_items": len(parsed.items),
        "clean_items": clean_count,
        "warning_items": warn_count,
        "unique_images": len(asset_map),
    }
    await db.commit()

    return OcrCommitImportOut(
        import_job_id=import_job.id,
        job_record_id=job_record.id,
        total_items=len(parsed.items),
        clean_items=clean_count,
        warning_items=warn_count,
        unique_images=len(asset_map),
    )

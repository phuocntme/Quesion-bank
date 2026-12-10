"""Unified document import service: auto-detect DOCX/TeX/Markdown -> preview -> direct commit."""

from __future__ import annotations

import asyncio
import copy
import hashlib
import logging
import re
import uuid
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import DEFAULT_OWNER_ID, Settings
from app.core.exceptions import AppError, BadRequestError, NotFoundError, UnprocessableError
from app.core.storage import StorageBackend
from app.models.asset import Asset
from app.models.blueprint import ExamBlueprint
from app.models.branding import BrandingProfile
from app.models.exam import Exam, ExamItem, ExamSection
from app.models.import_job import ImportItem, ImportJob
from app.models.job_record import JobRecord
from app.models.question import Question, QuestionVersion
from app.schemas.blocks import extract_search_text
from app.schemas.imports import (
    DirectCommitOut,
    DirectCommitRequest,
    UnifiedAssetOut,
    UnifiedConvertOut,
    UnifiedPreviewItemOut,
    UnifiedPreviewOut,
)
from app.schemas.payloads import validate_payload_for_type
from app.services.assets.media_service import upsert_image_or_svg_bytes
from app.services.common.blocks import rewrite_blocks_assets, rewrite_payload_assets
from app.services.dedup.service import build_import_duplicate_map
from app.services.imports.source_preview import build_docx_source_pages, build_tex_source_pages
from app.services.ingestion.docx_reader import ParagraphNode, TableNode, read_docx_bytes
from app.services.ingestion.matcher import (
    ParsedImportResult,
    parse_docx_combined,
    parse_docx_split_pair,
)
from app.services.ingestion.tex_parser import convert_tex_to_markdown
from app.services.ocr.markdown_importer import (
    extract_referenced_image_filenames,
    extract_referenced_media_keys,
    parse_ocr_markdown_to_import_result,
)
from app.services.ocr.service import fetch_ocr_session_file
from app.services.questions.service import make_question_snapshot, replace_question_links
from app.services.tags.service import ensure_tag_ids

logger = logging.getLogger(__name__)

MAX_UNIFIED_DOC_BYTES = 50 * 1024 * 1024
_OCR_URL_RE = re.compile(r"/api/ocr/sessions/([a-zA-Z0-9_-]+)/files/([^?\s#]+)")
_PART_ORDER: dict[str, int] = {"I": 0, "II": 1, "III": 2, "IV": 3}
_DEFAULT_PART_TITLES: dict[str, str] = {
    "I": "Phần I. Câu trắc nghiệm nhiều phương án lựa chọn",
    "II": "Phần II. Câu trắc nghiệm đúng sai",
    "III": "Phần III. Câu trắc nghiệm trả lời ngắn",
    "IV": "Phần IV. Tự luận",
}


async def _load_blueprint_and_policies(
    db: AsyncSession,
    validation_profile_code: str,
) -> tuple[ExamBlueprint | None, dict[str, Any] | None, dict[str, Any] | None]:
    res = await db.execute(
        select(ExamBlueprint).where(ExamBlueprint.code == validation_profile_code)
    )
    bp = res.scalar_one_or_none()
    profile = bp.validation_profile_json if bp else None
    scoring = bp.scoring_policy_json if bp else None
    return bp, profile, scoring


def _render_blocks_to_md(blocks: list[dict[str, Any]], asset_map: dict[str, Asset]) -> str:
    parts: list[str] = []
    for blk in blocks:
        btype = blk.get("type")
        if btype == "rich_text":
            txt = str(blk.get("text", "")).strip()
            if txt:
                parts.append(txt)
        elif btype == "figure_ref":
            url = str(blk.get("url") or "").strip()
            if not url:
                sha = str(blk.get("asset_sha256") or "")
                asset = asset_map.get(sha)
                if asset and asset.file_path:
                    url = f"/media/{asset.file_path}"
            if url:
                cap = str(blk.get("caption") or "Hình minh họa").strip()
                parts.append(f"![{cap}]({url})")
        elif btype == "grouped_stats_table":
            groups = blk.get("groups") or []
            series = blk.get("series") or []
            group_hdr = str(blk.get("group_header") or "Nhóm")
            if groups and series:
                col_labels = [group_hdr] + [str(g.get("label", "")) for g in groups]
                lines = [
                    "| " + " | ".join(col_labels) + " |",
                    "| " + " | ".join(["---"] * len(col_labels)) + " |",
                ]
                for ser in series:
                    vals = [str(v) for v in (ser.get("values") or [])]
                    row = [str(ser.get("label", ""))] + vals[: len(groups)]
                    row += [""] * max(0, len(col_labels) - len(row))
                    lines.append("| " + " | ".join(row) + " |")
                parts.append("\n".join(lines))
        elif btype == "generic_table":
            headers = [str(h) for h in (blk.get("headers") or [])]
            rows = [[str(c) for c in r] for r in (blk.get("rows") or [])]
            if headers or rows:
                cols = max(len(headers), max((len(r) for r in rows), default=0))
                if cols >= 1:
                    hdr_row = headers + [""] * (cols - len(headers))
                    lines = [
                        "| " + " | ".join(hdr_row) + " |",
                        "| " + " | ".join(["---"] * cols) + " |",
                    ]
                    for r in rows:
                        padded = r + [""] * (cols - len(r))
                        lines.append("| " + " | ".join(padded) + " |")
                    parts.append("\n".join(lines))
    return "\n\n".join(parts).strip()


def _serialize_raw_docx_to_markdown(raw_bytes: bytes, asset_map: dict[str, Asset]) -> str:
    """Fallback Markdown when a DOCX contains readable content without standard headers."""
    doc = read_docx_bytes(raw_bytes)
    lines: list[str] = []
    for node in doc.nodes:
        if isinstance(node, ParagraphNode):
            parts: list[str] = []
            txt = node.text.strip()
            if txt:
                parts.append(txt)
            for sha in node.image_sha256s:
                asset = asset_map.get(sha)
                if asset and asset.file_path:
                    parts.append(f"![Hình minh họa](/media/{asset.file_path})")
            if parts:
                lines.append("\n".join(parts))
        elif isinstance(node, TableNode):
            if len(node.rows) == 1 and len(node.rows[0]) == 1:
                for p in node.rows[0][0].paragraphs:
                    pt = p.text.strip()
                    if pt:
                        lines.append(pt)
                continue
            grid = [[c.text.replace("\n", " ").strip() for c in r] for r in node.rows]
            if not grid:
                continue
            cols = max((len(r) for r in grid), default=0)
            if cols < 1:
                continue
            hdr = grid[0] + [""] * (cols - len(grid[0]))
            tbl_lines = [
                "| " + " | ".join(hdr) + " |",
                "| " + " | ".join(["---"] * cols) + " |",
            ]
            for row in grid[1:]:
                padded = row + [""] * (cols - len(row))
                tbl_lines.append("| " + " | ".join(padded) + " |")
            lines.append("\n".join(tbl_lines))
    return "\n\n".join(lines).strip()


def serialize_parsed_result_to_markdown(
    parsed: ParsedImportResult,
    asset_map: dict[str, Asset],
) -> str:
    """Serialize a parsed DOCX result into editable unified Markdown + LaTeX."""
    chunks: list[str] = []
    answer_key_lines: list[str] = []
    mcq_keys: list[tuple[int, str]] = []
    tf_keys: list[tuple[int, dict[str, bool | None]]] = []
    sa_keys: list[tuple[int, str]] = []

    current_exam: int | None = None
    current_part: str | None = None
    exam_count = len({it.exam_index for it in parsed.items})

    for draft in parsed.items:
        if exam_count > 1 and draft.exam_index != current_exam:
            current_exam = draft.exam_index
            current_part = None
            chunks.append(f"ĐỀ SỐ {current_exam}")
        if draft.part_label != current_part:
            current_part = draft.part_label
            chunks.append(_DEFAULT_PART_TITLES.get(current_part, f"PHẦN {current_part}."))

        stem_md = _render_blocks_to_md(draft.stem_blocks, asset_map)
        q_lines: list[str] = [f"Câu {draft.question_number}. {stem_md}".strip()]
        payload = draft.payload_json or {}

        if draft.question_type == "mcq":
            opts: list[str] = []
            for opt in payload.get("options") or []:
                key = str(opt.get("key", ""))
                opt_md = _render_blocks_to_md(opt.get("blocks") or [], asset_map)
                opts.append(f"{key}. {opt_md}".strip())
                if opt.get("is_correct"):
                    mcq_keys.append((draft.question_number, key))
            if opts:
                q_lines.append("   ".join(opts))
        elif draft.question_type == "true_false":
            tf_map: dict[str, bool | None] = {}
            for stmt in payload.get("statements") or []:
                key = str(stmt.get("key", "")).lower()
                stmt_md = _render_blocks_to_md(stmt.get("blocks") or [], asset_map)
                q_lines.append(f"{key}) {stmt_md}".strip())
                if stmt.get("is_true") is not None:
                    tf_map[key] = bool(stmt.get("is_true"))
            if tf_map:
                tf_keys.append((draft.question_number, tf_map))
        elif draft.question_type == "short_answer":
            ans_disp = str(payload.get("answer_display") or "").strip()
            if ans_disp:
                sa_keys.append((draft.question_number, ans_disp))
        elif draft.question_type == "essay":
            for sub in payload.get("sub_questions") or []:
                s_key = str(sub.get("key", "")).lower()
                s_md = _render_blocks_to_md(sub.get("prompt_blocks") or [], asset_map)
                line = f"{s_key}) {s_md}".strip()
                if line:
                    q_lines.append(line)

        sol_md = _render_blocks_to_md(draft.solution_blocks, asset_map)
        if sol_md:
            q_lines.append("Lời giải.")
            q_lines.append(sol_md)

        chunks.append("\n".join(q_lines).strip())

    if mcq_keys or tf_keys or sa_keys:
        answer_key_lines.append("ĐÁP ÁN")
        if mcq_keys:
            answer_key_lines.append("PHẦN I.")
            cells = [f"| {num}. {ans} |" for num, ans in mcq_keys]
            answer_key_lines.append(" ".join(cells))
        if tf_keys:
            answer_key_lines.append(
                "PHẦN II.\n| Câu | a) | b) | c) | d) |\n| --- | --- | --- | --- | --- |"
            )
            for qnum, tfm in tf_keys:
                row_vals = ["Đ" if tfm.get(k) else "S" for k in ("a", "b", "c", "d")]
                answer_key_lines.append(f"| Câu {qnum} | " + " | ".join(row_vals) + " |")
        if sa_keys:
            answer_key_lines.append("PHẦN III.")
            for qnum, ans in sa_keys:
                answer_key_lines.append(f"Câu {qnum}. Đáp số: {ans}")

    return "\n\n".join(c for c in chunks + answer_key_lines if c.strip()).strip()


async def convert_document_to_workspace(
    db: AsyncSession,
    storage: StorageBackend,
    *,
    filename: str | None,
    raw_bytes: bytes,
    solution_filename: str | None = None,
    solution_bytes: bytes | None = None,
    validation_profile_code: str = "cv_7991_thpt",
) -> UnifiedConvertOut:
    """Convert `.docx` (single or split-pair) or `.tex` into unified editable Markdown + LaTeX."""
    safe_name = (filename or "document").strip() or "document"
    lower_name = safe_name.lower()
    if not raw_bytes or len(raw_bytes) > MAX_UNIFIED_DOC_BYTES:
        raise BadRequestError("Tệp tải lên rỗng hoặc vượt quá giới hạn 50MB.")

    if lower_name.endswith(".tex"):
        try:
            raw_tex = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raw_tex = raw_bytes.decode("latin-1", errors="replace")
        md, stats = convert_tex_to_markdown(raw_tex)
        source_pages = build_tex_source_pages(md)
        return UnifiedConvertOut(
            file_type="tex",
            filename=safe_name,
            markdown=md,
            raw_source=raw_tex,
            assets=[],
            summary=stats,
            source_pages=source_pages,
        )

    if lower_name.endswith(".docx"):
        effective_sol_bytes = solution_bytes
        if effective_sol_bytes is not None:
            sol_name = (solution_filename or "").lower()
            if not sol_name.endswith(".docx") or len(effective_sol_bytes) > MAX_UNIFIED_DOC_BYTES:
                raise BadRequestError("Tệp lời giải đi kèm phải có định dạng .docx và <= 50MB.")
            if (
                hashlib.sha256(effective_sol_bytes).hexdigest()
                == hashlib.sha256(raw_bytes).hexdigest()
            ):
                effective_sol_bytes = None

        _, profile, scoring = await _load_blueprint_and_policies(db, validation_profile_code)
        if effective_sol_bytes:
            parsed = await asyncio.to_thread(
                parse_docx_split_pair,
                raw_bytes,
                effective_sol_bytes,
                profile,
                scoring,
            )
        else:
            parsed = await asyncio.to_thread(
                parse_docx_combined,
                raw_bytes,
                profile,
                scoring,
            )

        asset_map: dict[str, Asset] = {}
        out_assets: list[UnifiedAssetOut] = []
        for idx, (sha, img) in enumerate(parsed.images.items(), start=1):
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
            if asset is not None:
                asset_map[sha] = asset
                if asset.file_path:
                    out_assets.append(
                        UnifiedAssetOut(
                            asset_id=asset.id,
                            url=f"/media/{asset.file_path}",
                            filename=f"word_fig_{idx}.{img.ext}",
                            mime_type=asset.mime_type,
                            width_px=asset.width_px,
                            height_px=asset.height_px,
                        )
                    )
        await db.commit()

        url_by_sha = {
            sha: f"/media/{asset.file_path}" for sha, asset in asset_map.items() if asset.file_path
        }
        source_pages = await asyncio.to_thread(build_docx_source_pages, raw_bytes, url_by_sha)
        solution_source_pages = (
            await asyncio.to_thread(build_docx_source_pages, effective_sol_bytes, url_by_sha)
            if effective_sol_bytes
            else []
        )

        md = serialize_parsed_result_to_markdown(parsed, asset_map)
        summary = dict(parsed.summary or {})
        if not md.strip():
            raw_md = await asyncio.to_thread(_serialize_raw_docx_to_markdown, raw_bytes, asset_map)
            if raw_md.strip():
                md = raw_md
                summary["fallback_raw_markdown"] = True

        return UnifiedConvertOut(
            file_type="docx",
            filename=safe_name,
            markdown=md,
            raw_source=None,
            assets=out_assets,
            summary=summary,
            source_pages=source_pages,
            solution_source_pages=solution_source_pages,
        )

    raise BadRequestError("Chỉ hỗ trợ chuyển đổi trực tiếp tệp .docx hoặc .tex tại endpoint này.")


def _inject_preview_urls(
    blocks: list[dict[str, Any]],
    asset_map: dict[str, Asset],
    url_by_sha: dict[str, str],
) -> list[dict[str, Any]]:
    rewritten = rewrite_blocks_assets(blocks, asset_map)
    for blk in rewritten:
        if blk.get("type") == "figure_ref" and not blk.get("url"):
            sha = str(blk.get("asset_sha256") or "")
            if sha and sha in url_by_sha:
                blk["url"] = url_by_sha[sha]
    return rewritten


def _strip_payload_points(payload: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of question payload with imported per-sub-question points cleared."""
    cleaned = copy.deepcopy(payload)
    for sub in cleaned.get("sub_questions") or []:
        if isinstance(sub, dict) and "points" in sub:
            sub["points"] = None
    return cleaned


def _inject_preview_urls_payload(
    payload: dict[str, Any],
    asset_map: dict[str, Asset],
    url_by_sha: dict[str, str],
) -> dict[str, Any]:
    rewritten = rewrite_payload_assets(payload, asset_map)
    for opt in rewritten.get("options") or []:
        if isinstance(opt, dict) and isinstance(opt.get("blocks"), list):
            opt["blocks"] = _inject_preview_urls(opt["blocks"], asset_map, url_by_sha)
    for stmt in rewritten.get("statements") or []:
        if isinstance(stmt, dict):
            if isinstance(stmt.get("blocks"), list):
                stmt["blocks"] = _inject_preview_urls(stmt["blocks"], asset_map, url_by_sha)
            if isinstance(stmt.get("explanation_blocks"), list):
                stmt["explanation_blocks"] = _inject_preview_urls(
                    stmt["explanation_blocks"], asset_map, url_by_sha
                )
    for sub in rewritten.get("sub_questions") or []:
        if isinstance(sub, dict):
            if isinstance(sub.get("prompt_blocks"), list):
                sub["prompt_blocks"] = _inject_preview_urls(
                    sub["prompt_blocks"], asset_map, url_by_sha
                )
            if isinstance(sub.get("solution_blocks"), list):
                sub["solution_blocks"] = _inject_preview_urls(
                    sub["solution_blocks"], asset_map, url_by_sha
                )
    return rewritten


async def preview_markdown_questions(
    db: AsyncSession,
    storage: StorageBackend,
    settings: Settings,
    *,
    markdown: str,
    ocr_session_id: str | None = None,
    validation_profile_code: str = "cv_7991_thpt",
    source_label: str | None = None,
) -> UnifiedPreviewOut:
    """Parse Markdown + LaTeX into live editable question cards without writing DB records."""
    if not markdown.strip():
        return UnifiedPreviewOut(
            total_items=0,
            clean_items=0,
            warning_items=0,
            items=[],
            summary={"total_questions": 0},
        )

    image_blobs: dict[str, bytes] = {}
    url_by_sha: dict[str, str] = {}
    asset_map: dict[str, Asset] = {}

    # 1) Load local /media/<key> assets (clipboard paste, uploaded images, DOCX figures)
    media_keys = extract_referenced_media_keys(markdown)
    if media_keys:
        res_assets = await db.execute(select(Asset).where(Asset.file_path.in_(media_keys)))
        db_assets_by_path = {a.file_path: a for a in res_assets.scalars().all() if a.file_path}
        for key in media_keys:
            try:
                raw_img = storage.get_bytes(key)
            except Exception:
                continue
            sha = hashlib.sha256(raw_img).hexdigest()
            blob_key = f"/media/{key}"
            image_blobs[blob_key] = raw_img
            url_by_sha[sha] = blob_key
            if key in db_assets_by_path:
                asset_map[sha] = db_assets_by_path[key]

    # 2) Fetch OCR session figures if referenced
    for fname in extract_referenced_image_filenames(markdown):
        # Skip if already satisfied by /media/<key>
        if any(k.endswith("/" + fname) or k == fname for k in image_blobs):
            continue
        # Check explicit OCR URL first, fall back to ocr_session_id param
        target_sid = ocr_session_id
        for m in _OCR_URL_RE.finditer(markdown):
            if m.group(2).rsplit("/", 1)[-1] == fname:
                target_sid = m.group(1)
                break
        if not target_sid:
            continue
        try:
            raw_ocr_img, _ = await fetch_ocr_session_file(settings, target_sid, fname)
            sha = hashlib.sha256(raw_ocr_img).hexdigest()
            image_blobs[fname] = raw_ocr_img
            url_by_sha[sha] = f"/api/ocr/sessions/{target_sid}/files/{fname}"
        except (NotFoundError, AppError):
            logger.warning("Skipping unreachable OCR image %s in preview", fname)

    _, profile, scoring = await _load_blueprint_and_policies(db, validation_profile_code)
    parsed = await asyncio.to_thread(
        parse_ocr_markdown_to_import_result,
        markdown,
        image_blobs=image_blobs,
        validation_profile=profile,
        scoring_policy=scoring,
    )

    dup_map = await build_import_duplicate_map(db, parsed.items)
    items_out: list[UnifiedPreviewItemOut] = []
    clean_count = 0
    warning_count = 0
    for draft in parsed.items:
        warnings = list(draft.warnings_json)
        if warnings:
            warning_count += 1
        else:
            clean_count += 1
        items_out.append(
            UnifiedPreviewItemOut(
                item_index=draft.item_index,
                exam_index=draft.exam_index,
                part_label=draft.part_label,
                question_number=draft.question_number,
                question_type=draft.question_type,  # type: ignore[arg-type]
                cognitive_level=draft.cognitive_level,  # type: ignore[arg-type]
                stem_blocks=_inject_preview_urls(draft.stem_blocks, asset_map, url_by_sha),
                payload_json=_strip_payload_points(
                    _inject_preview_urls_payload(draft.payload_json, asset_map, url_by_sha)
                ),
                solution_blocks=_inject_preview_urls(draft.solution_blocks, asset_map, url_by_sha),
                source_label=source_label or draft.source_label,
                match_status=draft.match_status,
                warnings_json=warnings,
                duplicate_candidates_json=dup_map.get(draft.item_index, []),
            )
        )

    return UnifiedPreviewOut(
        total_items=len(items_out),
        clean_items=clean_count,
        warning_items=warning_count,
        items=items_out,
        summary=parsed.summary,
    )


async def _materialize_blocks_assets(
    db: AsyncSession,
    storage: StorageBackend,
    settings: Settings,
    blocks: list[dict[str, Any]],
    *,
    default_ocr_session_id: str | None,
    ocr_cache: dict[str, Asset],
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    media_keys_to_lookup: list[str] = []
    for blk in blocks:
        nb = copy.deepcopy(blk)
        if nb.get("type") == "figure_ref" and not nb.get("asset_id"):
            raw_url = str(nb.get("url") or "").strip()
            m_ocr = _OCR_URL_RE.search(raw_url)
            if m_ocr:
                sid, fname = m_ocr.group(1), m_ocr.group(2)
                cache_key = f"{sid}:{fname}"
                asset = ocr_cache.get(cache_key)
                if asset is None:
                    try:
                        raw_img, ctype = await fetch_ocr_session_file(settings, sid, fname)
                        ext = fname.rsplit(".", 1)[-1].lower() if "." in fname else "png"
                        asset = await upsert_image_or_svg_bytes(
                            db,
                            storage,
                            raw=raw_img,
                            ext=ext,
                            mime_type=ctype,
                            commit=False,
                            raise_on_unsafe_svg=False,
                        )
                        if asset is not None:
                            ocr_cache[cache_key] = asset
                    except (NotFoundError, AppError):
                        asset = None
                if asset is not None:
                    nb["asset_id"] = str(asset.id)
                    nb["asset_sha256"] = asset.sha256
                    nb["asset_kind"] = asset.kind
                    if asset.file_path:
                        nb["url"] = f"/media/{asset.file_path}"
            elif "/media/" in raw_url:
                key = raw_url.split("/media/", 1)[1].split("?", 1)[0].lstrip("/")
                if key:
                    media_keys_to_lookup.append(key)
        out.append(nb)

    if media_keys_to_lookup:
        res = await db.execute(select(Asset).where(Asset.file_path.in_(media_keys_to_lookup)))
        by_path = {a.file_path: a for a in res.scalars().all() if a.file_path}
        for nb in out:
            if nb.get("type") == "figure_ref" and not nb.get("asset_id"):
                raw_url = str(nb.get("url") or "")
                if "/media/" in raw_url:
                    key = raw_url.split("/media/", 1)[1].split("?", 1)[0].lstrip("/")
                    asset = by_path.get(key)
                    if asset is not None:
                        nb["asset_id"] = str(asset.id)
                        nb["asset_sha256"] = asset.sha256
                        nb["asset_kind"] = asset.kind
    return out


async def direct_commit_questions(
    db: AsyncSession,
    storage: StorageBackend,
    settings: Settings,
    req: DirectCommitRequest,
    *,
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> DirectCommitOut:
    """Persist user-reviewed questions directly to Question Bank + audit ImportJob."""
    if not req.items:
        raise BadRequestError("Danh sách câu hỏi cần lưu đang trống.")

    stored_md = storage.put_bytes(
        (req.markdown or "").encode("utf-8"),
        "md",
        "text/markdown; charset=utf-8",
    )
    job_record = JobRecord(
        id=uuid.uuid4(),
        job_type="unified_import",
        status="completed",
        progress_pct=100,
        stage_message="Đã lưu trực tiếp câu hỏi vào Kho câu hỏi.",
    )
    import_job = ImportJob(
        id=uuid.uuid4(),
        job_record_id=job_record.id,
        mode=req.mode,
        validation_profile_code=req.validation_profile_code,
        exam_filename=req.filename,
        exam_file_key=stored_md.key,
        solution_filename=None,
        solution_file_key=None,
        status="completed",
        total_items=len(req.items),
        clean_items=sum(1 for it in req.items if not it.warnings_json),
        warning_items=sum(1 for it in req.items if it.warnings_json),
        approved_items=len(req.items),
        summary_json={"total_questions": len(req.items), "direct_commit": True},
        owner_id=owner_id,
    )
    db.add(job_record)
    await db.flush()
    db.add(import_job)
    await db.flush()

    ocr_cache: dict[str, Asset] = {}
    created_q_ids: list[uuid.UUID] = []
    created_import_items: list[ImportItem] = []

    for idx, item_in in enumerate(req.items):
        raw_stem = [b.model_dump() for b in item_in.stem_blocks]
        raw_sol = [b.model_dump() for b in item_in.solution_blocks]
        stem_blocks = await _materialize_blocks_assets(
            db,
            storage,
            settings,
            raw_stem,
            default_ocr_session_id=req.ocr_session_id,
            ocr_cache=ocr_cache,
        )
        solution_blocks = await _materialize_blocks_assets(
            db,
            storage,
            settings,
            raw_sol,
            default_ocr_session_id=req.ocr_session_id,
            ocr_cache=ocr_cache,
        )

        payload_copy = _strip_payload_points(item_in.payload_json)
        for opt in payload_copy.get("options") or []:
            if isinstance(opt, dict) and isinstance(opt.get("blocks"), list):
                opt["blocks"] = await _materialize_blocks_assets(
                    db,
                    storage,
                    settings,
                    opt["blocks"],
                    default_ocr_session_id=req.ocr_session_id,
                    ocr_cache=ocr_cache,
                )
        for stmt in payload_copy.get("statements") or []:
            if isinstance(stmt, dict) and isinstance(stmt.get("blocks"), list):
                stmt["blocks"] = await _materialize_blocks_assets(
                    db,
                    storage,
                    settings,
                    stmt["blocks"],
                    default_ocr_session_id=req.ocr_session_id,
                    ocr_cache=ocr_cache,
                )
        for sub in payload_copy.get("sub_questions") or []:
            if isinstance(sub, dict):
                if isinstance(sub.get("prompt_blocks"), list):
                    sub["prompt_blocks"] = await _materialize_blocks_assets(
                        db,
                        storage,
                        settings,
                        sub["prompt_blocks"],
                        default_ocr_session_id=req.ocr_session_id,
                        ocr_cache=ocr_cache,
                    )
                if isinstance(sub.get("solution_blocks"), list):
                    sub["solution_blocks"] = await _materialize_blocks_assets(
                        db,
                        storage,
                        settings,
                        sub["solution_blocks"],
                        default_ocr_session_id=req.ocr_session_id,
                        ocr_cache=ocr_cache,
                    )

        try:
            validated_payload = validate_payload_for_type(item_in.question_type, payload_copy)
        except (ValidationError, ValueError) as exc:
            raise UnprocessableError(
                f"Câu {item_in.question_number}: dữ liệu đáp án không hợp lệ ({exc})."
            ) from exc

        search_text = extract_search_text(stem_blocks, validated_payload, solution_blocks)
        q_obj = Question(
            id=uuid.uuid4(),
            question_type=item_in.question_type,
            cognitive_level=item_in.cognitive_level,
            status="draft",  # Per GEMINI.md Domain Rule 6: imported questions start as draft
            stem_blocks=stem_blocks,
            payload_json=validated_payload,
            solution_blocks=solution_blocks,
            default_points=None,
            source_label=item_in.source_label or req.filename,
            ai_generated=False,
            owner_id=owner_id,
            search_text=search_text,
        )
        db.add(q_obj)
        await db.flush()

        tax_ids = list(item_in.taxonomy_node_ids)
        tag_ids = await ensure_tag_ids(db, [str(t) for t in item_in.tag_names])
        await replace_question_links(db, q_obj.id, tax_ids, tag_ids)

        db.add(
            QuestionVersion(
                question_id=q_obj.id,
                version_number=1,
                snapshot_json=make_question_snapshot(q_obj, tax_ids, tag_ids),
                change_note=f"Nhập trực tiếp từ {req.filename}",
                created_by=owner_id,
            )
        )

        imp_item = ImportItem(
            import_job_id=import_job.id,
            item_index=idx,
            exam_index=item_in.exam_index,
            part_label=item_in.part_label,
            question_number=item_in.question_number,
            question_type=item_in.question_type,
            cognitive_level=item_in.cognitive_level,
            stem_blocks=stem_blocks,
            payload_json=validated_payload,
            solution_blocks=solution_blocks,
            source_label=item_in.source_label or req.filename,
            match_status=item_in.match_status,
            warnings_json=item_in.warnings_json,
            duplicate_candidates_json=[],
            taxonomy_node_ids=[str(t) for t in tax_ids],
            tag_names=list(item_in.tag_names),
            status="approved",
            approved_question_id=q_obj.id,
        )
        db.add(imp_item)
        created_q_ids.append(q_obj.id)
        created_import_items.append(imp_item)

    exam_id: uuid.UUID | None = None
    if req.create_exam and created_import_items:
        bp, _, _ = await _load_blueprint_and_policies(db, req.validation_profile_code)
        brand_res = await db.execute(
            select(BrandingProfile.id).where(BrandingProfile.is_default.is_(True)).limit(1)
        )
        branding_id = brand_res.scalar_one_or_none()

        title = (req.exam_title or "").strip() or f"Đề nhập từ {req.filename}"
        exam = Exam(
            id=uuid.uuid4(),
            title=title[:255],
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
        for idx, it in enumerate(created_import_items):
            p_lbl = (it.part_label or "I").strip() or "I"
            if p_lbl not in part_first_seen:
                part_first_seen[p_lbl] = idx
            by_part.setdefault(p_lbl, []).append(it)

        sorted_parts = sorted(
            by_part.keys(),
            key=lambda p: (_PART_ORDER.get(p, 99), part_first_seen[p]),
        )
        for sec_idx, part_lbl in enumerate(sorted_parts):
            part_items = by_part[part_lbl]
            sec = ExamSection(
                id=uuid.uuid4(),
                exam_id=exam.id,
                order_index=sec_idx,
                part_label=part_lbl,
                title=_DEFAULT_PART_TITLES.get(part_lbl, f"Phần {part_lbl}"),
                question_type=part_items[0].question_type,
                target_points=None,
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
        exam_id = exam.id

    await db.commit()
    return DirectCommitOut(
        import_job_id=import_job.id,
        created_count=len(created_q_ids),
        question_ids=created_q_ids,
        exam_id=exam_id,
    )

"""FastAPI application for lightweight CPU OCR, 300-DPI region cropper, and Markdown editor."""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image

from app.ai_assist import build_ai_assist_provider
from app.config import get_settings
from app.engines import LightweightOcrEngines
from app.pdf_hybrid import extract_pdf_page_hybrid, is_digital_pdf_page
from app.pdf_utils import (
    ALLOWED_IMAGE_EXTS,
    crop_normalized_region,
    inspect_upload,
    iter_render_pdf_pages,
    load_image_as_page,
    parse_page_range,
    render_pdf_pages,
)
from app.postprocess import PostprocessOptions, postprocess_ocr_markdown
from app.schemas import (
    AiAssistRequest,
    BlockOut,
    FigureOut,
    HealthOut,
    PageOcrOut,
    PageOcrRequest,
    PdfInspectOut,
    PostprocessRequest,
    PostprocessResponse,
    RegionActionOut,
    RegionActionRequest,
    SaveDraftOut,
    SaveDraftRequest,
    SessionCreateOut,
    SessionPageOut,
    SessionSummaryOut,
)

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_INDEX = BASE_DIR / "static" / "index.html"
SESSION_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{4,64}$")
_FIGURE_PLACEHOLDER_RE = re.compile(r"<!--\s*\[Vùng hình vẽ[^\n]*?\]\s*-->")

settings = get_settings()
engines = LightweightOcrEngines(settings)
ai_assist = build_ai_assist_provider(settings.ai_assist_provider)

app = FastAPI(title="Question Bank Lightweight OCR + Cropper (CPU-only)")


def _runs_root() -> Path:
    root = Path(settings.runs_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


def _session_dir(session_id: str) -> Path:
    if not SESSION_ID_RE.match(session_id):
        raise HTTPException(status_code=400, detail="session_id không hợp lệ.")
    root = _runs_root().resolve()
    target = (root / session_id).resolve()
    if not target.is_relative_to(root) or target == root:
        raise HTTPException(status_code=400, detail="Đường dẫn phiên không hợp lệ.")
    if not target.is_dir():
        raise HTTPException(status_code=404, detail="Không tìm thấy phiên làm việc.")
    return target


def _load_session_meta(sdir: Path) -> dict[str, Any]:
    meta_path = sdir / "session.json"
    if not meta_path.is_file():
        raise HTTPException(status_code=404, detail="Không tìm thấy dữ liệu phiên.")
    return json.loads(meta_path.read_text(encoding="utf-8"))


def _save_session_meta(sdir: Path, meta: dict[str, Any]) -> None:
    (sdir / "session.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _validate_upload_ext(filename: str) -> str:
    ext = Path(filename or "").suffix.lower()
    if ext != ".pdf" and ext not in ALLOWED_IMAGE_EXTS:
        raise HTTPException(
            status_code=400,
            detail=f"Định dạng tệp '{ext or '(trống)'}' không hợp lệ. Chỉ hỗ trợ PDF và PNG/JPG/WebP/BMP/TIFF.",
        )
    return ext


async def _read_upload_limited(upload: UploadFile) -> bytes:
    data = await upload.read()
    if not data:
        raise HTTPException(status_code=400, detail="Tệp tải lên đang rỗng.")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Tệp vượt quá giới hạn {settings.max_upload_mb} MB.",
        )
    return data


def _ensure_hd_page_image(sdir: Path, meta: dict[str, Any], page_no: int) -> Image.Image:
    """Return 300-DPI HD page image for sharp cropping/OCR, rendering lazily from source.pdf."""
    loaded_pages = list(meta.get("loaded_pages") or [])
    if page_no not in loaded_pages:
        raise HTTPException(status_code=404, detail=f"Trang {page_no} chưa được nạp trong phiên.")

    hd_path = sdir / f"page_{page_no}_hd.png"
    if hd_path.is_file():
        with Image.open(hd_path) as opened:
            return opened.convert("RGB")

    pdf_path = sdir / "source.pdf"
    if pdf_path.is_file():
        pdf_bytes = pdf_path.read_bytes()
        _, rendered = render_pdf_pages(pdf_bytes, [page_no], settings.crop_dpi)
        hd_img = rendered[0].image
        hd_img.save(hd_path, format="PNG")
        return hd_img

    display_path = sdir / f"page_{page_no}_display.png"
    if display_path.is_file():
        with Image.open(display_path) as opened:
            return opened.convert("RGB")

    raise HTTPException(status_code=404, detail=f"Không tìm thấy ảnh trang {page_no}.")


def _get_display_page_image(sdir: Path, page_no: int) -> Image.Image:
    display_path = sdir / f"page_{page_no}_display.png"
    if not display_path.is_file():
        raise HTTPException(status_code=404, detail=f"Không tìm thấy ảnh hiển thị trang {page_no}.")
    with Image.open(display_path) as opened:
        return opened.convert("RGB")


@app.get("/", include_in_schema=False)
async def serve_index() -> FileResponse:
    if not STATIC_INDEX.is_file():
        raise HTTPException(status_code=404, detail="Không tìm thấy giao diện web.")
    return FileResponse(STATIC_INDEX, media_type="text/html; charset=utf-8")


@app.get("/api/health", response_model=HealthOut)
async def health_check() -> HealthOut:
    return HealthOut(
        status="ok",
        device="cpu",
        cpu_threads=settings.cpu_threads,
        engines=engines.check_availability(),
        ai_assist_enabled=ai_assist.is_enabled,
        ai_assist_provider=ai_assist.provider_name,
    )


@app.post("/api/inspect", response_model=PdfInspectOut)
async def inspect_file(file: UploadFile = File(...)) -> PdfInspectOut:
    filename = Path(file.filename or "upload").name
    _validate_upload_ext(filename)
    data = await _read_upload_limited(file)
    try:
        info = await asyncio.to_thread(inspect_upload, data, filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Không thể đọc tệp: {exc}") from exc
    return PdfInspectOut(**info)


@app.post("/api/sessions", response_model=SessionCreateOut)
async def create_session(
    file: UploadFile = File(...),
    pages: str | None = Form(default=None),
) -> SessionCreateOut:
    filename = Path(file.filename or "upload").name
    ext = _validate_upload_ext(filename)
    data = await _read_upload_limited(file)

    session_id = uuid.uuid4().hex[:12]
    sdir = _runs_root() / session_id
    sdir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()

    def _prepare() -> tuple[str, int, list[int], list[SessionPageOut]]:
        page_outs: list[SessionPageOut] = []
        if ext == ".pdf":
            info = inspect_upload(data, filename)
            total_pages = int(info["total_pages"])
            selected_pages = parse_page_range(pages, total_pages, settings.max_pages)
            (sdir / "source.pdf").write_bytes(data)
            for _, rp in iter_render_pdf_pages(data, selected_pages, settings.display_dpi):
                display_name = f"page_{rp.page_number}_display.png"
                rp.image.save(sdir / display_name, format="PNG")
                page_outs.append(
                    SessionPageOut(
                        page_number=rp.page_number,
                        width=rp.width,
                        height=rp.height,
                        display_image_url=f"/api/sessions/{session_id}/files/{display_name}",
                    )
                )
            file_type = "pdf"
        else:
            total_pages = 1
            selected_pages = [1]
            rp = load_image_as_page(data, settings.max_image_edge_px)
            rp.image.save(sdir / "page_1_hd.png", format="PNG")
            display_name = "page_1_display.png"
            rp.image.save(sdir / display_name, format="PNG")
            page_outs.append(
                SessionPageOut(
                    page_number=1,
                    width=rp.width,
                    height=rp.height,
                    display_image_url=f"/api/sessions/{session_id}/files/{display_name}",
                )
            )
            file_type = "image"

        return file_type, total_pages, selected_pages, page_outs

    try:
        file_type, total_source_pages, loaded_pages, page_outs = await asyncio.to_thread(_prepare)
    except ValueError as exc:
        shutil.rmtree(sdir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        shutil.rmtree(sdir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Không thể mở tài liệu: {exc}") from exc

    elapsed_ms = int(round((time.perf_counter() - started) * 1000))
    (sdir / "result.md").write_text("", encoding="utf-8")

    session_obj = SessionCreateOut(
        session_id=session_id,
        filename=filename,
        file_type=file_type,  # type: ignore[arg-type]
        total_source_pages=total_source_pages,
        loaded_pages=loaded_pages,
        elapsed_ms=elapsed_ms,
        pages=page_outs,
        figures=[],
        markdown="",
        markdown_download_url=f"/api/sessions/{session_id}/files/result.md",
        json_download_url=f"/api/sessions/{session_id}/files/session.json",
    )
    meta = session_obj.model_dump(mode="json")
    meta["created_at"] = datetime.now(UTC).isoformat()
    _save_session_meta(sdir, meta)
    return session_obj


@app.post("/api/sessions/{session_id}/pages/{page_no}/ocr", response_model=PageOcrOut)
async def ocr_full_page(
    session_id: str,
    page_no: int,
    body: PageOcrRequest,
) -> PageOcrOut:
    sdir = _session_dir(session_id)
    meta = _load_session_meta(sdir)
    auto_prefix = f"page_{page_no}_auto_fig_"
    retained_figs = [
        f
        for f in (meta.get("figures") or [])
        if isinstance(f, dict) and not str(f.get("filename", "")).startswith(auto_prefix)
    ]

    def _run() -> PageOcrOut:
        hd_img = _ensure_hd_page_image(sdir, meta, page_no)
        display_img = _get_display_page_image(sdir, page_no)
        if body.engine == "viesvtr_math":
            pdf_path = sdir / "source.pdf"
            used_pdf_hybrid = False
            if not body.force_image_ocr and pdf_path.is_file():
                pdf_bytes = pdf_path.read_bytes()
                if is_digital_pdf_page(pdf_bytes, page_no):
                    raw_text, blocks, elapsed_ms = extract_pdf_page_hybrid(
                        pdf_bytes, page_no, hd_img, engines
                    )
                    used_pdf_hybrid = True
            if not used_pdf_hybrid:
                raw_text, blocks, elapsed_ms = engines.ocr_text_math_hybrid(hd_img)
        elif body.engine == "viesvtr":
            raw_text, blocks, elapsed_ms = engines.ocr_text_viesvtr(hd_img)
        elif body.engine == "tesseract":
            raw_text, blocks, elapsed_ms = engines.ocr_text_tesseract(hd_img)
        else:
            raw_text, blocks, elapsed_ms = engines.ocr_text_rapidocr(hd_img)

        changes_applied: list[str] = []
        final_text = raw_text
        if body.auto_postprocess and raw_text:
            pp = postprocess_ocr_markdown(raw_text)
            final_text = pp.cleaned_markdown
            changes_applied = pp.changes_applied

        # Auto-crop detected figure blocks at HD (300-DPI) resolution and link into Markdown
        auto_figs: list[FigureOut] = []
        next_idx = max((int(f.get("index", 0)) for f in retained_figs), default=0) + 1
        hd_w, hd_h = hd_img.size
        if hd_w > 0 and hd_h > 0:
            for blk in blocks:
                if blk.label != "figure" or not blk.bbox or len(blk.bbox) != 4:
                    continue
                bx1, by1, bx2, by2 = blk.bbox
                if bx2 <= bx1 or by2 <= by1:
                    continue
                cx1 = max(0, int(bx1) - 8)
                cy1 = max(0, int(by1) - 8)
                cx2 = min(hd_w, int(bx2) + 8)
                cy2 = min(hd_h, int(by2) + 8)
                if cx2 - cx1 < 12 or cy2 - cy1 < 12:
                    continue
                cropped = hd_img.crop((cx1, cy1, cx2, cy2))
                fig_name = f"page_{page_no}_auto_fig_{next_idx}.png"
                cropped.save(sdir / fig_name, format="PNG")
                fig_url = f"/api/sessions/{session_id}/files/{fig_name}"
                fig = FigureOut(
                    index=next_idx,
                    filename=fig_name,
                    url=fig_url,
                    bbox_norm=[
                        round(cx1 / hd_w, 4),
                        round(cy1 / hd_h, 4),
                        round(cx2 / hd_w, 4),
                        round(cy2 / hd_h, 4),
                    ],
                    width=cropped.width,
                    height=cropped.height,
                )
                auto_figs.append(fig)
                img_md = f"![Hình {next_idx}]({fig_url})"
                if _FIGURE_PLACEHOLDER_RE.search(final_text):
                    final_text = _FIGURE_PLACEHOLDER_RE.sub(img_md, final_text, count=1)
                else:
                    final_text = f"{final_text.rstrip()}\n\n{img_md}".strip()
                next_idx += 1

        overlay = engines.draw_layout_overlay(
            display_img, blocks, scale_from_size=hd_img.size
        )
        layout_name = f"page_{page_no}_layout.png"
        overlay.save(sdir / layout_name, format="PNG")
        layout_url = f"/api/sessions/{session_id}/files/{layout_name}"
        return PageOcrOut(
            page_number=page_no,
            engine=body.engine,
            elapsed_ms=elapsed_ms,
            text=final_text,
            raw_text=raw_text,
            changes_applied=changes_applied,
            layout_image_url=layout_url,
            blocks=blocks,
            auto_cropped_figures=auto_figs,
        )

    out = await asyncio.to_thread(_run)

    for p in meta.get("pages", []):
        if p.get("page_number") == page_no:
            p["layout_image_url"] = out.layout_image_url
            p["blocks"] = [b.model_dump(mode="json") for b in out.blocks]

    meta["figures"] = retained_figs + [f.model_dump(mode="json") for f in out.auto_cropped_figures]
    page_mds = dict(meta.get("page_markdowns") or {})
    page_mds[str(page_no)] = out.text
    meta["page_markdowns"] = page_mds
    ordered_pages = sorted(
        page_mds.keys(),
        key=lambda k: int(k) if k.isdigit() else 999999,
    )
    combined_md = "\n\n".join(page_mds[k] for k in ordered_pages if str(page_mds[k]).strip())
    meta["markdown"] = combined_md
    (sdir / "result.md").write_text(combined_md, encoding="utf-8")

    _save_session_meta(sdir, meta)
    return out


@app.post("/api/sessions/{session_id}/pages/{page_no}/region", response_model=RegionActionOut)
async def process_page_region(
    session_id: str,
    page_no: int,
    body: RegionActionRequest,
) -> RegionActionOut:
    sdir = _session_dir(session_id)
    meta = _load_session_meta(sdir)

    def _run() -> tuple[RegionActionOut, FigureOut | None]:
        started = time.perf_counter()
        hd_img = _ensure_hd_page_image(sdir, meta, page_no)
        cropped = crop_normalized_region(hd_img, body.x1, body.y1, body.x2, body.y2)

        if body.action == "crop_figure":
            existing_figs = list(meta.get("figures") or [])
            next_idx = len(existing_figs) + 1
            fig_name = f"page_{page_no}_fig_{next_idx}.png"
            cropped.save(sdir / fig_name, format="PNG")
            fig_url = f"/api/sessions/{session_id}/files/{fig_name}"
            fig = FigureOut(
                index=next_idx,
                filename=fig_name,
                url=fig_url,
                bbox_norm=[
                    round(body.x1, 4),
                    round(body.y1, 4),
                    round(body.x2, 4),
                    round(body.y2, 4),
                ],
                width=cropped.width,
                height=cropped.height,
            )
            elapsed_ms = int(round((time.perf_counter() - started) * 1000))
            snippet = f"![Hình {next_idx}]({fig_url})"
            return (
                RegionActionOut(
                    action=body.action,
                    page_number=page_no,
                    elapsed_ms=elapsed_ms,
                    markdown_snippet=snippet,
                    figure=fig,
                ),
                fig,
            )

        if body.action == "ocr_formula":
            latex, elapsed_ms = engines.ocr_formula_latex(cropped)
            if not latex:
                snippet = ""
            elif body.formula_display:
                snippet = f"$$\n{latex}\n$$"
            else:
                snippet = f"${latex}$"
            return (
                RegionActionOut(
                    action=body.action,
                    page_number=page_no,
                    elapsed_ms=elapsed_ms,
                    latex=latex,
                    markdown_snippet=snippet,
                ),
                None,
            )

        # body.action == "ocr_text"
        if body.text_engine == "viesvtr_math":
            text, _, elapsed_ms = engines.ocr_text_math_hybrid(cropped)
        elif body.text_engine == "viesvtr":
            text, _, elapsed_ms = engines.ocr_text_viesvtr(cropped)
        elif body.text_engine == "tesseract":
            text, _, elapsed_ms = engines.ocr_text_tesseract(cropped)
        else:
            text, _, elapsed_ms = engines.ocr_text_rapidocr(cropped)
        return (
            RegionActionOut(
                action=body.action,
                page_number=page_no,
                elapsed_ms=elapsed_ms,
                text=text,
                markdown_snippet=text,
            ),
            None,
        )

    try:
        out, new_fig = await asyncio.to_thread(_run)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if new_fig is not None:
        meta.setdefault("figures", []).append(new_fig.model_dump(mode="json"))
        _save_session_meta(sdir, meta)

    return out


@app.post("/api/sessions/{session_id}/postprocess", response_model=PostprocessResponse)
async def postprocess_session_markdown(
    session_id: str, body: PostprocessRequest
) -> PostprocessResponse:
    sdir = _session_dir(session_id)
    meta = _load_session_meta(sdir)
    source_md = body.markdown
    if source_md is None:
        md_file = sdir / "result.md"
        source_md = md_file.read_text(encoding="utf-8") if md_file.is_file() else ""

    opts = PostprocessOptions(**body.options.model_dump())
    result = await asyncio.to_thread(postprocess_ocr_markdown, source_md, opts)

    (sdir / "result.md").write_text(result.cleaned_markdown, encoding="utf-8")
    (sdir / "questions.json").write_text(
        json.dumps(result.questions, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    meta["markdown"] = result.cleaned_markdown
    meta["questions"] = result.questions
    _save_session_meta(sdir, meta)

    return PostprocessResponse(
        session_id=session_id,
        cleaned_markdown=result.cleaned_markdown,
        changes_applied=result.changes_applied,
        warnings=result.warnings,  # type: ignore[arg-type]
        questions=result.questions,  # type: ignore[arg-type]
        stats=result.stats,
        questions_download_url=f"/api/sessions/{session_id}/files/questions.json",
        markdown_download_url=f"/api/sessions/{session_id}/files/result.md",
    )


@app.put("/api/sessions/{session_id}/markdown", response_model=SaveDraftOut)
async def save_markdown_draft(session_id: str, body: SaveDraftRequest) -> SaveDraftOut:
    sdir = _session_dir(session_id)
    meta = _load_session_meta(sdir)
    md_path = sdir / "result.md"
    md_path.write_text(body.markdown, encoding="utf-8")
    meta["markdown"] = body.markdown
    _save_session_meta(sdir, meta)
    return SaveDraftOut(
        session_id=session_id,
        saved_bytes=len(body.markdown.encode("utf-8")),
        markdown_download_url=f"/api/sessions/{session_id}/files/result.md",
        json_download_url=f"/api/sessions/{session_id}/files/session.json",
    )


@app.post("/api/sessions/{session_id}/pages/{page_no}/ai-assist")
async def run_ai_assist(session_id: str, page_no: int, body: AiAssistRequest) -> dict[str, Any]:
    sdir = _session_dir(session_id)
    meta = _load_session_meta(sdir)
    hd_img = await asyncio.to_thread(_ensure_hd_page_image, sdir, meta, page_no)

    if body.mode == "region" and body.bbox_norm and len(body.bbox_norm) == 4:
        target_img = crop_normalized_region(
            hd_img,
            body.bbox_norm[0],
            body.bbox_norm[1],
            body.bbox_norm[2],
            body.bbox_norm[3],
        )
    else:
        target_img = hd_img

    try:
        if body.mode == "region":
            content = await asyncio.to_thread(ai_assist.assist_region, target_img, body.prompt_hint)
        else:
            content = await asyncio.to_thread(ai_assist.assist_page, target_img, body.prompt_hint)
    except NotImplementedError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc

    return {"provider": ai_assist.provider_name, "page_number": page_no, "markdown": content}


@app.get("/api/sessions", response_model=list[SessionSummaryOut])
async def list_sessions() -> list[SessionSummaryOut]:
    root = _runs_root()
    items: list[SessionSummaryOut] = []
    for entry in root.iterdir():
        if not entry.is_dir():
            continue
        meta_path = entry / "session.json"
        if not meta_path.is_file():
            continue
        try:
            raw = json.loads(meta_path.read_text(encoding="utf-8"))
            created_raw = raw.get("created_at")
            created_at = (
                datetime.fromisoformat(created_raw)
                if isinstance(created_raw, str)
                else datetime.fromtimestamp(meta_path.stat().st_mtime, tz=UTC)
            )
            items.append(
                SessionSummaryOut(
                    session_id=str(raw.get("session_id") or entry.name),
                    filename=str(raw.get("filename") or "unknown"),
                    created_at=created_at,
                    loaded_pages=list(raw.get("loaded_pages") or []),
                    elapsed_ms=int(raw.get("elapsed_ms") or 0),
                )
            )
        except Exception:
            continue
    items.sort(key=lambda s: s.created_at, reverse=True)
    return items[:30]


@app.get("/api/sessions/{session_id}/files/{filename}")
async def get_session_file(session_id: str, filename: str) -> FileResponse:
    sdir = _session_dir(session_id).resolve()
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Tên tệp không hợp lệ.")
    target = (sdir / filename).resolve()
    if not target.is_relative_to(sdir):
        raise HTTPException(status_code=400, detail="Đường dẫn tệp không hợp lệ.")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp.")
    return FileResponse(target)


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str) -> dict[str, str]:
    sdir = _session_dir(session_id)
    shutil.rmtree(sdir, ignore_errors=True)
    return {"status": "deleted", "session_id": session_id}

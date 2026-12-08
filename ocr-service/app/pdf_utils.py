"""PDF and image inspection, normalization, rendering, and normalized region cropping helpers."""

from __future__ import annotations

import io
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageFilter, ImageOps

ALLOWED_IMAGE_EXTS: set[str] = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


@dataclass(slots=True)
class RenderedPage:
    page_number: int
    image: Image.Image
    width: int
    height: int


def composite_white_bg(img: Image.Image) -> Image.Image:
    """Flatten RGBA/LA/palette transparency onto a crisp white RGB background."""
    if img.mode == "P":
        img = img.convert("RGBA")
    if img.mode in ("RGBA", "LA"):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[3])
        return bg
    return img.convert("RGB")


def normalize_image_for_ocr(
    img: Image.Image,
    *,
    min_width: int = 1200,
    max_scale: float = 2.5,
    sharpen: bool = True,
) -> Image.Image:
    """Composite onto white background and upscale low-resolution screenshots cleanly for OCR."""
    rgb = composite_white_bg(img)
    if min_width > 0 and rgb.width > 0 and rgb.width < min_width:
        scale = min(max_scale, min_width / float(rgb.width))
        if scale > 1.05:
            new_w = max(1, int(round(rgb.width * scale)))
            new_h = max(1, int(round(rgb.height * scale)))
            rgb = rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)
            if sharpen:
                rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.0, percent=120, threshold=3))
    return rgb


def parse_page_range(spec: str | None, total_pages: int, max_pages: int) -> list[int]:
    """Parse a page selector string like '1', '1-3', '1,3,5-7' into 1-based page numbers."""
    if total_pages < 1:
        raise ValueError("Tệp không có trang nào hợp lệ.")

    cleaned = (spec or "").strip()
    if not cleaned:
        default_end = min(total_pages, 2, max_pages)
        return list(range(1, default_end + 1))

    pages: list[int] = []
    seen: set[int] = set()

    for raw_part in cleaned.split(","):
        part = raw_part.strip()
        if not part:
            continue
        if "-" in part:
            bounds = part.split("-")
            if len(bounds) != 2 or not bounds[0].strip() or not bounds[1].strip():
                raise ValueError(f"Khoảng trang không hợp lệ: '{part}'.")
            try:
                start = int(bounds[0].strip())
                end = int(bounds[1].strip())
            except ValueError as exc:
                raise ValueError(f"Số trang không hợp lệ trong '{part}'.") from exc
            if start < 1 or end < start or end > total_pages:
                raise ValueError(
                    f"Khoảng trang '{part}' nằm ngoài giới hạn 1..{total_pages}."
                )
            for page_no in range(start, end + 1):
                if page_no not in seen:
                    seen.add(page_no)
                    pages.append(page_no)
        else:
            try:
                page_no = int(part)
            except ValueError as exc:
                raise ValueError(f"Số trang không hợp lệ: '{part}'.") from exc
            if page_no < 1 or page_no > total_pages:
                raise ValueError(
                    f"Trang {page_no} nằm ngoài giới hạn 1..{total_pages}."
                )
            if page_no not in seen:
                seen.add(page_no)
                pages.append(page_no)

    if not pages:
        raise ValueError("Danh sách trang cần xử lý đang trống.")
    if len(pages) > max_pages:
        raise ValueError(
            f"Chỉ cho phép tối đa {max_pages} trang mỗi lần mở (bạn chọn {len(pages)} trang)."
        )
    return pages


def inspect_upload(data: bytes, filename: str) -> dict:
    """Inspect uploaded PDF or image bytes without running OCR."""
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        pdf = pdfium.PdfDocument(data)
        try:
            total_pages = len(pdf)
            if total_pages < 1:
                raise ValueError("Tệp PDF không có trang nào.")
            page = pdf[0]
            try:
                width = int(round(page.get_width()))
                height = int(round(page.get_height()))
            finally:
                page.close()
        finally:
            pdf.close()
        suggested_end = min(total_pages, 2)
        suggested_pages = "1" if suggested_end == 1 else f"1-{suggested_end}"
        return {
            "filename": filename,
            "file_type": "pdf",
            "total_pages": total_pages,
            "width": width,
            "height": height,
            "size_bytes": len(data),
            "suggested_pages": suggested_pages,
        }

    if ext in ALLOWED_IMAGE_EXTS:
        with Image.open(io.BytesIO(data)) as raw_img:
            img = ImageOps.exif_transpose(raw_img)
            width, height = img.size
        return {
            "filename": filename,
            "file_type": "image",
            "total_pages": 1,
            "width": int(width),
            "height": int(height),
            "size_bytes": len(data),
            "suggested_pages": "1",
        }

    raise ValueError(
        f"Định dạng tệp '{ext or '(không có đuôi)'}' chưa được hỗ trợ. Hãy dùng PDF hoặc PNG/JPG/WebP."
    )


def iter_render_pdf_pages(
    pdf_bytes: bytes, page_numbers: list[int], dpi: int
) -> Iterator[tuple[int, RenderedPage]]:
    """Stream selected 1-based PDF pages one-by-one into RGB Pillow images to cap RAM usage."""
    pdf = pdfium.PdfDocument(pdf_bytes)
    scale = dpi / 72.0
    try:
        total_pages = len(pdf)
        for page_no in page_numbers:
            if page_no < 1 or page_no > total_pages:
                raise ValueError(
                    f"Trang {page_no} nằm ngoài giới hạn 1..{total_pages}."
                )
            page = pdf[page_no - 1]
            bitmap = None
            try:
                bitmap = page.render(scale=scale)
                pil_img = composite_white_bg(bitmap.to_pil())
            finally:
                if bitmap is not None and hasattr(bitmap, "close"):
                    bitmap.close()
                page.close()
            yield (
                total_pages,
                RenderedPage(
                    page_number=page_no,
                    image=pil_img,
                    width=pil_img.width,
                    height=pil_img.height,
                ),
            )
    finally:
        pdf.close()


def render_pdf_pages(
    pdf_bytes: bytes, page_numbers: list[int], dpi: int
) -> tuple[int, list[RenderedPage]]:
    """Render selected 1-based PDF pages into RGB Pillow images at the given DPI."""
    total_pages = 0
    rendered: list[RenderedPage] = []
    for total, rp in iter_render_pdf_pages(pdf_bytes, page_numbers, dpi):
        total_pages = total
        rendered.append(rp)
    return total_pages, rendered


def load_image_as_page(img_bytes: bytes, max_edge_px: int) -> RenderedPage:
    """Load an uploaded image onto a white RGB canvas, resizing down only if oversized."""
    with Image.open(io.BytesIO(img_bytes)) as raw_img:
        img = composite_white_bg(ImageOps.exif_transpose(raw_img))

    longest = max(img.width, img.height)
    if max_edge_px > 0 and longest > max_edge_px:
        ratio = max_edge_px / float(longest)
        new_size = (
            max(1, int(round(img.width * ratio))),
            max(1, int(round(img.height * ratio))),
        )
        img = img.resize(new_size, Image.Resampling.LANCZOS)

    return RenderedPage(
        page_number=1,
        image=img,
        width=img.width,
        height=img.height,
    )


def crop_normalized_region(
    img: Image.Image, x1: float, y1: float, x2: float, y2: float
) -> Image.Image:
    """Crop a region defined by normalized [0.0..1.0] coordinates from an image."""
    w, h = img.size
    left = max(0, min(w - 1, int(round(x1 * w))))
    top = max(0, min(h - 1, int(round(y1 * h))))
    right = max(left + 1, min(w, int(round(x2 * w))))
    bottom = max(top + 1, min(h, int(round(y2 * h))))

    if (right - left) < 4 or (bottom - top) < 4:
        raise ValueError("Vùng chọn quá nhỏ (tối thiểu 4×4 pixel).")

    return composite_white_bg(img.crop((left, top, right, bottom)))

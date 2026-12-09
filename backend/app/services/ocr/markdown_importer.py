"""Convert OCR Markdown + cropped figure assets into CV 7991 ingestion drafts."""

from __future__ import annotations

import hashlib
import io
import mimetypes
import re
from typing import Any

from PIL import Image

from app.services.ingestion.docx_reader import (
    ExtractedImage,
    ParagraphNode,
    RunSegment,
    TableCellNode,
    TableNode,
)
from app.services.ingestion.matcher import (
    ParsedImportResult,
    ParsedQuestionDraft,
    _build_summary,
    _reconcile_exam,
)
from app.services.ingestion.qa_validator import (
    DEFAULT_CV_7991_PROFILE,
    validate_exam_section_points,
)
from app.services.ingestion.segmenter import (
    _ANSWER_KEY_HDR_RE,
    _BAI_PREFIX_RE,
    _QUESTION_RE,
    _SHORT_ANS_LINE_RE,
    _SOLUTION_HDR_RE,
    _SOLUTION_START_RE,
    detect_part_header,
    extract_answer_keys_from_nodes,
    extract_combined_streams,
    extract_exam_stream,
    extract_solution_stream,
)

_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_MD_TABLE_SEP_RE = re.compile(r"^\|?(?:\s*:?-{2,}:?\s*\|)+\s*$")
_STRUCTURAL_BOLD_RE = re.compile(
    r"^\s*(?:#{1,4}\s*)?(?:\*{1,2})?\s*((?:PHẦN|ĐỀ\s*SỐ|ĐÁP\s*ÁN|LỜI\s*GIẢI|TỰ\s*LUẬN|[IVX]+\.\s*TỰ\s*LUẬN|B\.\s*TỰ\s*LUẬN|Câu\s+\d+|Bài\s+\d+|[A-D]\.|[a-f][\)\.]|\d+[\)\.]|Đáp\s*số\s*:).*?)\s*(?:\*{1,2})?\s*$"
)
_COMPACT_MCQ_CELL_RE = re.compile(r"^\s*(\d+)\s*[\.:]\s*([A-D])\s*$")
_PREFIXED_QNUM_RE = re.compile(r"^\s*Câu\s+(\d+)\s*$", re.IGNORECASE)

_EXT_TO_MIME = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
    "svg": "image/svg+xml",
}


def extract_referenced_image_filenames(markdown: str) -> list[str]:
    """Return ordered unique image filenames referenced in OCR Markdown."""
    seen: set[str] = set()
    names: list[str] = []
    for m in _MD_IMAGE_RE.finditer(markdown or ""):
        url = m.group(2).strip()
        fname = url.rsplit("/", 1)[-1].split("?", 1)[0].strip()
        if fname and fname not in seen:
            seen.add(fname)
            names.append(fname)
    return names


def extract_referenced_media_keys(markdown: str) -> list[str]:
    """Return ordered unique `/media/<storage_key>` keys referenced in Markdown."""
    seen: set[str] = set()
    keys: list[str] = []
    for m in _MD_IMAGE_RE.finditer(markdown or ""):
        url = m.group(2).strip().split("?", 1)[0].split("#", 1)[0]
        if "/media/" not in url:
            continue
        key = url.split("/media/", 1)[1].lstrip("/")
        if key and key not in seen:
            seen.add(key)
            keys.append(key)
    return keys


def _build_extracted_images(
    image_blobs: dict[str, bytes],
) -> tuple[dict[str, ExtractedImage], dict[str, str]]:
    images_by_sha: dict[str, ExtractedImage] = {}
    name_to_sha: dict[str, str] = {}

    for fname, raw in image_blobs.items():
        if not raw:
            continue
        ext = fname.rsplit(".", 1)[-1].lower() if "." in fname else "png"
        if ext not in _EXT_TO_MIME:
            ext = "png"
        mime = _EXT_TO_MIME.get(ext, mimetypes.guess_type(fname)[0] or "image/png")
        sha = hashlib.sha256(raw).hexdigest()
        width_px: int | None = None
        height_px: int | None = None
        if ext != "svg":
            try:
                with Image.open(io.BytesIO(raw)) as pil_img:
                    width_px, height_px = pil_img.size
            except Exception:
                width_px, height_px = None, None
        images_by_sha.setdefault(
            sha,
            ExtractedImage(
                sha256=sha,
                ext=ext,
                mime_type=mime,
                data=raw,
                byte_size=len(raw),
                width_px=width_px,
                height_px=height_px,
            ),
        )
        name_to_sha[fname] = sha
        clean_key = fname.split("?", 1)[0].split("#", 1)[0]
        if "/media/" in clean_key:
            media_key = clean_key.split("/media/", 1)[1].lstrip("/")
            name_to_sha[media_key] = sha
            name_to_sha[f"/media/{media_key}"] = sha
        base_name = clean_key.rsplit("/", 1)[-1]
        if base_name:
            name_to_sha.setdefault(base_name, sha)

    return images_by_sha, name_to_sha


def _split_md_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _make_paragraph(
    raw_line: str,
    name_to_sha: dict[str, str],
    *,
    is_display_math: bool = False,
) -> ParagraphNode | None:
    line = raw_line.strip()
    if not line:
        return None

    shas: list[str] = []
    segments: list[RunSegment] = []

    def _replace_img(match: re.Match[str]) -> str:
        url = match.group(2).strip()
        url_clean = url.split("?", 1)[0].split("#", 1)[0]
        media_key = url_clean.split("/media/", 1)[1].lstrip("/") if "/media/" in url_clean else ""
        fname = url_clean.rsplit("/", 1)[-1].strip()
        sha = (
            name_to_sha.get(url_clean)
            or (name_to_sha.get(media_key) if media_key else None)
            or name_to_sha.get(fname)
        )
        if sha:
            if sha not in shas:
                shas.append(sha)
            segments.append(RunSegment(kind="image", image_sha256=sha))
            return " "
        return match.group(0)

    cleaned = _MD_IMAGE_RE.sub(_replace_img, line).strip()
    if not is_display_math:
        cleaned = re.sub(
            r"^\s*\*{1,2}\s*((?:PHẦN|ĐỀ\s*SỐ|ĐÁP\s*ÁN|LỜI\s*GIẢI|TỰ\s*LUẬN|Câu\s+\d+[\.:]?|Bài\s+\d+[\.:]?|[A-D]\.|[a-f][\)\.]|\d+[\)\.])\s*)\*{1,2}\s*",
            r"\1 ",
            cleaned,
        ).strip()
        m_struct = _STRUCTURAL_BOLD_RE.match(cleaned)
        if m_struct:
            cleaned = m_struct.group(1).strip()
        if cleaned.isupper() and re.match(
            r"^(?:ĐÁP\s*ÁN|LỜI\s*GIẢI(?:\s+CHI\s*TIẾT)?)(?:\s+ĐỀ\s*SỐ\s*\d+)?\s*[.:]+$",
            cleaned,
        ):
            cleaned = cleaned.rstrip(".:").strip()
    cleaned = _escape_percent_in_math(cleaned)

    if cleaned:
        segments.insert(
            0,
            RunSegment(
                kind="math" if is_display_math else "text",
                text=cleaned,
                latex=cleaned if is_display_math else "",
                is_display_math=is_display_math,
            ),
        )

    if not cleaned and not shas:
        return None

    plain = re.sub(r"\$\$|\$", "", cleaned).strip()
    return ParagraphNode(
        segments=segments,
        text=cleaned,
        plain_text=plain,
        image_sha256s=shas,
    )


def _split_inline_solutions(
    nodes: list[ParagraphNode | TableNode],
) -> tuple[list[ParagraphNode | TableNode], list[ParagraphNode | TableNode]]:
    """Split inline 'Lời giải.' / 'Đáp số:' tails inside single-stream OCR markdown."""
    exam_nodes: list[ParagraphNode | TableNode] = []
    sol_nodes: list[ParagraphNode | TableNode] = []
    current_part: str | None = None
    last_q_header: ParagraphNode | None = None
    in_inline_sol = False

    def ensure_sol_headers() -> None:
        if current_part:
            sol_nodes.append(
                ParagraphNode(
                    segments=[RunSegment(kind="text", text=f"PHẦN {current_part}.")],
                    text=f"PHẦN {current_part}.",
                    plain_text=f"PHẦN {current_part}.",
                )
            )
        if last_q_header is not None:
            sol_nodes.append(last_q_header)

    for node in nodes:
        if isinstance(node, TableNode):
            (sol_nodes if in_inline_sol else exam_nodes).append(node)
            continue

        plain = node.plain_text.strip()
        detected_part = detect_part_header(plain)
        if detected_part:
            in_inline_sol = False
            current_part = detected_part
            last_q_header = None
            exam_nodes.append(node)
            continue

        m_q = _QUESTION_RE.match(plain)
        if m_q:
            in_inline_sol = False
            hdr_word = "Bài" if _BAI_PREFIX_RE.match(plain) else "Câu"
            q_hdr = f"{hdr_word} {m_q.group(1)}."
            last_q_header = ParagraphNode(
                segments=[RunSegment(kind="text", text=q_hdr)],
                text=q_hdr,
                plain_text=q_hdr,
            )
            exam_nodes.append(node)
            continue

        if _SHORT_ANS_LINE_RE.match(plain) or _SOLUTION_START_RE.match(node.text.strip()):
            if not in_inline_sol:
                ensure_sol_headers()
                in_inline_sol = True
            sol_nodes.append(node)
            continue

        (sol_nodes if in_inline_sol else exam_nodes).append(node)

    return exam_nodes, sol_nodes


def _count_unescaped_double_dollars(text: str) -> int:
    """Count unescaped '$$' tokens in text."""
    count = 0
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "\\":
            i += 2
            continue
        if text[i : i + 2] == "$$":
            count += 1
            i += 2
            continue
        i += 1
    return count


def _is_structural_boundary_line(raw: str) -> bool:
    """Return True if a line marks a section, question, answer-key, or solution header."""
    cleaned = raw.strip()
    if not cleaned:
        return False
    cleaned = re.sub(r"^\s*(?:#{1,4}\s*)?", "", cleaned)
    cleaned = re.sub(
        r"^\s*\*{1,2}\s*((?:PHẦN|ĐỀ\s*SỐ|ĐÁP\s*ÁN|LỜI\s*GIẢI|TỰ\s*LUẬN|Câu\s+\d+[\.:]?|Bài\s+\d+[\.:]?)\s*)\*{1,2}\s*",
        r"\1 ",
        cleaned,
    ).strip()
    cleaned = re.sub(r"^\*{1,2}(.+?)\*{1,2}$", r"\1", cleaned).strip()
    plain = re.sub(r"\$\$|\$", "", cleaned).strip()
    if not plain:
        return False
    return bool(
        detect_part_header(plain)
        or _QUESTION_RE.match(plain)
        or _ANSWER_KEY_HDR_RE.match(plain)
        or _SOLUTION_HDR_RE.match(plain)
    )


def _escape_percent_in_math(text: str) -> str:
    """Escape unescaped '%' inside $...$ and $$...$$ so KaTeX/LaTeX never comments out math."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_math: str | None = None
    while i < n:
        ch = text[i]
        if ch == "\\":
            out.append(text[i : i + 2])
            i += 2
            continue
        if text[i : i + 2] == "$$":
            if in_math == "$$":
                in_math = None
            elif in_math is None:
                in_math = "$$"
            out.append("$$")
            i += 2
            continue
        if ch == "$":
            if in_math == "$":
                in_math = None
            elif in_math is None:
                in_math = "$"
            out.append("$")
            i += 1
            continue
        if ch == "%" and in_math is not None:
            out.append(r"\%")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def markdown_to_doc_nodes(
    markdown: str,
    name_to_sha: dict[str, str],
) -> tuple[list[ParagraphNode | TableNode], int]:
    """Parse OCR Markdown into ordered ParagraphNode/TableNode sequence."""
    cleaned_md = _COMMENT_RE.sub("", markdown or "")
    lines = cleaned_md.splitlines()
    nodes: list[ParagraphNode | TableNode] = []
    math_count = len(re.findall(r"(?<!\\)\$[^$\n]+?\$|\$\$[\s\S]+?\$\$", cleaned_md))

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i].rstrip()
        stripped = line.strip()
        if not stripped:
            i += 1
            continue

        # Case A: Line ends with trailing opening '$$' after prefix text (e.g. 'Độ dài (m)   $$')
        if (
            not stripped.startswith("$$")
            and stripped.endswith("$$")
            and _count_unescaped_double_dollars(stripped) % 2 == 1
        ):
            prefix = stripped[:-2].rstrip()
            if prefix:
                p_prefix = _make_paragraph(prefix, name_to_sha)
                if p_prefix:
                    nodes.append(p_prefix)
            close_j: int | None = None
            j = i + 1
            while j < n:
                nxt = lines[j].strip()
                if _is_structural_boundary_line(nxt):
                    break
                if _count_unescaped_double_dollars(nxt) >= 1:
                    close_j = j
                    break
                j += 1
            if close_j is not None:
                math_lines = ["$$"] + [lines[k].strip() for k in range(i + 1, close_j + 1)]
                if not math_lines[-1].endswith("$$"):
                    math_lines.append("$$")
                p_math = _make_paragraph("\n".join(math_lines), name_to_sha, is_display_math=True)
                if p_math:
                    nodes.append(p_math)
                i = close_j + 1
                continue
            i += 1
            continue

        # Case B: Multi-line or single-line display math $$ ... $$
        if stripped.startswith("$$"):
            if (
                stripped.endswith("$$")
                and len(stripped) > 4
                and _count_unescaped_double_dollars(stripped) % 2 == 0
            ):
                p = _make_paragraph(stripped, name_to_sha, is_display_math=True)
                if p:
                    nodes.append(p)
                i += 1
                continue
            close_j = None
            j = i + 1
            while j < n:
                nxt = lines[j].strip()
                if _is_structural_boundary_line(nxt):
                    break
                if _count_unescaped_double_dollars(nxt) >= 1:
                    close_j = j
                    break
                j += 1
            if close_j is not None:
                math_lines = [lines[k].strip() for k in range(i, close_j + 1)]
                p = _make_paragraph("\n".join(math_lines), name_to_sha, is_display_math=True)
                if p:
                    nodes.append(p)
                i = close_j + 1
                continue
            if stripped != "$$":
                fallback_line = stripped.lstrip("$").strip()
                if fallback_line:
                    p = _make_paragraph(fallback_line, name_to_sha)
                    if p:
                        nodes.append(p)
            i += 1
            continue

        # Markdown pipe table (header | ... | followed by | --- | separator)
        if "|" in stripped and i + 1 < n and _MD_TABLE_SEP_RE.match(lines[i + 1].strip()):
            raw_rows: list[list[str]] = [_split_md_row(stripped)]
            j = i + 2
            while j < n and "|" in lines[j] and not _MD_TABLE_SEP_RE.match(lines[j].strip()):
                raw_rows.append(_split_md_row(lines[j]))
                j += 1
            max_cols = max((len(r) for r in raw_rows), default=0)
            if max_cols >= 2:
                # Normalize compact OCR answer-key grids ('| 1. A | 2. B |' or '| Câu 1 | Đ | Đ |')
                flat_cells = [
                    re.sub(r"\$", "", c).strip() for r in raw_rows for c in r if c.strip()
                ]
                if flat_cells and all(_COMPACT_MCQ_CELL_RE.match(c) for c in flat_cells):
                    norm_rows: list[list[str]] = [["Câu", "Chọn"]]
                    for cell in flat_cells:
                        mc = _COMPACT_MCQ_CELL_RE.match(cell)
                        if mc:
                            norm_rows.append([mc.group(1), mc.group(2)])
                    raw_rows = norm_rows
                    max_cols = 2
                elif raw_rows[0] and raw_rows[0][0].strip().lower().startswith("câu"):
                    for r_idx in range(1, len(raw_rows)):
                        if raw_rows[r_idx]:
                            mq = _PREFIXED_QNUM_RE.match(raw_rows[r_idx][0])
                            if mq:
                                raw_rows[r_idx][0] = mq.group(1)

                table_rows: list[list[TableCellNode]] = []
                plain_rows: list[str] = []
                for row in raw_rows:
                    padded = row + [""] * (max_cols - len(row))
                    cells: list[TableCellNode] = []
                    for cell_txt in padded:
                        cell_p = ParagraphNode(
                            segments=[RunSegment(kind="text", text=cell_txt)] if cell_txt else [],
                            text=cell_txt,
                            plain_text=re.sub(r"\$\$|\$", "", cell_txt).strip(),
                        )
                        cells.append(
                            TableCellNode(
                                paragraphs=[cell_p] if cell_txt else [],
                                text=cell_txt,
                                plain_text=cell_p.plain_text,
                            )
                        )
                    table_rows.append(cells)
                    plain_rows.append(" | ".join(padded))
                nodes.append(TableNode(rows=table_rows, plain_text="\n".join(plain_rows)))
                i = j
                continue

        p = _make_paragraph(stripped, name_to_sha, is_display_math=False)
        if p:
            nodes.append(p)
        i += 1

    return nodes, math_count


def parse_ocr_markdown_to_import_result(
    markdown: str,
    *,
    image_blobs: dict[str, bytes] | None = None,
    validation_profile: dict[str, Any] | None = None,
    scoring_policy: dict[str, Any] | None = None,
) -> ParsedImportResult:
    """Parse OCR Markdown + cropped figures into CV 7991 ParsedImportResult."""
    prof = {**DEFAULT_CV_7991_PROFILE, **(validation_profile or {})}
    images_by_sha, name_to_sha = _build_extracted_images(image_blobs or {})
    nodes, math_count = markdown_to_doc_nodes(markdown, name_to_sha)
    bundles = extract_combined_streams(nodes)

    all_items: list[ParsedQuestionDraft] = []
    for bundle in bundles:
        exam_nodes = bundle.exam_nodes
        sol_nodes = bundle.solution_nodes
        if not sol_nodes and exam_nodes:
            exam_nodes, inline_sol_nodes = _split_inline_solutions(exam_nodes)
            sol_nodes = inline_sol_nodes

        exam_qs = extract_exam_stream(exam_nodes, exam_index=bundle.exam_index)
        ak = extract_answer_keys_from_nodes(bundle.answer_key_nodes)
        sol_qs, embedded_ak = extract_solution_stream(sol_nodes, exam_index=bundle.exam_index)
        merged_ak = {**embedded_ak, **ak}
        items = _reconcile_exam(
            bundle.exam_index,
            exam_qs,
            merged_ak,
            sol_qs,
            prof,
            start_item_index=len(all_items),
        )
        all_items.extend(items)

    section_warnings = validate_exam_section_points(all_items, scoring_policy)
    summary = _build_summary(
        all_items,
        len(images_by_sha),
        len(images_by_sha),
        math_count,
        section_warnings=section_warnings,
    )
    return ParsedImportResult(
        items=all_items,
        images=images_by_sha,
        drawing_count=len(images_by_sha),
        omath_count=math_count,
        summary=summary,
    )

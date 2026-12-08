"""Digital PDF hybrid extractor: PDF vector baseline spans + OpenCV figure mask + 300-DPI MFR-1.5."""

from __future__ import annotations

import ctypes
import re
import time
from typing import TYPE_CHECKING, Any

import numpy as np
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from PIL import Image

from app.figure_detector import (
    detect_figure_and_table_regions,
    is_figure_halo_label,
    strip_table_border_lines,
)
from app.schemas import BlockOut

if TYPE_CHECKING:
    from app.engines import LightweightOcrEngines

_VIET_DIACRITIC_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
    r"ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬĐÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ]"
)
_PURE_PROSE_STOPWORDS_RE = re.compile(
    r"^(?:là|và|của|có|tại|với|trong|trên|cho|bằng|theo|khi|để|nếu|thì|vậy|hay|hoặc|nên|vì|ta|được|suy\s+ra|đồ\s+thị|hàm\s+số|khoảng|giá\s+trị)$",
    re.IGNORECASE,
)
_CTRL_CHAR_RE = re.compile(r"[\x00-\x1f]")
_MATH_UNICODE_MAP = {
    "−": "-",
    "–": "-",
    "·": r" \cdot ",
    "×": r" \times ",
    "÷": r" \div ",
    "≤": r" \le ",
    "≥": r" \ge ",
    "≠": r" \ne ",
    "≈": r" \approx ",
    "∞": r"\infty",
    "±": r" \pm ",
    "⇒": r" \Rightarrow ",
    "⇔": r" \Leftrightarrow ",
    "→": r" \to ",
    "∈": r" \in ",
    "∉": r" \notin ",
    "⊂": r" \subset ",
    "∪": r" \cup ",
    "∩": r" \cap ",
    "∅": r"\emptyset",
    "∀": r"\forall ",
    "∃": r"\exists ",
    "∆": r"\Delta ",
    "Δ": r"\Delta ",
    "π": r"\pi",
    "α": r"\alpha",
    "β": r"\beta",
    "γ": r"\gamma",
    "φ": r"\varphi",
    "θ": r"\theta",
    "′": "'",
    "″": "''",
    "◦": r"^{\circ}",
    "°": r"^{\circ}",
}
_TWO_D_HINT_RE = re.compile(r"[√∫∑∏−→]|\\frac|\\vec|\\sqrt|\x0c")


def is_digital_pdf_page(pdf_bytes: bytes, page_no: int) -> bool:
    """Return True if the 1-based PDF page has a usable Unicode embedded text layer."""
    pdf = pdfium.PdfDocument(pdf_bytes)
    try:
        if page_no < 1 or page_no > len(pdf):
            return False
        page = pdf[page_no - 1]
        try:
            tp = page.get_textpage()
            try:
                if tp.count_chars() < 30:
                    return False
                raw_txt = tp.get_text_range()
            finally:
                tp.close()
        finally:
            page.close()
    finally:
        pdf.close()

    non_ws = [ch for ch in raw_txt if not ch.isspace()]
    if len(non_ws) < 20:
        return False
    valid = sum(
        1
        for ch in non_ws
        if ch.isalnum() or ch in ".,;:!?+-*/=()[]{}<>%°◦′″−·×÷≤≥≠≈∞±∈∪∩⇒⇔→_'\""
    )
    return (valid / float(len(non_ws))) >= 0.70


def _extract_pdf_primitives(
    pdf_bytes: bytes,
    page_no: int,
    img_w: int,
    img_h: int,
) -> tuple[list[dict[str, Any]], list[list[int]]]:
    """Extract PDF text spans (with exact typographic baseline_y) and horizontal rules."""
    pdf = pdfium.PdfDocument(pdf_bytes)
    text_spans: list[dict[str, Any]] = []
    hbar_boxes: list[list[int]] = []

    try:
        page = pdf[page_no - 1]
        try:
            pw = float(page.get_width() or 1.0)
            ph = float(page.get_height() or 1.0)
            sx = img_w / pw
            sy = img_h / ph
            tp = page.get_textpage()
            try:
                for obj in page.get_objects():
                    if obj.type == 2:
                        l, b, r, t = obj.get_bounds()
                        x1 = max(0, min(img_w, int(round(l * sx))))
                        y1 = max(0, min(img_h, int(round((ph - t) * sy))))
                        x2 = max(0, min(img_w, int(round(r * sx))))
                        y2 = max(0, min(img_h, int(round((ph - b) * sy))))
                        bw_px = x2 - x1
                        bh_px = y2 - y1
                        if 8 <= bw_px <= int(img_w * 0.45) and 0 <= bh_px <= 5:
                            hbar_boxes.append([x1, y1, x2, y2])
                        continue

                    if obj.type != 1:
                        continue

                    l, b, r, t = obj.get_bounds()
                    fs = ctypes.c_float()
                    pdfium_c.FPDFTextObj_GetFontSize(obj.raw, ctypes.byref(fs))
                    font_size = float(fs.value or 12.0)

                    fs_mat = pdfium_c.FS_MATRIX()
                    pdfium_c.FPDFPageObj_GetMatrix(obj.raw, ctypes.byref(fs_mat))

                    nchars = pdfium_c.FPDFTextObj_GetText(obj.raw, tp.raw, None, 0)
                    if nchars > 0:
                        buf = (ctypes.c_ushort * nchars)()
                        pdfium_c.FPDFTextObj_GetText(obj.raw, tp.raw, buf, nchars)
                        txt = bytes(buf).decode("utf-16-le", errors="replace").rstrip("\x00")
                    else:
                        txt = ""

                    x1 = max(0, min(img_w, int(round(l * sx))))
                    y1 = max(0, min(img_h, int(round((ph - t) * sy))))
                    x2 = max(0, min(img_w, int(round(r * sx))))
                    y2 = max(0, min(img_h, int(round((ph - b) * sy))))
                    if x2 <= x1 or y2 <= y1:
                        continue

                    is_rotated = abs(float(fs_mat.b)) > 0.12 or abs(float(fs_mat.c)) > 0.12
                    if is_rotated:
                        continue
                    if "Iris Math" in txt:
                        continue
                    if "Trương Trần Thu Thủy" in txt and y1 < int(img_h * 0.065):
                        continue
                    if y1 > int(img_h * 0.925) and (
                        "thpt.irismath.com" in txt
                        or "Bộ đề ôn tập" in txt
                        or re.search(r"\bTrang\s+\d+\b", txt)
                    ):
                        continue

                    if not txt and 2 <= (x2 - x1) <= 14 and 18 <= (y2 - y1) <= 80:
                        txt = "\x00"

                    if not txt.strip() and not _CTRL_CHAR_RE.search(txt):
                        continue

                    baseline_y = (ph - float(fs_mat.f)) * sy
                    text_spans.append(
                        {
                            "bbox": [x1, y1, x2, y2],
                            "text": txt,
                            "fs": font_size,
                            "cy": (y1 + y2) / 2.0,
                            "baseline_y": baseline_y,
                            "has_ctrl": bool(_CTRL_CHAR_RE.search(txt)),
                        }
                    )
            finally:
                tp.close()
        finally:
            page.close()
    finally:
        pdf.close()

    return text_spans, hbar_boxes


def _clean_prose_text(raw: str) -> str:
    txt = raw.replace("\x00", "(").replace("\x01", ")")
    txt = txt.replace("\x10", "(").replace("\x11", ")").replace("\x12", "(").replace("\x13", ")")
    txt = re.sub(r"[\x00-\x1f]", "", txt)
    txt = txt.replace("\u00a0", " ")
    return txt


def _map_flat_math_spans(spans: list[dict[str, Any]]) -> str:
    """Convert guaranteed 1D inline PDF math spans into clean LaTeX."""
    ordered = sorted(spans, key=lambda s: s["bbox"][0])
    pieces: list[str] = []
    for idx, sp in enumerate(ordered):
        raw = sp["text"].strip()
        if not raw:
            continue
        mapped_chars = [_MATH_UNICODE_MAP.get(ch, ch) for ch in raw]
        chunk = "".join(mapped_chars).strip()
        if not chunk:
            continue
        if idx > 0 and pieces:
            prev = ordered[idx - 1]
            gap = sp["bbox"][0] - prev["bbox"][2]
            if gap > 2 and not chunk.startswith(("^", "_", ")", "]", ",", ";", ".", ":")):
                pieces.append(" ")
        pieces.append(chunk)
    out = "".join(pieces)
    out = re.sub(r"=\s*0?\u0338", r"\\ne 0", out).replace("\u0338", "")
    out = re.sub(r"\s{2,}", " ", out).strip()
    out = re.sub(r"\(\s+", "(", out)
    out = re.sub(r"\s+\)", ")", out)
    out = re.sub(r"\s+([,;:])", r"\1", out)
    out = re.sub(r"(?<=\d)\s+(?=\d{3}\b)", "", out)
    out = re.sub(r"\s*\.\s*$", "", out)
    return out


def _span_overlaps(a: list[int], b: list[int], min_ratio: float = 0.40) -> bool:
    iw = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    ih = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    if iw <= 0 or ih <= 0:
        return False
    area_a = max(1, (a[2] - a[0]) * (a[3] - a[1]))
    return (iw * ih) / float(area_a) >= min_ratio


def _is_pure_vietnamese_prose_span(sp: dict[str, Any]) -> bool:
    txt = _clean_prose_text(sp["text"]).strip()
    if not txt:
        return False
    if _VIET_DIACRITIC_RE.search(txt):
        return True
    if _PURE_PROSE_STOPWORDS_RE.match(txt):
        return True
    if re.match(r"^(?:Câu|Bài|PHẦN)\b", txt):
        return True
    if re.match(r"^(?:[A-D]\.|[a-d]\))\s*$", txt):
        return True
    return False


def _cluster_by_baseline(items: list[dict[str, Any]], tol_px: float) -> list[dict[str, Any]]:
    """Two-pass clustering: normal-size spans first, then attach small sup/sub/prime spans."""
    normal_items = sorted([it for it in items if it.get("fs", 12.0) > 9.5], key=lambda x: (x["baseline_y"], x["bbox"][0]))
    sup_items = sorted([it for it in items if it.get("fs", 12.0) <= 9.5], key=lambda x: (x["baseline_y"], x["bbox"][0]))
    rows: list[dict[str, Any]] = []

    for it in normal_items:
        by = float(it["baseline_y"])
        best_r = None
        best_d = 1e9
        for r in rows:
            d = abs(by - r["by"])
            if d <= tol_px and d < best_d:
                best_d = d
                best_r = r
        if best_r is not None:
            best_r["items"].append(it)
            best_r["y1"] = min(best_r["y1"], it["bbox"][1])
            best_r["y2"] = max(best_r["y2"], it["bbox"][3])
            best_r["main_bys"].append(by)
            best_r["by"] = sum(best_r["main_bys"]) / len(best_r["main_bys"])
        else:
            rows.append(
                {
                    "by": by,
                    "main_bys": [by],
                    "y1": it["bbox"][1],
                    "y2": it["bbox"][3],
                    "items": [it],
                }
            )

    sup_snap = tol_px * 3.2
    for it in sup_items:
        by = float(it["baseline_y"])
        best_r = None
        best_d = 1e9
        for r in rows:
            d = abs(by - r["by"])
            if d <= sup_snap and d < best_d:
                best_d = d
                best_r = r
        if best_r is not None:
            best_r["items"].append(it)
            best_r["y1"] = min(best_r["y1"], it["bbox"][1])
            best_r["y2"] = max(best_r["y2"], it["bbox"][3])
        else:
            rows.append(
                {
                    "by": by,
                    "main_bys": [by],
                    "y1": it["bbox"][1],
                    "y2": it["bbox"][3],
                    "items": [it],
                }
            )

    rows.sort(key=lambda r: r["by"])
    return rows


def _render_baseline_row_tokens(items: list[dict[str, Any]], img_w: int) -> tuple[str, list[tuple[int, int, str]]]:
    """Assemble horizontal segments on a single PDF baseline row, preserving superscripts, degrees & gaps."""
    ordered = sorted(items, key=lambda it: (it["bbox"][0], it["bbox"][1]))
    gap_thresh = max(16, int(round(img_w * 0.011)))

    # Group tightly adjacent items (dx <= gap_thresh) into horizontal phrase tokens
    groups: list[list[dict[str, Any]]] = [[ordered[0]]]
    for it in ordered[1:]:
        prev = groups[-1][-1]
        dx = it["bbox"][0] - prev["bbox"][2]
        if dx <= gap_thresh:
            groups[-1].append(it)
        else:
            groups.append([it])

    rendered_segments: list[tuple[int, int, str]] = []
    for grp in groups:
        gx1 = min(it["bbox"][0] for it in grp)
        gx2 = max(it["bbox"][2] for it in grp)
        base_fs = max(float(it.get("fs", 12.0)) for it in grp)
        parts: list[str] = []

        for gi, it in enumerate(grp):
            if it.get("is_formula"):
                f_txt = it["text"].strip()
                if gi > 0 and parts and not parts[-1].endswith((" ", "(", "[")):
                    parts.append(" ")
                parts.append(f_txt)
                continue

            raw_t = _clean_prose_text(it["text"])
            if not raw_t:
                continue
            trimmed = raw_t.strip()
            if gi > 0:
                prev_it = grp[gi - 1]
                prev_was_formula = bool(prev_it.get("is_formula"))
                dx = it["bbox"][0] - prev_it["bbox"][2]
                is_deg = trimmed in {"◦", "°"}
                is_sup = (
                    float(it.get("fs", 12.0)) <= 0.80 * base_fs
                    and it["baseline_y"] < prev_it["baseline_y"] - max(3.0, 0.14 * (prev_it["bbox"][3] - prev_it["bbox"][1]))
                )
                if is_deg and parts:
                    last_p = parts[-1].rstrip()
                    m_num = re.search(r"(\d+(?:[.,]\d+)?)$", last_p)
                    if m_num:
                        parts[-1] = f"{last_p[:m_num.start()]}${m_num.group(1)}^\\circ$"
                        continue
                if is_sup and (trimmed.isdigit() or trimmed in {"'", "′"}) and parts and not prev_was_formula:
                    last_p = parts[-1].rstrip()
                    m_var = re.search(r"(\d+|[A-Za-z])$", last_p)
                    if m_var:
                        if trimmed in {"'", "′"}:
                            parts[-1] = f"{last_p[:m_var.start()]}${m_var.group(1)}'$"
                        else:
                            parts[-1] = f"{last_p[:m_var.start()]}${m_var.group(1)}^{{{trimmed}}}$"
                        continue
                # Normalize isolated superscript prime directly inside math or point names (e.g. A')
                if trimmed == "′":
                    trimmed = "'"
                need_space = (
                    dx > max(2, int(round(img_w * 0.0012)))
                    and not (parts and parts[-1].endswith((" ", "(", "[")))
                    and not trimmed.startswith((".", ",", ";", ":", ")", "]", "!", "?"))
                )
                if prev_was_formula and trimmed.startswith((".", ",", ";", ":", ")")):
                    need_space = False
                elif prev_was_formula and trimmed:
                    need_space = True
                if need_space:
                    parts.append(" ")
                parts.append(trimmed)
            else:
                parts.append(raw_t.rstrip() if raw_t.strip() != "′" else "'")

        seg_txt = re.sub(r"\s{2,}", " ", "".join(parts)).strip()
        if seg_txt.endswith(")") and seg_txt.count(")") > seg_txt.count("("):
            idx_cap = seg_txt.find("làm tròn")
            if idx_cap >= 0 and "(" not in seg_txt[max(0, idx_cap - 4) : idx_cap]:
                seg_txt = seg_txt[:idx_cap] + "(" + seg_txt[idx_cap:]
        if seg_txt:
            rendered_segments.append((gx1, gx2, seg_txt))

    if not rendered_segments:
        return "", []

    # Join wide-gap segments on the same baseline row with standard MCQ/column separator
    out_parts = [rendered_segments[0][2]]
    for prev_seg, cur_seg in zip(rendered_segments, rendered_segments[1:], strict=False):
        prev_txt = prev_seg[2]
        cur_txt = cur_seg[2]
        if cur_txt in {".", ",", ";", ":"} or (prev_txt.endswith("$") and cur_txt.startswith((".", ",", ";", ":"))):
            out_parts.append(cur_txt)
        else:
            out_parts.append("   " + cur_txt)
    line_str = "".join(out_parts)
    line_str = re.sub(r"\s*\.\$\s*\.+", "$.", line_str)
    line_str = re.sub(r"\$\s+\.", "$.", line_str)
    return line_str, rendered_segments


def extract_pdf_page_hybrid(
    pdf_bytes: bytes,
    page_no: int,
    hd_img: Image.Image,
    engines: LightweightOcrEngines,
) -> tuple[str, list[BlockOut], int]:
    """Extract PDF page using exact typographic baselines + OpenCV figure mask + 300-DPI MFR-1.5."""
    started = time.perf_counter()
    img_w, img_h = hd_img.size

    raw_spans, hbar_boxes = _extract_pdf_primitives(pdf_bytes, page_no, img_w, img_h)
    figure_boxes, table_boxes = detect_figure_and_table_regions(hd_img)

    protected_ys = [
        sp["cy"]
        for sp in raw_spans
        if re.match(r"^\s*(?:[A-D]\.|[a-d]\)|Câu\s+\d+|Bài\s+\d+)", _clean_prose_text(sp["text"]).strip())
    ]

    body_spans: list[dict[str, Any]] = []
    for sp in raw_spans:
        clean_t = _clean_prose_text(sp["text"]).strip()
        if not clean_t and not sp["has_ctrl"]:
            continue
        if is_figure_halo_label(sp["bbox"], clean_t, figure_boxes, img_w, protected_ys):
            continue
        body_spans.append(sp)

    # Mask figures before running MFD-1.5
    mfd_input = hd_img.copy()
    if figure_boxes:
        arr = np.asarray(mfd_input).copy()
        for fx1, fy1, fx2, fy2 in figure_boxes:
            arr[max(0, fy1 - 2) : min(img_h, fy2 + 2), max(0, fx1 - 2) : min(img_w, fx2 + 2)] = 255
        mfd_input = Image.fromarray(arr)

    with engines._lock:
        raw_mfd = engines._detect_formula_boxes(mfd_input)

    # Cluster genuine Vietnamese prose & option prefixes strictly by PDF baseline_y
    prose_spans = [sp for sp in body_spans if _is_pure_vietnamese_prose_span(sp)]
    tol_px = max(6.0, float(img_h) * 0.0028)
    prose_rows = _cluster_by_baseline(prose_spans, tol_px=tol_px)
    heights = sorted(r["y2"] - r["y1"] for r in prose_rows) if prose_rows else [36]
    med_h = heights[len(heights) // 2]

    # Split tall MFD boxes that span 2 distinct prose baselines
    split_mfd: list[dict[str, Any]] = []
    for reg in raw_mfd:
        fx1, fy1, fx2, fy2 = reg["bbox"]
        fh = fy2 - fy1
        hit_rows = [
            r
            for r in prose_rows
            if max(0, min(fy2, r["y2"]) - max(fy1, r["y1"])) >= 0.35 * min(fh, max(1, r["y2"] - r["y1"]))
        ]
        hit_rows.sort(key=lambda r: r["by"])
        if len(hit_rows) >= 2 and fh >= max(56, int(round(1.65 * med_h))) and (hit_rows[-1]["by"] - hit_rows[0]["by"]) >= 0.85 * med_h:
            split_y = int(round((hit_rows[0]["y2"] + hit_rows[-1]["y1"]) / 2.0))
            if fy1 + 12 < split_y < fy2 - 12:
                split_mfd.append({"bbox": [fx1, fy1, fx2, split_y], "cls": reg["cls"], "conf": reg["conf"], "from_split": True})
                split_mfd.append({"bbox": [fx1, split_y, fx2, fy2], "cls": reg["cls"], "conf": reg["conf"], "from_split": True})
                continue
        split_mfd.append(reg)

    # Filter & trim BOTH horizontally AND vertically using exact overlapping PDF spans
    verified_formulas: list[dict[str, Any]] = []
    for reg in split_mfd:
        fx1, fy1, fx2, fy2 = reg["bbox"]
        overlapping = [sp for sp in body_spans if _span_overlaps(sp["bbox"], [fx1, fy1, fx2, fy2], min_ratio=0.35)]
        if not overlapping:
            continue

        kept_spans: list[dict[str, Any]] = []
        had_trimmed_prose = False
        for sp in overlapping:
            txt_clean = _clean_prose_text(sp["text"]).strip()
            if _is_pure_vietnamese_prose_span(sp) or re.match(r"^(?:[A-D]\.|[a-d]\))\s*$", txt_clean):
                had_trimmed_prose = True
                continue
            # Also exclude standalone sentence periods sitting at far right edge inside option crops
            if txt_clean == "." and sp["bbox"][0] >= fx2 - 14:
                had_trimmed_prose = True
                continue
            kept_spans.append(sp)

        if not kept_spans:
            continue

        # If prose spans sit strictly inside the horizontal span, split kept_spans into sub-chunks around each interior prose word
        prose_middles = sorted(
            [
                sp
                for sp in overlapping
                if _is_pure_vietnamese_prose_span(sp)
                and sp["bbox"][0] > min(k["bbox"][0] for k in kept_spans)
                and sp["bbox"][2] < max(k["bbox"][2] for k in kept_spans)
            ],
            key=lambda s: s["bbox"][0],
        )
        chunks_of_spans: list[list[dict[str, Any]]] = []
        if prose_middles:
            cuts_x = [pm["bbox"][0] for pm in prose_middles] + [10**9]
            ends_x = [0] + [pm["bbox"][2] for pm in prose_middles]
            for sx_lo, sx_hi in zip(ends_x, cuts_x, strict=False):
                sub = [sp for sp in kept_spans if sp["bbox"][0] >= sx_lo - 2 and sp["bbox"][2] <= sx_hi + 2]
                if sub:
                    chunks_of_spans.append(sub)
        else:
            chunks_of_spans = [kept_spans]

        for chunk_spans in chunks_of_spans:
            nx1 = max(fx1, min(sp["bbox"][0] for sp in chunk_spans) - 1) if (had_trimmed_prose or reg.get("from_split") or prose_middles) else fx1
            nx2 = min(fx2, max(sp["bbox"][2] for sp in chunk_spans) + 2) if (had_trimmed_prose or reg.get("from_split") or prose_middles) else fx2
            ky1 = min(sp["bbox"][1] for sp in chunk_spans) - 2
            ky2 = max(sp["bbox"][3] for sp in chunk_spans) + 2
            ny1 = max(fy1, ky1) if (had_trimmed_prose or reg.get("from_split")) else fy1
            ny2 = min(fy2, ky2) if (had_trimmed_prose or reg.get("from_split")) else fy2
            for hb in hbar_boxes:
                if hb[0] < nx2 and hb[2] > nx1 and fy1 <= hb[1] <= fy2:
                    if abs(hb[1] - ny1) <= 18 or abs(hb[3] - ny2) <= 18 or (ny1 <= hb[1] <= ny2):
                        ny1 = min(ny1, max(fy1, hb[1] - 3))
                        ny2 = max(ny2, min(fy2, hb[3] + 3))

            if nx2 <= nx1 + 2 or ny2 <= ny1 + 2:
                continue
            if all(_clean_prose_text(sp["text"]).strip() in {"(", ")", "[", "]", ".", ",", ";", ":"} for sp in chunk_spans):
                continue

            main_bys = [sp["baseline_y"] for sp in chunk_spans if sp["fs"] >= 10.0]
            if main_bys:
                cand_by = sum(main_bys) / len(main_bys)
                for pr in prose_rows:
                    if ny1 <= pr["by"] <= ny2 and pr["items"]:
                        if any(abs(it["baseline_y"] - pr["by"]) <= tol_px for it in pr["items"]):
                            if any(sp["bbox"][1] <= pr["by"] <= sp["bbox"][3] for sp in chunk_spans if sp["text"].strip() in {"=", "+", "-", "≤", "≥", "⇔", "⇒"}):
                                cand_by = pr["by"]
                                break
                            if min(abs(sp["baseline_y"] - pr["by"]) for sp in chunk_spans) <= tol_px:
                                cand_by = pr["by"]
                                break
            else:
                cand_by = float(chunk_spans[0]["baseline_y"])

            verified_formulas.append(
                {
                    "bbox": [nx1, ny1, nx2, ny2],
                    "cls": reg["cls"],
                    "conf": reg["conf"],
                    "spans": chunk_spans,
                    "from_split": bool(reg.get("from_split")),
                    "baseline_y": cand_by,
                }
            )

    # Assign spans to verified formulas (avoid double counting across overlapping/duplicate MFD candidates)
    used_span_ids: set[int] = set()
    row_items: list[dict[str, Any]] = []
    need_mfr: list[dict[str, Any]] = []

    for reg in sorted(verified_formulas, key=lambda r: -r["conf"]):
        avail_spans = [sp for sp in reg["spans"] if id(sp) not in used_span_ids]
        if not avail_spans:
            continue
        reg["spans"] = avail_spans
        for sp in avail_spans:
            used_span_ids.add(id(sp))

        fx1, fy1, fx2, fy2 = reg["bbox"]
        cys = [sp["baseline_y"] for sp in avail_spans]
        max_fs = max(sp["fs"] for sp in avail_spans)
        min_fs = min(sp["fs"] for sp in avail_spans)
        has_hbar = any(
            hb[0] < fx2 and hb[2] > fx1 and fy1 + 3 <= hb[1] <= fy2 - 3
            for hb in hbar_boxes
        )
        has_special = any(sp["has_ctrl"] or _TWO_D_HINT_RE.search(sp["text"]) for sp in avail_spans)
        y_spread = (max(cys) - min(cys)) if len(cys) >= 2 else 0.0
        has_sub_sup = min_fs <= 0.82 * max_fs
        is_flat_1d = (
            reg["cls"] == 0
            and not has_hbar
            and not has_special
            and not has_sub_sup
            and y_spread <= max(6.0, 0.25 * (fy2 - fy1))
        )

        if is_flat_1d:
            flat_latex = _map_flat_math_spans(avail_spans)
            if flat_latex:
                row_items.append(
                    {
                        "bbox": [fx1, fy1, fx2, fy2],
                        "text": f"${flat_latex}$",
                        "fs": max_fs,
                        "baseline_y": reg["baseline_y"],
                        "is_formula": True,
                    }
                )
                continue

        # Skip MFR for ruled tables without 2D fractions/roots (including wide MFD header rows cls==1)
        in_table = any(fx2 >= tb[0] and fx1 <= tb[2] and fy2 >= tb[1] and fy1 <= tb[3] for tb in table_boxes)
        if in_table and not has_hbar and not has_special:
            for sp in avail_spans:
                used_span_ids.discard(id(sp))
            continue

        need_mfr.append(reg)

    if need_mfr:
        with engines._lock:
            enc_sess, dec_sess, tokenizer = engines._get_p2t_mfr()
            for reg in need_mfr:
                fx1, fy1, fx2, fy2 = reg["bbox"]
                pad_x, pad_y = (2, 1) if reg.get("from_split") else (3, 3)
                crop_box = (
                    max(0, fx1 - pad_x),
                    max(0, fy1 - pad_y),
                    min(img_w, fx2 + pad_x),
                    min(img_h, fy2 + pad_y),
                )
                crop_pil = hd_img.crop(crop_box)
                if any(fx2 >= tb[0] and fx1 <= tb[2] and fy2 >= tb[1] and fy1 <= tb[3] for tb in table_boxes):
                    crop_pil = strip_table_border_lines(crop_pil)
                max_tok = 256 if (reg["cls"] == 1 or (fx2 - fx1) > 420) else 128
                latex = engines._run_p2t_mfr_crop(
                    crop_pil,
                    enc_sess,
                    dec_sess,
                    tokenizer,
                    max_tokens=max_tok,
                )
                if not latex:
                    continue
                wrapped = f"$$\n{latex}\n$$" if reg["cls"] == 1 else f"${latex}$"
                if reg["cls"] == 0:
                    wrapped = engines._split_inline_option_markers(wrapped)
                row_items.append(
                    {
                        "bbox": [fx1, fy1, fx2, fy2],
                        "text": wrapped,
                        "fs": 12.0,
                        "baseline_y": reg["baseline_y"],
                        "is_formula": True,
                    }
                )

    for sp in body_spans:
        if id(sp) not in used_span_ids:
            row_items.append(
                {
                    "bbox": sp["bbox"],
                    "text": sp["text"],
                    "fs": sp["fs"],
                    "baseline_y": sp["baseline_y"],
                    "is_formula": False,
                }
            )

    # Cluster all formulas + prose tokens along exact typographic baselines and interleave figures
    all_rows = _cluster_by_baseline(row_items, tol_px=tol_px)
    stream_entries: list[tuple[float, str, dict[str, Any] | None]] = []

    for r in all_rows:
        line_str, segs = _render_baseline_row_tokens(r["items"], img_w)
        if not line_str:
            continue
        in_table = any(
            r["y1"] >= tb[1] - 8 and r["y2"] <= tb[3] + 8
            for tb in table_boxes
        )
        stream_entries.append((r["by"], line_str, {"segs": segs, "in_table": in_table, "y1": r["y1"], "y2": r["y2"]}))

    for fb in figure_boxes:
        cy_fig = (fb[1] + fb[3]) / 2.0
        stream_entries.append((cy_fig, "<!-- [Vùng hình vẽ — hãy dùng ✂️ Cắt hình (300 DPI) để chèn ảnh] -->", None))

    stream_entries.sort(key=lambda e: e[0])

    # Convert consecutive multi-column table rows inside ruled table_boxes into clean Markdown tables
    lines_out: list[str] = []
    active_cols: int | None = None
    for _, line_str, meta in stream_entries:
        if meta and meta["in_table"] and len(meta["segs"]) >= 3:
            cells = [s[2].replace("|", "\\|") for s in meta["segs"]]
            md_row = "| " + " | ".join(cells) + " |"
            if active_cols is None:
                lines_out.append(md_row)
                lines_out.append("| " + " | ".join(["---"] * len(cells)) + " |")
                active_cols = len(cells)
            elif active_cols == len(cells):
                lines_out.append(md_row)
            else:
                lines_out.append("")
                lines_out.append(md_row)
                lines_out.append("| " + " | ".join(["---"] * len(cells)) + " |")
                active_cols = len(cells)
            continue
        active_cols = None
        lines_out.append(line_str)

    all_blocks: list[BlockOut] = []
    idx = 1
    for item in row_items:
        all_blocks.append(
            BlockOut(
                index=idx,
                label="formula" if item["is_formula"] else "text",
                bbox=item["bbox"],
                content=item["text"],
            )
        )
        idx += 1
    for fb in figure_boxes:
        all_blocks.append(
            BlockOut(
                index=idx,
                label="figure",
                bbox=fb,
                content="<!-- [Vùng hình vẽ — hãy dùng ✂️ Cắt hình (300 DPI) để chèn ảnh] -->",
            )
        )
        idx += 1

    elapsed_ms = int(round((time.perf_counter() - started) * 1000))
    return "\n".join(lines_out), all_blocks, elapsed_ms

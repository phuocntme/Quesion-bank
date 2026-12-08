"""Lightweight CPU-only OpenCV detector for figures, 3D diagrams, variation tables, and table borders."""

from __future__ import annotations

import re

import cv2
import numpy as np
from PIL import Image

_VIET_DIACRITIC_CHAR_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
    r"ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬĐÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ]"
)
_STRUCTURAL_HEADER_RE = re.compile(
    r"^(?:PHẦN\b|Câu\s+\d+|Bài\s+\d+|ĐỀ\s+SỐ|ĐÁP\s+ÁN|LỜI\s+GIẢI|BẢNG|[A-D]\.|[a-d]\))"
)


def _merge_close_boxes(boxes: list[list[int]], gap: int = 20) -> list[list[int]]:
    """Merge overlapping or tightly adjacent bounding boxes."""
    if len(boxes) <= 1:
        return boxes
    merged = [list(b) for b in boxes]
    changed = True
    while changed:
        changed = False
        next_boxes: list[list[int]] = []
        used = [False] * len(merged)
        for i in range(len(merged)):
            if used[i]:
                continue
            cur = list(merged[i])
            used[i] = True
            for j in range(i + 1, len(merged)):
                if used[j]:
                    continue
                bx1, by1, bx2, by2 = merged[j]
                if not (
                    bx2 + gap < cur[0]
                    or bx1 - gap > cur[2]
                    or by2 + gap < cur[1]
                    or by1 - gap > cur[3]
                ):
                    cur[0] = min(cur[0], bx1)
                    cur[1] = min(cur[1], by1)
                    cur[2] = max(cur[2], bx2)
                    cur[3] = max(cur[3], by2)
                    used[j] = True
                    changed = True
            next_boxes.append(cur)
        merged = next_boxes
    merged.sort(key=lambda b: (b[1], b[0]))
    return merged


def detect_figure_and_table_regions(
    pil_img: Image.Image,
) -> tuple[list[list[int]], list[list[int]]]:
    """Detect non-watermark diagram/figure regions and ruled table regions (< 25ms CPU)."""
    gray = np.asarray(pil_img.convert("L"))
    h, w = gray.shape
    if h < 64 or w < 64:
        return [], []

    # Exclude light-gray watermarks (~205-240) for free-form ink, but allow thin grey ruled borders (gray < 200) for straight hlines/vlines
    ink = (gray < 175).astype(np.uint8) * 255
    table_ink = (gray < 200).astype(np.uint8) * 255

    hk_len = max(28, w // 28)
    vk_len = max(24, h // 48)
    vk_short_len = max(16, h // 130)
    hk = cv2.getStructuringElement(cv2.MORPH_RECT, (hk_len, 1))
    vk = cv2.getStructuringElement(cv2.MORPH_RECT, (1, vk_len))
    vk_short = cv2.getStructuringElement(cv2.MORPH_RECT, (1, vk_short_len))
    hlines = cv2.morphologyEx(table_ink, cv2.MORPH_OPEN, hk)
    vlines = cv2.morphologyEx(table_ink, cv2.MORPH_OPEN, vk)
    vlines_short = cv2.morphologyEx(table_ink, cv2.MORPH_OPEN, vk_short)
    grid = cv2.bitwise_or(hlines, vlines)
    grid_short = cv2.bitwise_or(hlines, vlines_short)
    non_grid = cv2.bitwise_and(ink, cv2.bitwise_not(cv2.dilate(grid, np.ones((5, 5), np.uint8))))

    # Bridge short gaps in dashed 3D hidden edges & connect faint ruled tables (including shallow 1-row tables)
    bridged = cv2.dilate(cv2.bitwise_or(ink, grid_short), np.ones((3, 3), np.uint8), iterations=1)
    num_labels, _, stats, _ = cv2.connectedComponentsWithStats(bridged, connectivity=8)

    min_w = max(48, int(round(w * 0.075)))
    min_h = max(42, int(round(h * 0.032)))
    short_table_min_h = max(26, int(round(h * 0.011)))
    short_table_min_w = max(160, int(round(w * 0.25)))
    diag_min_span = max(24, int(round(w * 0.018)))
    diag_min_area = max(35, int(round(w * 0.025)))

    figure_boxes: list[list[int]] = []
    table_boxes: list[list[int]] = []

    for idx in range(1, num_labels):
        x, y, cw, ch, _ = [int(v) for v in stats[idx]]
        if cw < min_w or ch < short_table_min_h:
            continue
        if cw > int(w * 0.92) and ch > int(h * 0.88):
            continue

        roi_ink = ink[y : y + ch, x : x + cw]
        roi_grid = grid[y : y + ch, x : x + cw]
        roi_h = hlines[y : y + ch, x : x + cw]
        roi_v = vlines[y : y + ch, x : x + cw]
        roi_non_grid = non_grid[y : y + ch, x : x + cw]

        ink_px = max(1, int((roi_ink > 0).sum()))
        grid_px = int((roi_grid > 0).sum())
        grid_ratio = grid_px / float(ink_px)

        h_proj = (roi_h > 0).sum(axis=1) > max(12, int(cw * 0.45))
        n_hlines = int(h_proj[0]) + int(np.logical_and(h_proj[1:], ~h_proj[:-1]).sum())

        if ch < min_h:
            if cw >= short_table_min_w and n_hlines >= 2:
                roi_vs = vlines_short[y : y + ch, x : x + cw]
                roi_gs = grid_short[y : y + ch, x : x + cw]
                v_proj_s = (roi_vs > 0).sum(axis=0) > max(12, int(ch * 0.55))
                n_vlines_s = int(v_proj_s[0]) + int(np.logical_and(v_proj_s[1:], ~v_proj_s[:-1]).sum())
                grid_ratio_s = int((roi_gs > 0).sum()) / float(ink_px)
                if n_vlines_s >= 4 and grid_ratio_s >= 0.30:
                    table_boxes.append([x, y, x + cw, y + ch])
            continue

        v_proj = (roi_v > 0).sum(axis=0) > max(12, int(ch * 0.45))
        n_vlines = int(v_proj[0]) + int(np.logical_and(v_proj[1:], ~v_proj[:-1]).sum())

        # Detect long diagonal/curved strokes inside ROI (cubes, 3D houses, function curves, arrows)
        n_ng, _, ng_stats, _ = cv2.connectedComponentsWithStats(roi_non_grid, connectivity=8)
        has_grid = n_hlines >= 2 and n_vlines >= 3 and grid_ratio >= 0.30
        min_2d_span = max(22 if has_grid else 20, int(round(min(w, h) * 0.015)))
        min_major_span = max(44, int(round(ch * 0.22))) if has_grid else diag_min_span
        min_stroke_area = 80 if has_grid else diag_min_area
        has_diagram_strokes = False
        for k in range(1, n_ng):
            _, _, ncw, nch, narea = [int(v) for v in ng_stats[k]]
            if min(ncw, nch) >= min_2d_span and max(ncw, nch) >= min_major_span and narea >= min_stroke_area:
                has_diagram_strokes = True
                break

        is_ruled_table = (
            n_hlines >= 2
            and n_vlines >= 3
            and grid_ratio >= 0.30
            and not has_diagram_strokes
        )

        # Ignore flat single-line horizontal rules / decorative header underline boxes
        is_flat_rule = n_hlines >= 1 and n_vlines == 0 and not has_diagram_strokes and ch < int(h * 0.06)
        if is_flat_rule:
            continue

        if is_ruled_table:
            table_boxes.append([x, y, x + cw, y + ch])
        elif has_diagram_strokes or grid_px >= max(cw, ch):
            figure_boxes.append([x, y, x + cw, y + ch])

    figure_boxes = _merge_close_boxes(figure_boxes, gap=max(16, int(round(w * 0.015))))
    table_boxes = _merge_close_boxes(table_boxes, gap=10)
    return figure_boxes, table_boxes


def is_figure_halo_label(
    bbox: list[int],
    text: str,
    figure_boxes: list[list[int]],
    page_w: int,
    protected_ys: list[float] | None = None,
) -> bool:
    """Return True if a small vertex/axis/coordinate label belongs to a detected figure region."""
    if not figure_boxes or not bbox:
        return False
    s = (text or "").strip()
    if not s or _STRUCTURAL_HEADER_RE.match(s):
        return False
    # Never suppress genuine options, formulas, or equations near a diagram border
    if re.search(r"\\(?:vec|overrightarrow|frac|sqrt)|[=<>]", s):
        return False
    if re.search(r"(?:^|\s)(?:[A-D]\.|[a-d]\))", s):
        return False

    bx1, by1, bx2, by2 = bbox
    cy = (by1 + by2) / 2.0
    if protected_ys and any(abs(cy - py) <= 22.0 for py in protected_ys):
        return False

    # Multi-word Vietnamese prose belongs to the question stem or solution, never diagram labels
    viet_words = [w for w in s.split() if _VIET_DIACRITIC_CHAR_RE.search(w)]
    if len(viet_words) >= 2:
        return False

    bw = bx2 - bx1
    if bw >= int(round(page_w * 0.25)):
        return False

    halo_x = max(36, int(round(page_w * 0.032)))
    halo_y_top = max(24, int(round(page_w * 0.022)))
    halo_y_bot = max(20, int(round(page_w * 0.018)))
    s_compact = re.sub(r"\\(?:left|right|mathrm|mathbf|mathit)\b|[${}\s]", "", s)
    for fx1, fy1, fx2, fy2 in figure_boxes:
        inside = bx2 >= fx1 and bx1 <= fx2 and by2 >= fy1 and by1 <= fy2
        near = (
            bx2 >= fx1 - halo_x
            and bx1 <= fx2 + halo_x
            and by2 >= fy1 - halo_y_top
            and by1 <= fy2 + halo_y_bot
        )
        if inside:
            return True
        if near:
            # Outside edge halo: only suppress short labels (vertices, axes, single coordinates)
            if len(s_compact) <= 22 and not _VIET_DIACRITIC_CHAR_RE.search(s):
                return True
    return False


def strip_table_border_lines(crop_pil: Image.Image) -> Image.Image:
    """Whiten ruled table border lines along crop edges so MFR won't emit spurious \\overline."""
    arr = np.asarray(crop_pil.convert("RGB")).copy()
    ch, cw = arr.shape[:2]
    if ch < 8 or cw < 8:
        return crop_pil

    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    dark = gray < 185

    edge_y = min(5, ch // 4)
    for y in list(range(edge_y)) + list(range(ch - edge_y, ch)):
        if float(dark[y, :].mean()) >= 0.80:
            arr[y, :, :] = 255

    edge_x = min(2, cw // 6)
    for x in list(range(edge_x)) + list(range(cw - edge_x, cw)):
        if float(dark[:, x].mean()) >= 0.92:
            arr[:, x, :] = 255

    return Image.fromarray(arr)

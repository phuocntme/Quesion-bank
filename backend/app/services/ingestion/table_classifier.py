"""Classifier for DOCX <w:tbl> nodes (exam headers, answer keys, grouped stats, generic)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.services.ingestion.docx_reader import TableNode

_EXAM_HEADER_RE = re.compile(r"ĐỀ\s*SỐ\s*(\d+)", re.IGNORECASE)
_INTERVAL_RE = re.compile(r"^([\[\(])\s*(-?\d+(?:[.,]\d+)?)\s*;\s*(-?\d+(?:[.,]\d+)?)\s*([\]\)])$")
_MIDPOINT_HEADER_RE = re.compile(
    r"^(?:giá\s*trị\s*đại\s*diện|đại\s*diện|trung\s*điểm)\b",
    re.IGNORECASE,
)
_SUMMARY_HEADER_RE = re.compile(r"^(?:tổng|cộng|cỡ\s*mẫu|n\s*=.*)?$", re.IGNORECASE)
_MCQ_LETTER_RE = re.compile(r"^[A-D]$", re.IGNORECASE)
_MCQ_OPT_CELL_RE = re.compile(r"^\s*([A-D])[\.\)]\s*(.*)$", re.DOTALL)
_TF_STMT_COL_RE = re.compile(r"^(?:ý\s*)?([a-d])\)?$", re.IGNORECASE)
_TF_KEY_CELL_RE = re.compile(r"^\s*\(?([a-d])\)?\.?\s*$", re.IGNORECASE)
_NUM_RE = re.compile(r"^-?\d+(?:[.,]\d+)?$")


@dataclass(slots=True)
class ClassifiedTable:
    # exam_header | answer_key_mcq | answer_key_tf | answer_key_short
    # | tf_statements_table | mcq_options_table | grouped_stats_table | generic_table
    kind: str
    exam_index: int | None = None
    answers: dict[int, Any] = field(default_factory=dict)
    statements: list[dict[str, Any]] = field(default_factory=list)
    mcq_options: list[dict[str, Any]] = field(default_factory=list)
    block: dict[str, Any] | None = None


def _strip_math_wrappers(raw: str) -> str:
    s = raw.strip()
    if s.startswith("$$") and s.endswith("$$") and len(s) >= 4:
        s = s[2:-2].strip()
    elif s.startswith("$") and s.endswith("$") and len(s) >= 2:
        s = s[1:-1].strip()
    s = s.replace(r"\left", "").replace(r"\right", "")
    s = s.replace(r"\,", "").replace(" ", "")
    return s


def _parse_interval(cell_text: str) -> dict[str, Any] | None:
    cleaned = _strip_math_wrappers(cell_text)
    m = _INTERVAL_RE.match(cleaned)
    if not m:
        return None
    l_br, low_s, up_s, r_br = m.groups()
    lower = float(low_s.replace(",", "."))
    upper = float(up_s.replace(",", "."))
    # Normalize display label e.g. "[0; 2)"
    low_disp = low_s.strip()
    up_disp = up_s.strip()
    return {
        "label": f"{l_br}{low_disp}; {up_disp}{r_br}",
        "lower": lower,
        "upper": upper,
        "lower_closed": l_br == "[",
        "upper_closed": r_br == "]",
    }


def _parse_number(cell_text: str) -> tuple[float | None, bool]:
    s = _strip_math_wrappers(cell_text)
    has_pct = s.endswith("%")
    if has_pct:
        s = s[:-1].strip()
    if not _NUM_RE.match(s):
        return None, has_pct
    return float(s.replace(",", ".")), has_pct


def _parse_tf_value(cell_text: str) -> bool | None:
    s = cell_text.strip().lower()
    if s in ("đúng", "đ", "true", "t"):
        return True
    if s in ("sai", "s", "false", "f"):
        return False
    return None


def _try_answer_key(grid: list[list[str]]) -> ClassifiedTable | None:
    if len(grid) < 2 or not grid[0]:
        return None

    first_cell = grid[0][0].strip().lower()
    if not first_cell.startswith("câu"):
        return None

    # Check True/False answer key: Câu | Ý a) | Ý b) | Ý c) | Ý d)
    tf_cols: list[tuple[int, str]] = []
    for c_idx in range(1, len(grid[0])):
        m = _TF_STMT_COL_RE.match(grid[0][c_idx].strip())
        if m:
            tf_cols.append((c_idx, m.group(1).lower()))
    if len(tf_cols) >= 2:
        answers: dict[int, dict[str, bool]] = {}
        for row in grid[1:]:
            if not row:
                continue
            q_raw = _strip_math_wrappers(row[0])
            if not q_raw.isdigit():
                continue
            q_num = int(q_raw)
            stmt_map: dict[str, bool] = {}
            for c_idx, key in tf_cols:
                if c_idx < len(row):
                    val = _parse_tf_value(row[c_idx])
                    if val is not None:
                        stmt_map[key] = val
            if stmt_map:
                answers[q_num] = stmt_map
        if answers:
            return ClassifiedTable(kind="answer_key_tf", answers=answers)

    # Check vertical 2-column answer key: Câu | Chọn / Đáp án
    if len(grid[0]) == 2 and grid[0][1].strip().lower() in ("chọn", "đáp án", "đáp số"):
        header_val = grid[0][1].strip().lower()
        answers_map: dict[int, str] = {}
        for row in grid[1:]:
            if len(row) >= 2:
                q_raw = _strip_math_wrappers(row[0])
                if q_raw.isdigit():
                    answers_map[int(q_raw)] = _strip_math_wrappers(row[1])
        if answers_map:
            is_mcq = header_val == "chọn" or all(
                _MCQ_LETTER_RE.match(v) for v in answers_map.values() if v
            )
            return ClassifiedTable(
                kind="answer_key_mcq" if is_mcq else "answer_key_short",
                answers={k: v.upper() if is_mcq else v for k, v in answers_map.items()},
            )

    # Check horizontal pairs of rows: [Câu, 1, 2, ...] + [Chọn/Đáp án, B, C, ...]
    if len(grid) >= 2:
        row0_nums = [_strip_math_wrappers(c) for c in grid[0][1:]]
        if row0_nums and all(n.isdigit() for n in row0_nums if n):
            row1_label = grid[1][0].strip().lower() if grid[1] else ""
            if row1_label in ("chọn", "đáp án", "đáp số", ""):
                answers_h: dict[int, str] = {}
                for col_idx in range(1, min(len(grid[0]), len(grid[1]))):
                    q_raw = _strip_math_wrappers(grid[0][col_idx])
                    if q_raw.isdigit():
                        val = _strip_math_wrappers(grid[1][col_idx])
                        answers_h[int(q_raw)] = val
                if answers_h:
                    is_mcq = row1_label == "chọn" or all(
                        _MCQ_LETTER_RE.match(v) for v in answers_h.values() if v
                    )
                    return ClassifiedTable(
                        kind="answer_key_mcq" if is_mcq else "answer_key_short",
                        answers={k: v.upper() if is_mcq else v for k, v in answers_h.items()},
                    )
    return None


def _try_horizontal_grouped_stats(grid: list[list[str]]) -> ClassifiedTable | None:
    if len(grid) < 2 or len(grid[0]) < 3:
        return None
    header = grid[0]
    groups: list[dict[str, Any]] = []
    group_col_indices: list[int] = []
    for idx in range(1, len(header)):
        parsed = _parse_interval(header[idx])
        if parsed is not None:
            groups.append(parsed)
            group_col_indices.append(idx)
        elif groups:
            # Stop at trailing summary column
            break

    if len(groups) < 2:
        return None

    # Ensure group columns are contiguous starting at col 1
    if group_col_indices != list(range(1, 1 + len(groups))):
        return None

    summary_col_idx: int | None = None
    summary_col_header = ""
    trailing_start = 1 + len(groups)
    if trailing_start == len(header) - 1 and _SUMMARY_HEADER_RE.match(
        header[trailing_start].strip()
    ):
        summary_col_idx = trailing_start
        summary_col_header = header[trailing_start].strip()
    elif trailing_start < len(header):
        return None

    series: list[dict[str, Any]] = []
    show_midpoints = False
    midpoints: list[float] | None = None
    has_pct = False

    for row in grid[1:]:
        if not row:
            continue
        row_label = row[0].strip()
        vals: list[float] = []
        valid_row = True
        for col_idx in group_col_indices:
            if col_idx >= len(row):
                valid_row = False
                break
            num, cell_pct = _parse_number(row[col_idx])
            if num is None:
                valid_row = False
                break
            if cell_pct:
                has_pct = True
            vals.append(num)
        if not valid_row:
            return None

        if _MIDPOINT_HEADER_RE.match(row_label):
            show_midpoints = True
            midpoints = vals
            continue

        if "%" in row_label or "tương đối" in row_label.lower():
            has_pct = True

        summary_label: str | None = None
        if summary_col_idx is not None and summary_col_idx < len(row):
            raw_sum = _strip_math_wrappers(row[summary_col_idx])
            if raw_sum:
                if raw_sum.startswith("n=") and " " not in raw_sum:
                    summary_label = f"n = {raw_sum[2:]}"
                else:
                    summary_label = row[summary_col_idx].strip()

        series.append(
            {
                "label": row_label,
                "values": vals,
                "summary_label": summary_label,
            }
        )

    if not series:
        return None

    block = {
        "type": "grouped_stats_table",
        "orientation": "horizontal",
        "group_header": header[0].strip() or "Nhóm",
        "groups": groups,
        "value_kind": "relative_frequency_pct" if has_pct else "frequency",
        "unit_suffix": "%" if has_pct else "",
        "series": series,
        "summary_col_header": summary_col_header,
        "show_midpoints": show_midpoints,
        "midpoints": midpoints,
        "show_cumulative": False,
    }
    return ClassifiedTable(kind="grouped_stats_table", block=block)


def _try_vertical_grouped_stats(grid: list[list[str]]) -> ClassifiedTable | None:
    if len(grid) < 3 or len(grid[0]) < 2:
        return None

    groups: list[dict[str, Any]] = []
    group_row_indices: list[int] = []
    summary_row_idx: int | None = None
    summary_row_header = ""

    for r_idx in range(1, len(grid)):
        cell0 = grid[r_idx][0].strip() if grid[r_idx] else ""
        parsed = _parse_interval(cell0)
        if parsed is not None:
            groups.append(parsed)
            group_row_indices.append(r_idx)
        elif groups and r_idx == len(grid) - 1 and _SUMMARY_HEADER_RE.match(cell0):
            summary_row_idx = r_idx
            summary_row_header = cell0
        elif groups:
            return None

    if len(groups) < 2 or group_row_indices != list(range(1, 1 + len(groups))):
        return None

    header = grid[0]
    col_count = len(header)
    series: list[dict[str, Any]] = []
    show_midpoints = False
    midpoints: list[float] | None = None
    has_pct = False

    for c_idx in range(1, col_count):
        col_label = header[c_idx].strip()
        vals: list[float] = []
        valid_col = True
        for r_idx in group_row_indices:
            if c_idx >= len(grid[r_idx]):
                valid_col = False
                break
            num, cell_pct = _parse_number(grid[r_idx][c_idx])
            if num is None:
                valid_col = False
                break
            if cell_pct:
                has_pct = True
            vals.append(num)
        if not valid_col:
            return None

        if _MIDPOINT_HEADER_RE.match(col_label):
            show_midpoints = True
            midpoints = vals
            continue

        if "%" in col_label or "tương đối" in col_label.lower():
            has_pct = True

        summary_label: str | None = None
        if summary_row_idx is not None and c_idx < len(grid[summary_row_idx]):
            raw_sum = _strip_math_wrappers(grid[summary_row_idx][c_idx])
            if raw_sum:
                if raw_sum.startswith("n=") and " " not in raw_sum:
                    summary_label = f"n = {raw_sum[2:]}"
                else:
                    summary_label = grid[summary_row_idx][c_idx].strip()

        series.append(
            {
                "label": col_label,
                "values": vals,
                "summary_label": summary_label,
            }
        )

    if not series:
        return None

    block = {
        "type": "grouped_stats_table",
        "orientation": "vertical",
        "group_header": header[0].strip() or "Nhóm",
        "groups": groups,
        "value_kind": "relative_frequency_pct" if has_pct else "frequency",
        "unit_suffix": "%" if has_pct else "",
        "series": series,
        "summary_col_header": summary_row_header,
        "show_midpoints": show_midpoints,
        "midpoints": midpoints,
        "show_cumulative": False,
    }
    return ClassifiedTable(kind="grouped_stats_table", block=block)


def _try_tf_statements_table(table: TableNode) -> ClassifiedTable | None:
    """Detect True/False statement layout tables: '(a) | Mệnh đề | Đúng | Sai'."""
    if not table.rows:
        return None

    col_counts = {len(r) for r in table.rows if any(c.text.strip() or c.image_sha256s for c in r)}
    if not col_counts or max(col_counts) not in (3, 4) or min(col_counts) < 3:
        return None

    first_row_plain = [c.plain_text.strip().lower() for c in table.rows[0]]
    has_header = any("mệnh đề" in cell or "khẳng định" in cell for cell in first_row_plain) and any(
        "đúng" in cell or "sai" in cell for cell in first_row_plain
    )
    data_rows = table.rows[1:] if has_header else table.rows
    if not data_rows:
        return None

    statements: list[dict[str, Any]] = []
    for row in data_rows:
        if all(not c.text.strip() and not c.image_sha256s for c in row):
            continue
        if len(row) < 3:
            return None
        m_key = _TF_KEY_CELL_RE.match(row[0].plain_text.strip())
        if not m_key:
            return None
        stmt_key = m_key.group(1).lower()

        stmt_cell = row[1]
        blocks: list[dict[str, Any]] = []
        if stmt_cell.text.strip():
            blocks.append({"type": "rich_text", "text": stmt_cell.text.strip()})
        for sha in stmt_cell.image_sha256s:
            blocks.append(
                {
                    "type": "figure_ref",
                    "asset_id": None,
                    "asset_sha256": sha,
                    "placement": "center",
                    "width_cm": None,
                    "width_ratio": None,
                    "caption": "",
                }
            )
        if not blocks:
            return None

        # Validate trailing columns are answer check columns (empty or Đúng/Sai/x/✓)
        is_true: bool | None = None
        c2 = row[2].plain_text.strip().lower()
        c3 = row[3].plain_text.strip().lower() if len(row) > 3 else ""
        allowed_mark = {"", "x", "✓", "✔", "đ", "s", "đúng", "sai", "true", "false"}
        if c2 not in allowed_mark or c3 not in allowed_mark:
            if not has_header:
                return None
        if len(row) == 4:
            if c2 in ("x", "✓", "✔", "đ", "đúng") and c3 == "":
                is_true = True
            elif c3 in ("x", "✓", "✔", "s", "sai") and c2 == "":
                is_true = False
        else:
            is_true = _parse_tf_value(c2)

        statements.append(
            {
                "key": stmt_key,
                "blocks": blocks,
                "is_true": is_true,
                "lock_position": False,
                "explanation_blocks": [],
            }
        )

    if not statements:
        return None
    return ClassifiedTable(kind="tf_statements_table", statements=statements)


def _try_mcq_options_table(table: TableNode) -> ClassifiedTable | None:
    """Detect borderless 1x4 or 2x2 layout tables containing MCQ options A./B./C./D."""
    if not table.rows or len(table.rows) > 4:
        return None
    if max((len(r) for r in table.rows), default=0) > 4:
        return None

    non_empty = [
        cell for row in table.rows for cell in row if cell.plain_text.strip() or cell.image_sha256s
    ]
    if len(non_empty) < 2 or len(non_empty) > 4:
        return None

    options: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for cell in non_empty:
        plain = cell.plain_text.strip()
        m_cell = _MCQ_OPT_CELL_RE.match(plain)
        if not m_cell:
            return None
        opt_key = m_cell.group(1)
        if opt_key in seen_keys:
            return None
        seen_keys.add(opt_key)

        body_text = re.sub(r"^\s*[A-D][\.\)]\s*", "", cell.text.strip(), count=1).strip()
        blocks: list[dict[str, Any]] = []
        if body_text:
            blocks.append({"type": "rich_text", "text": body_text})
        for sha in cell.image_sha256s:
            blocks.append(
                {
                    "type": "figure_ref",
                    "asset_id": None,
                    "asset_sha256": sha,
                    "placement": "center",
                    "width_cm": None,
                    "width_ratio": None,
                    "caption": "",
                }
            )

        is_correct = False
        for para in cell.paragraphs:
            for ht in para.highlighted_texts:
                if re.match(rf"^{opt_key}[\.\)]?$", ht.strip()):
                    is_correct = True
                    break
            if is_correct:
                break

        options.append(
            {
                "key": opt_key,
                "blocks": blocks,
                "is_correct": is_correct,
                "lock_position": False,
            }
        )

    if sum(1 for o in options if o["is_correct"]) != 1:
        for o in options:
            o["is_correct"] = False

    options.sort(key=lambda o: o["key"])
    return ClassifiedTable(kind="mcq_options_table", mcq_options=options)


def classify_table(table: TableNode) -> ClassifiedTable:
    """Classify a parsed DOCX TableNode into structured semantics."""
    grid = [[cell.text.strip() for cell in row] for row in table.rows]
    plain_grid = [[cell.plain_text.strip() for cell in row] for row in table.rows]

    full_plain = "\n".join("\t".join(r) for r in plain_grid)
    m_exam = _EXAM_HEADER_RE.search(full_plain)
    if m_exam and len(grid) <= 3:
        return ClassifiedTable(kind="exam_header", exam_index=int(m_exam.group(1)))

    ak = _try_answer_key(grid)
    if ak is not None:
        return ak

    tf_tbl = _try_tf_statements_table(table)
    if tf_tbl is not None:
        return tf_tbl

    mcq_tbl = _try_mcq_options_table(table)
    if mcq_tbl is not None:
        return mcq_tbl

    gs_h = _try_horizontal_grouped_stats(grid)
    if gs_h is not None:
        return gs_h

    gs_v = _try_vertical_grouped_stats(grid)
    if gs_v is not None:
        return gs_v

    headers = grid[0] if grid else []
    rows = grid[1:] if len(grid) > 1 else []
    return ClassifiedTable(
        kind="generic_table",
        block={
            "type": "generic_table",
            "headers": headers,
            "rows": rows,
            "alignments": None,
        },
    )

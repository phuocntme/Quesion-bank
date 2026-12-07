"""Excel (.xlsx) and UTF-8 BOM CSV (.csv) answer-key exporters (general/azota/zipgrade/qm)."""

from __future__ import annotations

import csv
import io
import re
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.services.exports.models import ExportExam, ExportQuestion, ExportSection

SUPPORTED_PRESETS = ("general", "azota", "zipgrade", "qm")
_HEX_RE = re.compile(r"^#?[0-9A-Fa-f]{6}$")
_INVALID_SHEET_CHARS_RE = re.compile(r"[\\/?*\[\]:]")

_TYPE_LABELS: dict[str, dict[str, str]] = {
    "general": {
        "mcq": "Trắc nghiệm",
        "true_false": "Đúng/Sai",
        "short_answer": "Trả lời ngắn",
        "essay": "Tự luận",
    },
    "azota": {
        "mcq": "TN",
        "true_false": "ĐS",
        "short_answer": "TLN",
        "essay": "TL",
    },
    "zipgrade": {
        "mcq": "MCQ",
        "true_false": "TF",
        "short_answer": "SA",
    },
    "qm": {
        "mcq": "MCQ",
        "true_false": "TF",
        "short_answer": "SA",
        "essay": "Essay",
    },
}

_PRESET_HEADERS: dict[str, list[str]] = {
    "general": ["Mã đề", "Phần", "Câu", "Dạng", "Đáp án", "Điểm"],
    "azota": ["Mã đề", "Câu", "Loại câu", "Đáp án", "Điểm"],
    "zipgrade": ["Exam Code", "Question", "Type", "Answer", "Points"],
    "qm": ["Question", "Type", "Answer", "Points"],
}


def _validate_preset(preset: str) -> str:
    if preset not in SUPPORTED_PRESETS:
        allowed = ", ".join(SUPPORTED_PRESETS)
        raise ValueError(f"Preset '{preset}' không hợp lệ. Hỗ trợ: {allowed}.")
    return preset


def _normalize_hex(hex_color: str, default: str = "1E3A8A") -> str:
    s = (hex_color or "").strip()
    if _HEX_RE.fullmatch(s):
        return s.lstrip("#").upper()
    return default


def _format_vn_num(val: float) -> str:
    rounded = round(float(val), 4)
    if rounded.is_integer():
        return str(int(rounded))
    return f"{rounded:g}".replace(".", ",")


def _resolve_question_points(
    q: ExportQuestion,
    section: ExportSection,
    exam: ExportExam,
) -> float | None:
    if q.points is not None:
        return float(q.points)

    if q.question_type == "essay":
        subs = q.payload_json.get("sub_questions", [])
        sub_pts = [
            float(s["points"]) for s in subs if isinstance(s, dict) and s.get("points") is not None
        ]
        if sub_pts:
            return round(sum(sub_pts), 4)

    policy = exam.scoring_policy_json or {}
    entry = policy.get(q.question_type)
    if isinstance(entry, dict):
        if q.question_type == "true_false" and entry.get("max_points") is not None:
            return float(entry["max_points"])
        if entry.get("points_per_question") is not None:
            return float(entry["points_per_question"])

    if section.target_points is not None and section.questions:
        return round(float(section.target_points) / len(section.questions), 4)

    return None


def _extract_answer_text(q: ExportQuestion, pts: float | None) -> str:
    qtype = q.question_type
    payload = q.payload_json or {}

    if qtype == "mcq":
        for opt in payload.get("options", []):
            if isinstance(opt, dict) and opt.get("is_correct"):
                return str(opt.get("key", "")).strip().upper()
        return ""

    if qtype == "true_false":
        tokens: list[str] = []
        for stmt in payload.get("statements", []):
            if not isinstance(stmt, dict):
                continue
            val = stmt.get("is_true")
            if val is True:
                tokens.append("Đ")
            elif val is False:
                tokens.append("S")
            else:
                tokens.append("?")
        return "-".join(tokens)

    if qtype == "short_answer":
        return str(payload.get("answer_display", "")).strip()

    if qtype == "essay":
        subs = payload.get("sub_questions", [])
        parts: list[str] = []
        for sub in subs:
            if not isinstance(sub, dict):
                continue
            key = str(sub.get("key", "")).strip()
            s_pts = sub.get("points")
            if s_pts is not None:
                parts.append(f"{key}) {_format_vn_num(float(s_pts))}đ")
            elif key:
                parts.append(f"{key})")
        if parts:
            return "; ".join(parts)
        if pts is not None:
            return f"Tự luận ({_format_vn_num(pts)}đ)"
        return "Tự luận"

    return ""


def _build_exam_rows(
    exam: ExportExam,
    *,
    preset: str,
    for_csv: bool,
) -> list[list[Any]]:
    exam_code = exam.code or exam.title
    rows: list[list[Any]] = []
    type_map = _TYPE_LABELS[preset]

    for sec in exam.sections:
        for q in sec.questions:
            if preset == "zipgrade" and q.question_type not in type_map:
                continue

            pts = _resolve_question_points(q, sec, exam)
            ans = _extract_answer_text(q, pts)
            qtype_label = type_map.get(q.question_type, q.question_type)
            if pts is None:
                pts_cell: Any = ""
            elif for_csv:
                pts_cell = f"{round(pts, 4):g}"
            else:
                pts_cell = round(pts, 4)

            if preset == "general":
                rows.append([exam_code, sec.part_label, q.number, qtype_label, ans, pts_cell])
            elif preset == "azota":
                rows.append([exam_code, q.number, qtype_label, ans, pts_cell])
            elif preset == "zipgrade":
                rows.append([exam_code, q.number, qtype_label, ans, pts_cell])
            elif preset == "qm":
                rows.append([q.number, qtype_label, ans, pts_cell])

    return rows


def _unique_sheet_name(raw_name: str, used: set[str]) -> str:
    cleaned = _INVALID_SHEET_CHARS_RE.sub("_", raw_name or "De").strip() or "De"
    base = cleaned[:31]
    candidate = base
    counter = 2
    while candidate in used:
        suffix = f"_{counter}"
        candidate = f"{base[: 31 - len(suffix)]}{suffix}"
        counter += 1
    used.add(candidate)
    return candidate


def _style_table_range(
    ws: Any,
    *,
    header_row: int,
    end_row: int,
    num_cols: int,
    primary_hex: str,
    center_cols: set[int] | None = None,
) -> None:
    thin = Side(border_style="thin", color="D1D5DB")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    hdr_fill = PatternFill(start_color=primary_hex, end_color=primary_hex, fill_type="solid")
    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=11, color="111827")

    for c in range(1, num_cols + 1):
        cell = ws.cell(row=header_row, column=c)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
    ws.row_dimensions[header_row].height = 24

    for r in range(header_row + 1, end_row + 1):
        for c in range(1, num_cols + 1):
            cell = ws.cell(row=r, column=c)
            cell.font = body_font
            cell.border = border
            horiz = "center" if (center_cols and c in center_cols) else "left"
            cell.alignment = Alignment(horizontal=horiz, vertical="center")


def _autofit_columns(ws: Any, min_width: int = 10, max_width: int = 44) -> None:
    for col_cells in ws.columns:
        max_len = 0
        col_idx = col_cells[0].column
        for cell in col_cells:
            val = "" if cell.value is None else str(cell.value)
            max_len = max(max_len, len(val))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(
            max(max_len + 4, min_width),
            max_width,
        )


def export_exams_xlsx(
    exams: list[ExportExam],
    *,
    preset: str = "general",
    primary_color_hex: str = "#1E3A8A",
) -> bytes:
    """Export one or more exams into a styled multi-sheet Excel workbook (.xlsx)."""
    checked_preset = _validate_preset(preset)
    primary_hex = _normalize_hex(primary_color_hex)

    wb = Workbook()
    overview_ws = wb.active
    overview_ws.title = "Tổng hợp"
    used_names = {"Tổng hợp"}

    title_font = Font(name="Calibri", size=14, bold=True, color=primary_hex)
    overview_ws.cell(row=1, column=1, value="BẢNG TỔNG HỢP ĐÁP ÁN").font = title_font

    summary_headers = [
        "STT",
        "Mã đề",
        "Tên đề thi",
        "Môn",
        "Khối",
        "Thời gian (phút)",
        "Tổng điểm",
        "Số câu hỏi",
    ]
    summary_start = 3
    for idx, h in enumerate(summary_headers, start=1):
        overview_ws.cell(row=summary_start, column=idx, value=h)

    cur_row = summary_start + 1
    for ex_idx, exam in enumerate(exams, start=1):
        q_count = sum(len(s.questions) for s in exam.sections)
        overview_ws.append(
            [
                ex_idx,
                exam.code or exam.title,
                exam.title,
                exam.subject_label,
                exam.grade_label or "",
                exam.duration_minutes,
                exam.total_points,
                q_count,
            ]
        )
        cur_row += 1

    _style_table_range(
        overview_ws,
        header_row=summary_start,
        end_row=max(summary_start, cur_row - 1),
        num_cols=len(summary_headers),
        primary_hex=primary_hex,
        center_cols={1, 2, 4, 5, 6, 7, 8},
    )

    # Combined answer table below summary on "Tổng hợp"
    combined_start = cur_row + 1
    preset_headers = list(_PRESET_HEADERS[checked_preset])
    combined_headers = ["Mã đề", *preset_headers] if checked_preset == "qm" else preset_headers
    for idx, h in enumerate(combined_headers, start=1):
        overview_ws.cell(row=combined_start, column=idx, value=h)

    combined_end = combined_start
    for exam in exams:
        exam_rows = _build_exam_rows(exam, preset=checked_preset, for_csv=False)
        for row in exam_rows:
            full_row = [exam.code or exam.title, *row] if checked_preset == "qm" else row
            overview_ws.append(full_row)
            combined_end += 1

    _style_table_range(
        overview_ws,
        header_row=combined_start,
        end_row=combined_end,
        num_cols=len(combined_headers),
        primary_hex=primary_hex,
        center_cols={1, 2, 3, len(combined_headers)},
    )
    _autofit_columns(overview_ws)

    # Dedicated sheet per exam
    for exam in exams:
        sheet_title = _unique_sheet_name(exam.code or exam.title, used_names)
        ws = wb.create_sheet(title=sheet_title)
        ws.append(preset_headers)
        exam_rows = _build_exam_rows(exam, preset=checked_preset, for_csv=False)
        for row in exam_rows:
            ws.append(row)

        center_cols = {1, 2, len(preset_headers)}
        if checked_preset == "general":
            center_cols = {1, 2, 3, 6}
        _style_table_range(
            ws,
            header_row=1,
            end_row=1 + len(exam_rows),
            num_cols=len(preset_headers),
            primary_hex=primary_hex,
            center_cols=center_cols,
        )
        ws.freeze_panes = "A2"
        _autofit_columns(ws)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_exams_csv(
    exams: list[ExportExam],
    *,
    preset: str = "general",
) -> bytes:
    """Export one or more exams into UTF-8 BOM CSV bytes compatible with Microsoft Excel."""
    checked_preset = _validate_preset(preset)
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    writer.writerow(_PRESET_HEADERS[checked_preset])
    for exam in exams:
        for row in _build_exam_rows(exam, preset=checked_preset, for_csv=True):
            writer.writerow(row)
    return buf.getvalue().encode("utf-8-sig")

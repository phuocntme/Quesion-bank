"""Unit tests for Excel (.xlsx) and UTF-8 BOM CSV (.csv) spreadsheet exporters."""

from __future__ import annotations

import csv
import io

import openpyxl
import pytest

from app.services.exports.models import ExportExam, ExportQuestion, ExportSection
from app.services.exports.spreadsheet_exporter import export_exams_csv, export_exams_xlsx


def _sample_exams() -> list[ExportExam]:
    q1 = ExportQuestion(
        id="q1",
        number=1,
        question_type="mcq",
        stem_blocks=[{"type": "rich_text", "text": "Hàm số đồng biến?"}],
        payload_json={
            "options": [
                {"key": "A", "blocks": [{"type": "rich_text", "text": "1"}], "is_correct": False},
                {"key": "B", "blocks": [{"type": "rich_text", "text": "2"}], "is_correct": True},
                {"key": "C", "blocks": [{"type": "rich_text", "text": "3"}], "is_correct": False},
                {"key": "D", "blocks": [{"type": "rich_text", "text": "4"}], "is_correct": False},
            ]
        },
        solution_blocks=[],
        points=0.25,
    )
    q2 = ExportQuestion(
        id="q2",
        number=2,
        question_type="true_false",
        stem_blocks=[{"type": "rich_text", "text": "Xét tính đúng sai:"}],
        payload_json={
            "statements": [
                {"key": "a", "blocks": [{"type": "rich_text", "text": "s1"}], "is_true": True},
                {"key": "b", "blocks": [{"type": "rich_text", "text": "s2"}], "is_true": False},
                {"key": "c", "blocks": [{"type": "rich_text", "text": "s3"}], "is_true": True},
                {"key": "d", "blocks": [{"type": "rich_text", "text": "s4"}], "is_true": False},
            ]
        },
        solution_blocks=[],
        points=1.0,
    )
    q3 = ExportQuestion(
        id="q3",
        number=3,
        question_type="short_answer",
        stem_blocks=[{"type": "rich_text", "text": "Tính giá trị $m$."}],
        payload_json={"answer_display": "-1,5", "accepted_values": ["-1,5"]},
        solution_blocks=[],
        points=0.5,
    )
    q4 = ExportQuestion(
        id="q4",
        number=4,
        question_type="essay",
        stem_blocks=[{"type": "rich_text", "text": "Giải phương trình:"}],
        payload_json={
            "sub_questions": [
                {"key": "a", "prompt_blocks": [], "points": 0.5, "solution_blocks": []},
                {"key": "b", "prompt_blocks": [], "points": 0.5, "solution_blocks": []},
            ]
        },
        solution_blocks=[],
    )

    exam1 = ExportExam(
        id="e1",
        title="Đề ôn tập số 1",
        code="101",
        school_year="2025-2026",
        grade_label="12",
        duration_minutes=90,
        total_points=10.0,
        sections=[
            ExportSection(part_label="I", title="Trắc nghiệm", question_type="mcq", questions=[q1]),
            ExportSection(
                part_label="II",
                title="Đúng/Sai",
                question_type="true_false",
                questions=[q2],
            ),
            ExportSection(
                part_label="III",
                title="Trả lời ngắn",
                question_type="short_answer",
                questions=[q3],
            ),
            ExportSection(part_label="IV", title="Tự luận", question_type="essay", questions=[q4]),
        ],
    )

    q1_b = ExportQuestion(
        id="q1b",
        number=1,
        question_type="mcq",
        stem_blocks=[{"type": "rich_text", "text": "Câu 1 đề 102"}],
        payload_json={
            "options": [
                {"key": "A", "blocks": [], "is_correct": False},
                {"key": "B", "blocks": [], "is_correct": False},
                {"key": "C", "blocks": [], "is_correct": True},
                {"key": "D", "blocks": [], "is_correct": False},
            ]
        },
        solution_blocks=[],
        points=0.25,
    )
    exam2 = ExportExam(
        id="e2",
        title="Đề ôn tập số 2",
        code="102",
        school_year="2025-2026",
        grade_label="12",
        sections=[
            ExportSection(
                part_label="I",
                title="Trắc nghiệm",
                question_type="mcq",
                questions=[q1_b],
            )
        ],
    )
    return [exam1, exam2]


def test_export_exams_xlsx_multisheet_and_presets():
    exams = _sample_exams()
    raw = export_exams_xlsx(exams, preset="general", primary_color_hex="#0F766E")
    wb = openpyxl.load_workbook(io.BytesIO(raw))

    assert wb.sheetnames == ["Tổng hợp", "101", "102"]

    ws_101 = wb["101"]
    headers = [ws_101.cell(row=1, column=c).value for c in range(1, 7)]
    assert headers == ["Mã đề", "Phần", "Câu", "Dạng", "Đáp án", "Điểm"]
    fill_rgb = str(ws_101.cell(row=1, column=1).fill.start_color.rgb)
    assert fill_rgb.endswith("0F766E")

    rows_101 = [
        [ws_101.cell(row=r, column=c).value for c in range(1, 7)]
        for r in range(2, ws_101.max_row + 1)
    ]
    assert rows_101 == [
        ["101", "I", 1, "Trắc nghiệm", "B", 0.25],
        ["101", "II", 2, "Đúng/Sai", "Đ-S-Đ-S", 1.0],
        ["101", "III", 3, "Trả lời ngắn", "-1,5", 0.5],
        ["101", "IV", 4, "Tự luận", "a) 0,5đ; b) 0,5đ", 1.0],
    ]

    # ZipGrade preset excludes essay questions
    zg_raw = export_exams_xlsx(exams, preset="zipgrade")
    zg_wb = openpyxl.load_workbook(io.BytesIO(zg_raw))
    zg_101 = zg_wb["101"]
    assert [zg_101.cell(row=1, column=c).value for c in range(1, 6)] == [
        "Exam Code",
        "Question",
        "Type",
        "Answer",
        "Points",
    ]
    assert zg_101.max_row == 4  # header + 3 objective questions (essay skipped)

    # QM preset exact 4 columns
    qm_raw = export_exams_xlsx(exams, preset="qm")
    qm_wb = openpyxl.load_workbook(io.BytesIO(qm_raw))
    qm_101 = qm_wb["101"]
    assert [qm_101.cell(row=1, column=c).value for c in range(1, 5)] == [
        "Question",
        "Type",
        "Answer",
        "Points",
    ]
    assert qm_101.cell(row=2, column=3).value == "B"


@pytest.mark.parametrize(
    ("preset", "expected_header", "expected_first_row"),
    [
        (
            "general",
            ["Mã đề", "Phần", "Câu", "Dạng", "Đáp án", "Điểm"],
            ["101", "I", "1", "Trắc nghiệm", "B", "0.25"],
        ),
        (
            "azota",
            ["Mã đề", "Câu", "Loại câu", "Đáp án", "Điểm"],
            ["101", "1", "TN", "B", "0.25"],
        ),
        (
            "zipgrade",
            ["Exam Code", "Question", "Type", "Answer", "Points"],
            ["101", "1", "MCQ", "B", "0.25"],
        ),
        (
            "qm",
            ["Question", "Type", "Answer", "Points"],
            ["1", "MCQ", "B", "0.25"],
        ),
    ],
)
def test_export_exams_csv_utf8_bom_all_presets(
    preset: str,
    expected_header: list[str],
    expected_first_row: list[str],
):
    exams = _sample_exams()
    csv_bytes = export_exams_csv(exams, preset=preset)
    assert csv_bytes.startswith(b"\xef\xbb\xbf")

    decoded = csv_bytes.decode("utf-8-sig")
    parsed = list(csv.reader(io.StringIO(decoded)))
    assert parsed[0] == expected_header
    assert parsed[1] == expected_first_row

    if preset == "zipgrade":
        # Essay excluded: 3 from exam 101 + 1 from exam 102 + 1 header = 5 rows
        assert len(parsed) == 5
    else:
        # 4 from exam 101 + 1 from exam 102 + 1 header = 6 rows
        assert len(parsed) == 6
        assert parsed[2][-2] == "Đ-S-Đ-S"
        assert parsed[3][-2] == "-1,5"


def test_spreadsheet_invalid_preset_raises():
    with pytest.raises(ValueError):
        export_exams_xlsx(_sample_exams(), preset="unknown")
    with pytest.raises(ValueError):
        export_exams_csv(_sample_exams(), preset="unknown")

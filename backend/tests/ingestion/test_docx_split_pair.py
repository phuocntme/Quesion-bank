"""Tests for 2-file split-pair DOCX ingestion (21/21 matched) and negative QA cases."""

from __future__ import annotations

import io
import zipfile

from app.services.ingestion.matcher import parse_docx_combined, parse_docx_split_pair
from app.services.ingestion.qa_validator import (
    _has_unbalanced_latex,
    validate_exam_section_points,
    validate_question_draft,
)

_CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="png" ContentType="image/png"/>
  <Default Extension="bin" ContentType="application/vnd.openxmlformats-officedocument.oleObject"/>
  <Override PartName="/word/document.xml"
    ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>
"""

_ROOT_RELS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1"
    Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
    Target="word/document.xml"/>
</Relationships>
"""

# Minimal 1x1 transparent PNG bytes
_TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc```\x00\x00"
    b"\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _xml_escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _p_xml(text: str = "", *, highlight_prefix: str | None = None, has_image: bool = False) -> str:
    parts: list[str] = []
    if highlight_prefix and text.startswith(highlight_prefix):
        rest = text[len(highlight_prefix) :]
        parts.append(
            f'<w:r><w:rPr><w:color w:val="FFFFFF"/>'
            f'<w:shd w:val="clear" w:color="auto" w:fill="C8102E"/></w:rPr>'
            f'<w:t xml:space="preserve">{_xml_escape(highlight_prefix)}</w:t></w:r>'
        )
        parts.append(f'<w:r><w:t xml:space="preserve">{_xml_escape(rest)}</w:t></w:r>')
    elif text:
        parts.append(f'<w:r><w:t xml:space="preserve">{_xml_escape(text)}</w:t></w:r>')
    if has_image:
        parts.append(
            "<w:r><w:drawing><wp:inline><a:graphic><a:graphicData><pic:pic><pic:blipFill>"
            '<a:blip r:embed="rImg1"/>'
            "</pic:blipFill></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>"
        )
    return f"<w:p>{''.join(parts)}</w:p>"


def _tbl_xml(rows: list[list[str]]) -> str:
    trs = []
    for row in rows:
        tcs = "".join(f"<w:tc>{_p_xml(c)}</w:tc>" for c in row)
        trs.append(f"<w:tr>{tcs}</w:tr>")
    return f"<w:tbl>{''.join(trs)}</w:tbl>"


def _build_docx(
    body_xml_items: list[str],
    *,
    with_image: bool = False,
    with_ole: bool = False,
) -> bytes:
    rels = []
    if with_image:
        rels.append(
            '<Relationship Id="rImg1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
            'Target="media/image1.png"/>'
        )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(rels)
        + "</Relationships>"
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f"<w:body>{''.join(body_xml_items)}<w:sectPr/></w:body></w:document>"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", _CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", _ROOT_RELS_XML)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
        zf.writestr("word/document.xml", doc_xml)
        if with_image:
            zf.writestr("word/media/image1.png", _TINY_PNG)
        if with_ole:
            zf.writestr("word/embeddings/oleObject1.bin", b"fake-ole-binary")
    return buf.getvalue()


def _build_split_pair_21() -> tuple[bytes, bytes]:
    exam_items: list[str] = [_p_xml("PHẦN I. Trắc nghiệm nhiều phương án")]
    for i in range(1, 13):
        exam_items.append(_p_xml(f"Câu {i}. Tính giá trị biểu thức {i}.", has_image=(i == 1)))
        exam_items.append(_p_xml("\tA. 1\tB. 2\tC. 3\tD. 4"))

    exam_items.append(_p_xml("PHẦN II. Trắc nghiệm đúng sai"))
    for i in range(1, 3):
        exam_items.append(_p_xml(f"Câu {i}. Xét hàm số bậc ba."))
        exam_items.extend(
            [
                _p_xml("a) Đạo hàm bậc hai"),
                _p_xml("b) Cực trị"),
                _p_xml("c) Tiệm cận"),
                _p_xml("d) Giá trị"),
            ]
        )

    exam_items.append(_p_xml("PHẦN III. Trả lời ngắn"))
    for i in range(1, 5):
        exam_items.append(_p_xml(f"Câu {i}. Tìm kết quả câu {i}."))

    exam_items.append(_p_xml("PHẦN IV. Tự luận"))
    for i in range(1, 4):
        exam_items.append(_p_xml(f"Câu {i}. Giải bài tự luận {i}."))
        exam_items.append(_p_xml("a) Ý thứ nhất. (0,25 điểm)"))
        exam_items.append(_p_xml("b) Ý thứ hai. (0,25 điểm)"))
        exam_items.append(_p_xml("c) Ý thứ ba. (0,25 điểm)"))

    # File B: Answer keys + Detailed solutions
    sol_items: list[str] = [
        _p_xml("ĐÁP ÁN ĐỀ SỐ 1"),
        _tbl_xml([["Câu", *[str(i) for i in range(1, 13)]], ["Chọn", *(["B"] * 12)]]),
        _tbl_xml(
            [
                ["Câu", "Ý a)", "Ý b)", "Ý c)", "Ý d)"],
                ["1", "Đúng", "Sai", "Đúng", "Sai"],
                ["2", "Đúng", "Sai", "Đúng", "Sai"],
            ]
        ),
        _tbl_xml([["Câu", "1", "2", "3", "4"], ["Đáp án", "2", "1,5", "-3", "100"]]),
        _p_xml("LỜI GIẢI CHI TIẾT ĐỀ SỐ 1"),
        _p_xml("PHẦN I. Trắc nghiệm nhiều phương án"),
    ]
    for i in range(1, 13):
        sol_items.append(_p_xml(f"Câu {i}. Tính giá trị biểu thức {i}."))
        sol_items.append(_p_xml("B. 2", highlight_prefix="B."))
        sol_items.append(_p_xml("Lời giải."))
        sol_items.append(_p_xml(f"Ta chọn đáp án B cho câu {i}."))

    sol_items.append(_p_xml("PHẦN II. Trắc nghiệm đúng sai"))
    for i in range(1, 3):
        sol_items.append(_p_xml(f"Câu {i}. Xét hàm số bậc ba."))
        sol_items.append(_p_xml("a) Đạo hàm bậc hai\tĐúng"))
        sol_items.append(_p_xml("b) Cực trị\tSai"))
        sol_items.append(_p_xml("c) Tiệm cận\tĐúng"))
        sol_items.append(_p_xml("d) Giá trị\tSai"))
        sol_items.append(_p_xml("Lời giải."))
        sol_items.append(_p_xml(f"Giải thích chi tiết câu đúng sai {i}."))

    sol_items.append(_p_xml("PHẦN III. Trả lời ngắn"))
    sa_ans = ["2", "1,5", "-3", "100"]
    for i in range(1, 5):
        sol_items.append(_p_xml(f"Câu {i}. Tìm kết quả câu {i}."))
        sol_items.append(_p_xml(f"Đáp số: {sa_ans[i - 1]}"))
        sol_items.append(_p_xml("Lời giải."))
        sol_items.append(_p_xml(f"Tính toán được {sa_ans[i - 1]}."))

    sol_items.append(_p_xml("PHẦN IV. Tự luận"))
    for i in range(1, 4):
        sol_items.append(_p_xml(f"Câu {i}. Giải bài tự luận {i}."))
        sol_items.append(_p_xml("Lời giải."))
        sol_items.append(_p_xml(f"Trình bày đầy đủ ý a, b, c cho bài {i}."))

    return _build_docx(exam_items, with_image=True), _build_docx(sol_items, with_image=True)


def test_split_pair_21_questions_matched_three_way():
    exam_bytes, sol_bytes = _build_split_pair_21()
    res = parse_docx_split_pair(exam_bytes, sol_bytes)

    assert len(res.items) == 21
    assert all(it.match_status == "matched" for it in res.items)
    assert all(len(it.warnings_json) == 0 for it in res.items)
    # Image in both files deduplicated by SHA-256 into 1 asset
    assert len(res.images) == 1


def test_negative_answer_mismatch_missing_solution_and_ole():
    exam_bytes = _build_docx(
        [
            _p_xml("PHẦN I. MCQ"),
            _p_xml("Câu 1. Đề bài 1."),
            _p_xml("\tA. 1\tB. 2\tC. 3\tD. 4"),
            _p_xml("Câu 2. Đề bài thiếu lời giải."),
            _p_xml("\tA. 1\tB. 2\tC. 3\tD. 4"),
            _p_xml("Câu 3. Đề bài thiếu cả đáp án và lời giải."),
            _p_xml("\tA. 1\tB. 2\tC. 3\tD. 4"),
        ],
        with_ole=True,
    )
    sol_bytes = _build_docx(
        [
            _p_xml("ĐÁP ÁN ĐỀ SỐ 1"),
            _tbl_xml([["Câu", "1", "2"], ["Chọn", "A", "C"]]),
            _p_xml("LỜI GIẢI CHI TIẾT ĐỀ SỐ 1"),
            _p_xml("PHẦN I. MCQ"),
            _p_xml("Câu 1. Đề bài 1."),
            _p_xml("B. 2", highlight_prefix="B."),
            _p_xml("Lời giải."),
            _p_xml("Giải ra B."),
        ]
    )
    res = parse_docx_split_pair(exam_bytes, sol_bytes)
    assert len(res.items) == 3

    q1, q2, q3 = res.items
    assert q1.match_status == "answer_conflict"
    q1_codes = {w["code"] for w in q1.warnings_json}
    assert "ANSWER_MISMATCH" in q1_codes
    assert "LEGACY_OLE_EQUATION" in q1_codes

    assert q2.match_status == "missing_solution"
    assert any(w["code"] == "MISSING_SOLUTION" for w in q2.warnings_json)

    assert q3.match_status == "missing_answer"
    q3_codes = {w["code"] for w in q3.warnings_json}
    assert "MISSING_ANSWER" in q3_codes
    assert "MISSING_SOLUTION" in q3_codes

    # Also test inline <w:object> detection in combined DOCX
    ole_inline_doc = _build_docx(
        [
            _p_xml("PHẦN III. Trả lời ngắn"),
            "<w:p><w:r><w:t>Câu 1. </w:t><w:object><w:t>eq</w:t></w:object></w:r></w:p>",
        ]
    )
    ole_res = parse_docx_combined(ole_inline_doc)
    assert any(w["code"] == "LEGACY_OLE_EQUATION" for w in ole_res.items[0].warnings_json)


def test_qa_validator_short_answer_and_latex_braces():
    warns = validate_question_draft(
        question_type="short_answer",
        stem_blocks=[{"type": "rich_text", "text": r"Tính $\frac{1}{2$"}],
        payload_json={"answer_display": "12.34"},
        solution_blocks=[{"type": "rich_text", "text": "Lời giải"}],
    )
    codes = {w["code"] for w in warns}
    assert "SHORT_ANSWER_TOO_LONG" in codes
    assert "SHORT_ANSWER_DECIMAL_SEP" in codes
    assert "LATEX_UNBALANCED_BRACES" in codes

    # Relaxed per-question overrides work cleanly without changing DB schema
    relaxed_warns = validate_question_draft(
        question_type="short_answer",
        stem_blocks=[{"type": "rich_text", "text": r"Tính $\frac{1}{2}$"}],
        payload_json={
            "answer_display": "12.345",
            "decimal_separator": ".",
            "max_cells_override": 8,
        },
        solution_blocks=[{"type": "rich_text", "text": "Lời giải"}],
    )
    assert relaxed_warns == []


def test_has_unbalanced_latex_escaped_dollars_and_braces():
    assert _has_unbalanced_latex(r"Giá 10\$ và 20\$.") is False
    assert _has_unbalanced_latex(r"Biểu thức \\$x + 1$") is False
    assert _has_unbalanced_latex(r"$a + \$100$") is False
    assert _has_unbalanced_latex(r"$\{x\} + \frac{1}{2}$") is False
    assert _has_unbalanced_latex(r"$$a + \$1 + \frac{1}{2}$$") is False

    assert _has_unbalanced_latex(r"Biểu thức \\$x + 1") is True
    assert _has_unbalanced_latex(r"$a + \$100") is True
    assert _has_unbalanced_latex(r"$$a + \$1$") is True


def test_validate_exam_section_points_mismatch_and_summary():
    scoring_policy = {
        "mcq": {"points_per_question": 0.25},
        "essay": {"section_total_points": 3.0},
    }
    mismatch_items = [
        {
            "exam_index": 1,
            "question_type": "essay",
            "match_status": "matched",
            "payload_json": {"sub_questions": [{"key": "a", "points": 1.0}]},
        },
        {
            "exam_index": 1,
            "question_type": "essay",
            "match_status": "matched",
            "payload_json": {"sub_questions": [{"key": "a", "points": 1.0}]},
        },
    ]
    warns = validate_exam_section_points(mismatch_items, scoring_policy)
    assert len(warns) == 1
    assert warns[0]["code"] == "ESSAY_SECTION_POINTS_MISMATCH"

    matching_items = [
        {
            "exam_index": 1,
            "question_type": "essay",
            "match_status": "matched",
            "payload_json": {"sub_questions": [{"key": "a", "points": 1.5}]},
        },
        {
            "exam_index": 1,
            "question_type": "essay",
            "match_status": "matched",
            "payload_json": {"sub_questions": [{"key": "a", "points": 1.5}]},
        },
    ]
    assert validate_exam_section_points(matching_items, scoring_policy) == []

    # Partial fixture (3 essays * 0.75 = 2.25 != 3.0) reports in summary without polluting items
    exam_bytes, sol_bytes = _build_split_pair_21()
    res = parse_docx_split_pair(exam_bytes, sol_bytes, scoring_policy=scoring_policy)
    assert len(res.items) == 21
    assert all(len(it.warnings_json) == 0 for it in res.items)
    assert len(res.summary["section_warnings"]) == 1
    assert res.summary["section_warnings"][0]["code"] == "ESSAY_SECTION_POINTS_MISMATCH"

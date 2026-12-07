"""Unit tests for XeLaTeX builder, macros, B&W mode, tables, and .tex ZIP archive."""

from __future__ import annotations

import io
import zipfile

from app.services.exports.latex_builder import (
    build_collection_latex,
    build_exam_latex,
    build_tex_zip_bytes,
)
from app.services.exports.models import (
    ExportAssetData,
    ExportBranding,
    ExportCollectionData,
    ExportExam,
    ExportQuestion,
    ExportSection,
)

_TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc```\x00\x00"
    b"\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _sample_exam_and_assets() -> tuple[ExportExam, dict[str, ExportAssetData]]:
    assets = {
        "a1": ExportAssetData(
            id="a1",
            kind="image",
            file_bytes=_TINY_PNG,
            ext="png",
            sha256="abc123",
            caption="Hình minh họa",
        ),
        "a2": ExportAssetData(
            id="a2",
            kind="image",
            file_bytes=_TINY_PNG,
            ext="png",
            sha256="def456",
        ),
    }
    q1 = ExportQuestion(
        id="q1",
        number=1,
        question_type="mcq",
        stem_blocks=[
            {"type": "rich_text", "text": "Cho hàm số $y = x^2 - 1$ đạt cực tiểu tại:"},
            {
                "type": "figure_ref",
                "asset_id": "a1",
                "placement": "right_beside",
                "width_ratio": 0.35,
            },
            {
                "type": "figure_ref",
                "asset_id": "a2",
                "placement": "right_beside",
                "width_ratio": 0.60,
            },
        ],
        payload_json={
            "options": [
                {
                    "key": "A",
                    "blocks": [{"type": "rich_text", "text": "$x = 1$"}],
                    "is_correct": False,
                },
                {
                    "key": "B",
                    "blocks": [{"type": "rich_text", "text": "$x = 0$"}],
                    "is_correct": True,
                },
                {
                    "key": "C",
                    "blocks": [{"type": "rich_text", "text": "$x = -1$"}],
                    "is_correct": False,
                },
                {
                    "key": "D",
                    "blocks": [{"type": "rich_text", "text": "$x = 2$"}],
                    "is_correct": False,
                },
            ]
        },
        solution_blocks=[
            {"type": "rich_text", "text": r"Ta có $y' = 2x = 0 \Leftrightarrow x = 0$."},
        ],
    )
    q2 = ExportQuestion(
        id="q2",
        number=2,
        question_type="short_answer",
        stem_blocks=[
            {
                "type": "grouped_stats_table",
                "orientation": "horizontal",
                "group_header": "Nhóm",
                "groups": [
                    {"label": "[0; 2)", "lower": 0, "upper": 2},
                    {"label": "[2; 4]", "lower": 2, "upper": 4},
                ],
                "series": [{"label": "Tần số", "values": [3, 7], "summary_label": "n = 10"}],
                "show_cumulative": True,
            },
            {
                "type": "generic_table",
                "headers": ["Cột 1", "Cột 2"],
                "rows": [["Trái", "Phải"]],
                "alignments": ["left", "right"],
            },
        ],
        payload_json={"answer_display": "-1,5"},
        solution_blocks=[{"type": "rich_text", "text": "Đáp số $-1,5$."}],
    )
    exam = ExportExam(
        id="ex1",
        title="Đề số 1",
        sections=[
            ExportSection(
                part_label="I",
                title="Trắc nghiệm",
                question_type="mcq",
                questions=[q1],
            ),
            ExportSection(
                part_label="III",
                title="Trả lời ngắn",
                question_type="short_answer",
                questions=[q2],
            ),
        ],
    )
    return exam, assets


def test_latex_builder_preamble_immini_mcq_bw_and_zip():
    exam, assets = _sample_exam_and_assets()
    branding = ExportBranding(
        name="Trường THPT Mẫu",
        org_name="Sở GDĐT",
        author_name="GV Toán",
        font_family="tex_gyre_termes",
        watermark_text="DỰ THẢO",
    )

    tex, asset_files = build_exam_latex(
        exam,
        branding,
        assets,
        mode="full_solution",
        bw_mode=False,
    )

    # Preamble invariants
    assert r"\usepackage{fontspec}" in tex
    assert r"\setmainfont{TeX Gyre Termes}" in tex
    assert "vietnam" not in tex
    assert "fontenc" not in tex
    assert "wrapfig" not in tex
    assert r"\settowidth" in tex
    assert r"\qbankimmini[0.35]" in tex
    # width_ratio=0.60 (> 0.45) falls back to center instead of a second \qbankimmini
    assert tex.count(r"\qbankimmini[") == 1
    assert r"\qbankmcq{" in tex
    assert "Tần số tích lũy" in tex
    assert r"\begin{tabular}{|l|r|}" in tex
    assert r"\AddToShipoutPictureBG" in tex
    assert "assets/img_abc123.png" in asset_files

    # B&W mode swaps accent to #1F2937
    tex_bw, _ = build_exam_latex(exam, branding, assets, mode="full_solution", bw_mode=True)
    assert r"\definecolor{qbankAccent}{HTML}{1F2937}" in tex_bw

    # Booklet mode includes cover, foreword, TOC
    collection = ExportCollectionData(
        id="col1",
        title="Tuyển tập Toán 12",
        subtitle="Ôn tập HK1",
        foreword_markdown="Lời nói đầu $2 + 2 = 4$.",
        include_toc=True,
        exams=[exam],
    )
    booklet_tex, booklet_assets = build_collection_latex(collection, branding, assets)
    assert r"\tableofcontents" in booklet_tex
    assert "Tuyển tập Toán 12" in booklet_tex

    zip_bytes = build_tex_zip_bytes(booklet_tex, booklet_assets, title="Tuyen tap")
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        names = set(zf.namelist())
        assert "main.tex" in names
        assert "README.txt" in names
        assert "assets/img_abc123.png" in names

"""E2E and offline fallback tests for DOCX export (batch Pandoc OMML + 300 DPI PNG)."""

from __future__ import annotations

import io
import zipfile

import pytest
from lxml import etree

from app.core.config import Settings
from app.schemas.figures import FunctionPlot2DSpec, VariationTableSpec
from app.services.export.docx_exporter import export_collection_docx, export_exam_docx
from app.services.export.models import (
    ExportAssetData,
    ExportBranding,
    ExportCollectionData,
    ExportExam,
    ExportQuestion,
    ExportSection,
)
from app.services.export.omml_writer import M, W
from app.services.export.toolchain import ToolchainRunner

_ExamBundle = tuple[ExportExam, ExportBranding, dict[str, ExportAssetData]]


def _rt(text: str) -> list[dict[str, str]]:
    return [{"type": "rich_text", "text": text}]


def _build_realistic_exam_bundle() -> _ExamBundle:
    vt_spec = VariationTableSpec(
        points=[
            {"x": r"-\infty", "deriv_mark": "", "y_pos": "bot", "y_text": r"-\infty"},
            {"x": "-1", "deriv_mark": "0", "y_pos": "top", "y_text": "2"},
            {"x": "1", "deriv_mark": "0", "y_pos": "bot", "y_text": "-2"},
            {"x": r"+\infty", "deriv_mark": "", "y_pos": "top", "y_text": r"+\infty"},
        ],
        interval_signs=["+", "-", "+"],
    )
    plot_spec = FunctionPlot2DSpec(
        x_min=-3,
        x_max=3,
        y_min=-3,
        y_max=4,
        curves=[{"expr": "x^3 - 3*x", "color": "#1D4ED8"}],
        points=[{"x": -1, "y": 2, "label": "A(-1; 2)", "project_axes": True}],
    )

    vt_asset = ExportAssetData(
        id="asset-vt-1",
        kind="variation_table",
        spec_json=vt_spec.model_dump(),
        width_cm=11.0,
        caption="Bảng biến thiên hàm số bậc ba",
    )
    plot_asset = ExportAssetData(
        id="asset-plot-1",
        kind="function_plot_2d",
        spec_json=plot_spec.model_dump(),
        width_cm=7.0,
        caption="Đồ thị minh họa",
    )
    assets_map = {
        vt_asset.id: vt_asset,
        plot_asset.id: plot_asset,
    }

    q_mcq = ExportQuestion(
        id="q-mcq",
        number=1,
        question_type="mcq",
        stem_blocks=[
            {
                "type": "rich_text",
                "text": r"Cho hàm số $f(x) = \frac{x^2 - 1}{x - 1}$ và bảng biến thiên:",
            },
            {
                "type": "figure_ref",
                "asset_id": vt_asset.id,
                "asset_kind": "variation_table",
                "placement": "center",
                "width_cm": 11.0,
                "caption": "Bảng biến thiên",
            },
        ],
        payload_json={
            "options": [
                {"key": "A", "blocks": _rt("$x = 0$"), "is_correct": False},
                {"key": "B", "blocks": _rt("$x = -1$"), "is_correct": True},
                {"key": "C", "blocks": _rt("$x = 1$"), "is_correct": False},
                {"key": "D", "blocks": _rt("$x = 2$"), "is_correct": False},
            ]
        },
        solution_blocks=_rt(r"Quan sát bảng biến thiên ta thấy $f'(x)$ đổi dấu tại $x = -1$."),
        points=0.25,
    )

    q_tf = ExportQuestion(
        id="q-tf",
        number=2,
        question_type="true_false",
        stem_blocks=_rt(r"Xét hàm số $y = x^3 - 3x$ trên $\mathbb{R}$."),
        payload_json={
            "statements": [
                {
                    "key": "a",
                    "blocks": _rt(r"Đạo hàm là $y' = 3x^2 - 3$."),
                    "is_true": True,
                    "explanation_blocks": _rt(r"Đúng vì $(x^3 - 3x)' = 3x^2 - 3$."),
                },
                {
                    "key": "b",
                    "blocks": _rt(r"$\lim_{x \to +\infty} y = -\infty$."),
                    "is_true": False,
                    "explanation_blocks": [],
                },
                {
                    "key": "c",
                    "blocks": _rt(r"Hàm số đạt cực đại tại $x = -1$."),
                    "is_true": True,
                    "explanation_blocks": [],
                },
                {
                    "key": "d",
                    "blocks": _rt(r"Giá trị nhỏ nhất trên $[0; 2]$ là $-3$."),
                    "is_true": False,
                    "explanation_blocks": [],
                },
            ]
        },
        solution_blocks=[],
        points=1.0,
    )

    q_sa = ExportQuestion(
        id="q-sa",
        number=3,
        question_type="short_answer",
        stem_blocks=[
            {"type": "rich_text", "text": "Bảng thống kê điểm kiểm tra của lớp 12A1:"},
            {
                "type": "grouped_stats_table",
                "orientation": "horizontal",
                "group_header": "Điểm",
                "groups": [
                    {
                        "label": "[0; 4)",
                        "lower": 0,
                        "upper": 4,
                        "lower_closed": True,
                        "upper_closed": False,
                    },
                    {
                        "label": "[4; 7)",
                        "lower": 4,
                        "upper": 7,
                        "lower_closed": True,
                        "upper_closed": False,
                    },
                    {
                        "label": "[7; 10]",
                        "lower": 7,
                        "upper": 10,
                        "lower_closed": True,
                        "upper_closed": True,
                    },
                ],
                "value_kind": "frequency",
                "unit_suffix": "",
                "series": [
                    {
                        "label": "Số học sinh",
                        "values": [2, 10, 8],
                        "summary_label": "n = 20",
                    }
                ],
                "summary_col_header": "Tổng",
                "show_midpoints": True,
                "show_cumulative": True,
            },
        ],
        payload_json={"answer_display": "-1,5", "accepted_values": ["-1,5"]},
        solution_blocks=_rt(r"Kết quả tính toán là $\frac{-3}{2} = -1{,}5$."),
        points=0.5,
    )

    q_essay = ExportQuestion(
        id="q-essay",
        number=4,
        question_type="essay",
        stem_blocks=[
            {"type": "rich_text", "text": r"Cho đồ thị $(C)$ của hàm số $y = x^3 - 3x$:"},
            {
                "type": "figure_ref",
                "asset_id": plot_asset.id,
                "asset_kind": "function_plot_2d",
                "placement": "right_beside",
                "width_ratio": 0.38,
                "caption": "Đồ thị $(C)$",
            },
        ],
        payload_json={
            "sub_questions": [
                {
                    "key": "a",
                    "prompt_blocks": _rt(r"Tính tích phân $\int_0^1 x^2\,dx$."),
                    "points": 0.5,
                    "solution_blocks": _rt(r"Ta có: $$\int_0^1 x^2\,dx = \frac{1}{3}$$"),
                },
                {
                    "key": "b",
                    "prompt_blocks": _rt("Biện luận số nghiệm phương trình."),
                    "points": 0.5,
                    "solution_blocks": _rt(r"Dựa vào đồ thị ta có $-2 < m < 2$."),
                },
            ]
        },
        solution_blocks=[],
        points=1.0,
    )

    exam = ExportExam(
        id="exam-e2e-1",
        title="Đề kiểm tra cuối kì I — Toán 12",
        code="101",
        school_year="2025-2026",
        subject_label="Toán",
        grade_label="12",
        duration_minutes=90,
        total_points=10.0,
        short_answer_max_cells=4,
        sections=[
            ExportSection(
                part_label="I",
                title="Trắc nghiệm nhiều phương án",
                question_type="mcq",
                questions=[q_mcq],
            ),
            ExportSection(
                part_label="II",
                title="Trắc nghiệm đúng sai",
                question_type="true_false",
                questions=[q_tf],
            ),
            ExportSection(
                part_label="III",
                title="Trả lời ngắn",
                question_type="short_answer",
                questions=[q_sa],
            ),
            ExportSection(
                part_label="IV",
                title="Tự luận",
                question_type="essay",
                questions=[q_essay],
            ),
        ],
    )
    branding = ExportBranding(
        name="Mặc định CV 7991",
        org_name="Trường THPT Mẫu",
        author_name="Thầy Giáo Toán",
        contact_info="toan@example.edu.vn",
        primary_color_hex="#1E3A8A",
        accent_color_hex="#C62828",
    )
    return exam, branding, assets_map


async def _resolve_tex_runner() -> ToolchainRunner | None:
    cfg = Settings()
    candidates: list[Settings] = [cfg]
    if cfg.tex_execution_mode != "docker_exec":
        candidates.append(
            Settings(
                tex_execution_mode="docker_exec",
                tex_docker_container="qbank-dev-tex",
                tex_temp_dir="/tmp/qbank-work",
            )
        )
    for cand in candidates:
        runner = ToolchainRunner(cand)
        try:
            health = await runner.check_health()
        except Exception:
            continue
        tools = health.get("tools", {})
        has_pandoc = bool(tools.get("pandoc", {}).get("available"))
        has_rsvg = bool(tools.get("rsvg_convert", {}).get("available"))
        if has_pandoc and has_rsvg:
            return runner
    return None


@pytest.mark.tex
@pytest.mark.asyncio
async def test_docx_export_e2e_with_qbank_dev_tex():
    runner = await _resolve_tex_runner()
    if runner is None:
        pytest.skip("qbank-dev-tex (pandoc + rsvg-convert) not reachable")

    exam, branding, assets_map = _build_realistic_exam_bundle()
    docx_bytes = await export_exam_docx(
        exam,
        branding,
        assets_map,
        runner=runner,
        mode="full_solution",
    )
    assert len(docx_bytes) > 5000

    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        names = zf.namelist()
        assert "word/document.xml" in names
        png_files = [n for n in names if n.startswith("word/media/") and n.endswith(".png")]
        assert len(png_files) >= 2
        for png_name in png_files:
            assert zf.read(png_name).startswith(b"\x89PNG\r\n\x1a\n")

        doc_root = etree.fromstring(zf.read("word/document.xml"))
        omaths = list(doc_root.iter(f"{M}oMath"))
        assert len(omaths) >= 5

        all_text = "".join(t.text for t in doc_root.iter(f"{W}t") if t.text)
        assert "Đề kiểm tra" in all_text or "ĐỀ KIỂM TRA" in all_text
        assert "BẢNG ĐÁP ÁN NHANH" in all_text
        assert "[Đúng]" in all_text
        assert "[Sai]" in all_text
        assert "n = 20" in all_text


@pytest.mark.asyncio
async def test_docx_export_fallback_without_runner_and_collection_modes():
    exam, branding, assets_map = _build_realistic_exam_bundle()

    # Full solution without runner (pure-Python OMML fallback + bw_mode)
    docx_bytes = await export_exam_docx(
        exam,
        branding,
        assets_map,
        runner=None,
        mode="full_solution",
        bw_mode=True,
    )
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        doc_root = etree.fromstring(zf.read("word/document.xml"))
        omaths = list(doc_root.iter(f"{M}oMath"))
        assert len(omaths) >= 5
        all_text = "".join(t.text for t in doc_root.iter(f"{W}t") if t.text)
        assert "BẢNG ĐÁP ÁN NHANH" in all_text
        assert "[Đúng]" in all_text
        assert "Hình minh họa" in all_text

    # exam_only mode hides answers and quick answer key
    exam_only_bytes = await export_exam_docx(
        exam,
        branding,
        assets_map,
        runner=None,
        mode="exam_only",
    )
    with zipfile.ZipFile(io.BytesIO(exam_only_bytes)) as zf:
        doc_root = etree.fromstring(zf.read("word/document.xml"))
        all_text = "".join(t.text for t in doc_root.iter(f"{W}t") if t.text)
        assert "BẢNG ĐÁP ÁN NHANH" not in all_text
        assert "[Đúng]" not in all_text

    # Booklet collection mode (end_of_book with cover, foreword, TOC)
    collection = ExportCollectionData(
        id="col-1",
        title="Tuyển tập đề ôn tập Toán 12",
        subtitle="Chuẩn Công văn 7991",
        school_year="2025-2026",
        foreword_markdown="Lời nói đầu với công thức $a^2 + b^2 = c^2$.",
        include_toc=True,
        solution_layout="end_of_book",
        exams=[exam],
    )
    col_bytes = await export_collection_docx(
        collection,
        branding,
        assets_map,
        runner=None,
        mode="full_solution",
    )
    with zipfile.ZipFile(io.BytesIO(col_bytes)) as zf:
        doc_root = etree.fromstring(zf.read("word/document.xml"))
        assert len(list(doc_root.iter(f"{M}oMath"))) >= 6
        all_text = "".join(t.text for t in doc_root.iter(f"{W}t") if t.text)
        assert "LỜI NÓI ĐẦU" in all_text
        assert "MỤC LỤC TUYỂN TẬP" in all_text
        assert "PHẦN ĐÁP ÁN VÀ LỜI GIẢI CHI TIẾT" in all_text

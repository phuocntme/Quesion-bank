"""Unit and API tests for the optimized lightweight OCR + 300-DPI Cropper service."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app import main as app_main
from app.engines import clean_latex_output, format_blocks_to_markdown
from app.figure_detector import (
    detect_figure_and_table_regions,
    is_figure_halo_label,
    strip_table_border_lines,
)
from app.pdf_hybrid import _render_baseline_row_tokens, is_digital_pdf_page
from app.pdf_utils import (
    composite_white_bg,
    crop_normalized_region,
    inspect_upload,
    iter_render_pdf_pages,
    load_image_as_page,
    normalize_image_for_ocr,
    parse_page_range,
    render_pdf_pages,
)
from app.postprocess import postprocess_ocr_markdown
from app.schemas import BlockOut


def _make_sample_png_bytes(width: int = 400, height: int = 240) -> bytes:
    img = Image.new("RGBA", (width, height), color=(0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 40, 200, 140], outline=(0, 0, 0, 255), width=3)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_sample_pdf_bytes(num_pages: int = 2) -> bytes:
    pages: list[Image.Image] = []
    for idx in range(num_pages):
        img = Image.new("RGB", (400, 560), color=(255, 255, 255))
        draw = ImageDraw.Draw(img)
        draw.text((30, 30), f"Sample Page {idx + 1}", fill=(0, 0, 0))
        pages.append(img)
    buf = io.BytesIO()
    pages[0].save(buf, format="PDF", save_all=True, append_images=pages[1:])
    return buf.getvalue()


def test_parse_page_range_and_crop() -> None:
    assert parse_page_range(None, total_pages=10, max_pages=20) == list(range(1, 11))
    assert parse_page_range("1", total_pages=10, max_pages=20) == [1]
    assert parse_page_range("1-3", total_pages=10, max_pages=20) == [1, 2, 3]
    assert parse_page_range("1,3,5-6,3", total_pages=10, max_pages=20) == [1, 3, 5, 6]

    with pytest.raises(ValueError, match="tối đa"):
        parse_page_range("1-5", total_pages=10, max_pages=3)
    with pytest.raises(ValueError, match="giới hạn"):
        parse_page_range("12", total_pages=10, max_pages=20)

    img = Image.new("RGB", (1000, 800), (255, 255, 255))
    cropped = crop_normalized_region(img, 0.1, 0.2, 0.5, 0.7)
    assert cropped.size == (400, 400)

    with pytest.raises(ValueError, match="quá nhỏ"):
        crop_normalized_region(img, 0.5, 0.5, 0.501, 0.501)


def test_preprocessing_and_latex_postprocessing() -> None:
    rgba = Image.new("RGBA", (480, 500), (0, 0, 0, 0))
    white = composite_white_bg(rgba)
    assert white.mode == "RGB"
    assert white.getpixel((0, 0)) == (255, 255, 255)

    upscaled = normalize_image_for_ocr(rgba, min_width=1200, max_scale=2.5)
    assert upscaled.width == 1200
    assert upscaled.mode == "RGB"

    raw1 = r"y = { \frac { 2 0 2 4 x + 2 \, 0 2 5 } { x - 5 } }"
    assert clean_latex_output(raw1) == r"y = \frac{2024x + 2025}{x - 5}"

    raw2 = r"\textstyle \frac { x ^ { 2 } - x + 1 } { x - 1 }"
    assert clean_latex_output(raw2) == r"\frac{x^{2} - x + 1}{x - 1}"
    raw3 = r"{ \overrightarrow { A G } } = { \textstyle \frac { 1 } { 3 } }"
    assert clean_latex_output(raw3) == r"\overrightarrow{AG} = \frac{1}{3}"
    assert clean_latex_output(r"\cdot y = \frac{2024 x + 2025}{x - 5}") == r"y = \frac{2024x + 2025}{x - 5}"
    assert clean_latex_output(r"y = {\frac{x^{2} - x + 1}{x - 1}}\mathfrak{c}") == r"y = \frac{x^{2} - x + 1}{x - 1}"
    assert (
        clean_latex_output(r"\frac\bar{1}{2} (\overset\check{}\overrightarrow{a} + \overrightarrow{b}) ._\rho \$")
        == r"\frac{1}{2} (\overrightarrow{a} + \overrightarrow{b})"
    )

    from app.engines import LightweightOcrEngines

    assert (
        LightweightOcrEngines._split_inline_option_markers(r"$\mathrm{C . ~} y = 1$")
        == r"C. $y = 1$"
    )
    assert (
        LightweightOcrEngines._split_inline_option_markers(
            r"$y = \frac{2x + 2025}{x - 1} \mathrm{~ l a}$"
        )
        == r"$y = \frac{2x + 2025}{x - 1}$ là"
    )
    assert LightweightOcrEngines._split_inline_option_markers(r"$A (1 ; 0 ; 3)$") == r"$A (1 ; 0 ; 3)$"
    assert LightweightOcrEngines._split_inline_option_markers(r"$D (4 ; 2 ; 9)$") == r"$D (4 ; 2 ; 9)$"
    assert LightweightOcrEngines._split_inline_option_markers(r"$A B C D .$") == r"$A B C D .$"


def test_postprocess_pipeline_and_structured_questions() -> None:
    raw = """
PHÀN I. (3,0 điểm) Câu trắc nghiệm nhiều phương án lựa chọn. Thi sinh trả lời từ câu 1 đến câu 12.
2024x+2025
Câu 1. Đường tiệm cận ngang của đồ thị hàm số y =   là
x-5
A.y= 2025   B.y=2024   C.y=1   D.y=-5
Câu 2. Tiệm cận đứng của đồ thị hàm số y = 2x+2025 là
x-1
A.x=-2   B.x=2   C.x=1   D.x=-1
Câu 3. Hàm số y = -x3 + 3x2 - 3 đồng biến trên khoảng
A.(1;4)   B.(-00;0)   C.(4;+00)   D.(0; 2)
Câu 6. Cho hình hộp ABCD. A'B'C'D'. Khi đó AB bằng vectơ nào sau đây.
D
B'   C
D
B
A.AA   B.DC   C.T   D.A'C'
Câu 9. Một vườn thú ghi lại tuổi thọ của 20 con hồ
Tuổi thọ 14; 15) 15; 16) 16; 17) (17; 18) 18; 19)
| Số con hồ | 1 | 3 | 8 | 6 | 2 |
| --- | --- | --- | --- | --- | --- |
A.6   B.5   C.3   D.4
Câu 10. Độ lệch chuẩn bằng 3 thì phương sai bằng
A.s2=6   B.s2=3   C.s2=9   D.s2=V3
Câu 11. Bảng cân nặng
| Cán nặng (kg) | (3): 40) | (9059) | 150:60) | [00,TO) |
| --- | --- | --- | --- | --- |
| Số bọc sinh | 2 | 11 | 16 | 8 |
A.110   B.113   C.112   D.111
Câu 12. Giá trị của tỉ số R - (àm
s
tròn đến hàng phần trăm) là
A.3,30   B.3,95   C.0,24   D.4,12
PHÀN II. (2,0 điểm) Câu trắc nghiệm đúng sai.
Câu 1. Cho hàm số y = x2-x+1 có đồ thị (C).
x-1
a) Hàm số đạt cực đại tại x = 0
""".strip()

    res = postprocess_ocr_markdown(raw)
    md = res.cleaned_markdown

    assert "PHẦN I." in md
    assert "Thí sinh" in md
    assert "PHẦN II." in md
    assert r"$y = \frac{2024x + 2025}{x - 5}$ là" in md
    assert r"$y = \frac{2x + 2025}{x - 1}$ là" in md
    assert r"$y = \frac{x^2 - x + 1}{x - 1}$ có đồ thị $(C)$." in md
    assert r"tỉ số $\frac{R}{s}$ (làm tròn đến hàng phần trăm) là" in md
    assert "[Vùng hình vẽ — hãy dùng ✂️ Cắt hình (300 DPI) để chèn ảnh]" in md
    assert "$(-\\infty; 0)$" in md
    assert "$(4; +\\infty)$" in md
    assert r"$s^2 = \sqrt{3}$" in md
    assert "| Tuổi thọ | [14; 15) | [15; 16) | [16; 17) | [17; 18) | [18; 19) |" in md
    assert "| --- | --- | --- | --- | --- | --- |" in md.splitlines()[md.splitlines().index("| Tuổi thọ | [14; 15) | [15; 16) | [16; 17) | [17; 18) | [18; 19) |") + 1]

    assert len(res.questions) == 9
    q1 = res.questions[0]
    assert q1["part_label"] == "I"
    assert q1["question_type"] == "mcq"
    assert len(q1["options"]) == 4

    q6 = [q for q in res.questions if q["question_number"] == 6][0]
    assert any(w["code"] == "needs_figure_crop" for w in q6["warnings"])

    q11 = [q for q in res.questions if q["question_number"] == 11][0]
    assert any(w["code"] == "suspect_table_cell" for w in q11["warnings"])

    q_tf = res.questions[-1]
    assert q_tf["part_label"] == "II"
    assert q_tf["question_type"] == "true_false"
    assert q_tf["statements"][0]["key"] == "a"


def test_postprocess_sample_pdf_multi_page_and_three_stream() -> None:
    raw = """
<!-- Trang 3 (viesvtr) -->
ThS. Trương Trần Thu Thủy - 0798851610
ĐỀ SỐ 1
PHẦN I. (3,0 điểm) Câu trắc nghiệm nhiều phương án lựa chọn.
2024x + 2025
Câu 1. Đường tiệm cận ngang của đồ thị hàm số y =   x-5   là
A. y = 2025.   B. y = 2024.   C. y = 1.   D. y = -5.
Câu 3. Hàm số y = - r3 + 3r2 - 3 đồng biến trên khoảng
A. (1;4).   B. (-00;0).   C. (4;t0o).   D. (0;2).
Bộ đề ôn tập cuối học kì I - Toán 12 - Tạo bởi thpt.irismath.com   Trang 3

<!-- Trang 4 (viesvtr) -->
ThS. Trương Trần Thu Thủy - 0798851610
Câu 12. Lượng mưa thống kê
Gọi R là khoảng biến thiên và s là độ lệch chuẩn. Giá trị của tỉ
R
số-- (làm tròn đến hàng phần trăm) là Iris Math
S
A. 3,30.   B. 3,95.   C. 0,24.   D. 4,12.
PHẦN II. (2,0 điểm) Câu trắc nghiệm đúng sai.
Câu 1. Cho hàm số y = x2-x+1 có đồ thị (C).
x-1
a) Đạt cực đại tại x = 0.
b) Nghịch biến trên (0; 2).
PHẦN III. (2,0 điểm) Câu trắc nghiệm trả lời ngắn.
Câu 1. Tính tích vô hướng.
Bộ đề ôn tập cuối học kì I - Toán 12 - Tạo bởi thpt.irismath.com   Trang 4

<!-- Trang 7 (viesvtr) -->
ThS. Trương Trần Thu Thủy - 0798851610
ĐÁP ÁN VÀ LỜI GIẢI CHI TIẾT
ĐỀ SỐ 1
PHẦN I. Trắc nghiệm nhiều phương án lựa chọn.
1.B   3.D   12.D
PHẦN II. Trắc nghiệm đúng sai.
Câu   a) b) c)   d)
Câu 1   Đ   S   Đ   S
PHẦN III. Trắc nghiệm trả lời ngắn.
Câu 1 2
LỜI GIẢI CHI TIẾT
PHẦN I. (3,0 điểm)
Câu 1. Đường tiệm cận ngang...
Lời giải.
Ta có lim y = 2024.
<!-- Trang 19 (viesvtr) -->
ThS. Trương Trần Thu Thủy - 0798851610
ĐỀ SỐ 2
PHẦN I. Trắc nghiệm nhiều phương án lựa chọn.
Câu 12. Dữ liệu thống kê thời gian ngủ
Tần số
Thời gian (phút)   Tần số
tích luỹ
[180; 240)   2   2
[240; 300)   9   11
[300; 360)   12   23
A. 75,53.   B. 84,83.   C. 80,83.   D. 72,53.
""".strip()

    res = postprocess_ocr_markdown(raw)
    md = res.cleaned_markdown

    assert "ThS. Trương Trần Thu Thủy" not in md
    assert "Tạo bởi thpt.irismath.com" not in md
    assert "Iris Math" not in md
    assert r"$y = \frac{2024x + 2025}{x - 5}$ là" in md
    assert "y = -x^3 + 3x^2 - 3" in md
    assert "$(4; +\\infty)$" in md
    assert r"tỉ số $\frac{R}{s}$ (làm tròn đến hàng phần trăm) là" in md
    assert "| Thời gian (phút) | Tần số | Tần số tích luỹ |" in md
    assert "| [180; 240) | 2 | 2 |" in md

    # Must not duplicate Question 1 of Exam 1 from LỜI GIẢI CHI TIẾT
    ex1_q1 = [q for q in res.questions if q["exam_index"] == 1 and q["part_label"] == "I" and q["question_number"] == 1]
    assert len(ex1_q1) == 1
    assert ex1_q1[0]["answer_key"] == "B"
    assert "lim y = 2024" in ex1_q1[0]["solution_markdown"]

    ex1_p2_q1 = [q for q in res.questions if q["exam_index"] == 1 and q["part_label"] == "II" and q["question_number"] == 1][0]
    assert ex1_p2_q1["answer_key"] == {"a": True, "b": False, "c": True, "d": False}

    ex1_p3_q1 = [q for q in res.questions if q["exam_index"] == 1 and q["part_label"] == "III" and q["question_number"] == 1][0]
    assert ex1_p3_q1["answer_key"] == "2"

    ex2_q12 = [q for q in res.questions if q["exam_index"] == 2 and q["question_number"] == 12][0]
    assert len(ex2_q12["tables"]) == 1
    assert ex2_q12["tables"][0]["headers"] == ["Thời gian (phút)", "Tần số", "Tần số tích luỹ"]


def test_format_blocks_to_markdown_rows_and_tables() -> None:
    blocks = [
        BlockOut(index=1, label="text", bbox=[20, 10, 420, 32], content="Câu 1. Chọn đáp án đúng"),
        BlockOut(index=2, label="text", bbox=[20, 50, 90, 72], content="A. 1"),
        BlockOut(index=3, label="text", bbox=[180, 50, 250, 72], content="B. 2"),
        BlockOut(index=4, label="text", bbox=[340, 50, 410, 72], content="C. 3"),
        BlockOut(index=5, label="text", bbox=[500, 50, 570, 72], content="D. 4"),
        BlockOut(index=6, label="text", bbox=[20, 120, 110, 142], content="Tuổi thọ"),
        BlockOut(index=7, label="text", bbox=[150, 120, 230, 142], content="[14; 15)"),
        BlockOut(index=8, label="text", bbox=[260, 120, 340, 142], content="[15; 16)"),
        BlockOut(index=9, label="text", bbox=[370, 120, 450, 142], content="[16; 17)"),
        BlockOut(index=10, label="text", bbox=[20, 160, 110, 182], content="Số con hổ"),
        BlockOut(index=11, label="text", bbox=[150, 160, 230, 182], content="1"),
        BlockOut(index=12, label="text", bbox=[260, 160, 340, 182], content="3"),
        BlockOut(index=13, label="text", bbox=[370, 160, 450, 182], content="8"),
    ]
    md = format_blocks_to_markdown(blocks)
    assert "A. 1   B. 2   C. 3   D. 4" in md
    assert "| Tuổi thọ | [14; 15) | [15; 16) | [16; 17) |" in md
    assert "| --- | --- | --- | --- |" in md
    assert "| Số con hổ | 1 | 3 | 8 |" in md

    # Tall formula box (height 78) flanked by two shorter text boxes (height 24) stays on one line
    hybrid_blocks = [
        BlockOut(index=1, label="text", bbox=[40, 220, 420, 244], content="Câu 1. Tiệm cận ngang của đồ thị hàm số"),
        BlockOut(index=2, label="formula", bbox=[430, 195, 650, 273], content=r"$y = \frac{2024x + 2025}{x - 5}$"),
        BlockOut(index=3, label="text", bbox=[660, 220, 700, 244], content="là"),
    ]
    hybrid_md = format_blocks_to_markdown(hybrid_blocks)
    assert hybrid_md == r"Câu 1. Tiệm cận ngang của đồ thị hàm số $y = \frac{2024x + 2025}{x - 5}$ là"

    dedup_blocks = [
        BlockOut(index=1, label="text", bbox=[40, 290, 62, 314], content="A."),
        BlockOut(index=2, label="formula", bbox=[68, 290, 180, 314], content=r"$y = 2025 .$"),
        BlockOut(index=3, label="text", bbox=[182, 290, 194, 314], content="."),
    ]
    assert format_blocks_to_markdown(dedup_blocks) == r"A. $y = 2025$."


def test_postprocess_preserves_existing_latex_delimiters() -> None:
    raw = (
        "PHẦN I.\n"
        r"Câu 1. Cho hàm số $y = \frac{2024x + 2025}{x - 5}$ và $\lim_{x \to +\infty} y = 2024$."
        "\n"
        r"A.$\overrightarrow{AA'}$   B.$\overrightarrow{DC}$   C.$\overrightarrow{CD}$   D.$\overrightarrow{A'C'}$"
    )
    res = postprocess_ocr_markdown(raw)
    assert r"$y = \frac{2024x + 2025}{x - 5}$" in res.cleaned_markdown
    assert r"$\lim_{x \to +\infty} y = 2024$" in res.cleaned_markdown
    assert r"A. $\overrightarrow{AA'}$" in res.cleaned_markdown
    assert len(res.questions) == 1
    assert len(res.questions[0]["options"]) == 4


def test_pdf_and_image_rendering() -> None:
    png_bytes = _make_sample_png_bytes(width=1200, height=600)
    page = load_image_as_page(png_bytes, max_edge_px=600)
    assert page.width == 600
    assert page.height == 300
    assert page.image.getpixel((0, 0)) == (255, 255, 255)

    pdf_bytes = _make_sample_pdf_bytes(num_pages=2)
    info = inspect_upload(pdf_bytes, "sample.pdf")
    assert info["file_type"] == "pdf"
    assert info["total_pages"] == 2
    assert info["suggested_pages"] == "1-2"

    total, rendered = render_pdf_pages(pdf_bytes, [2], dpi=144)
    assert total == 2
    assert rendered[0].page_number == 2
    assert rendered[0].width > 400


class _FakeLightweightEngines:
    def check_availability(self) -> dict[str, bool]:
        return {
            "pix2text_mfd_onnx": True,
            "viesvtr_onnx": True,
            "tesseract_best": True,
            "rapidocr_onnx": True,
            "pix2text_mfr_onnx": True,
        }

    def ocr_text_math_hybrid(self, img: Image.Image) -> tuple[str, list[BlockOut], int]:
        return (
            r"Câu 1: Giải phương trình $y = \frac{2x + 1}{x - 1}$ (Hybrid).",
            [
                BlockOut(index=1, label="text", bbox=[10, 10, 180, 40], content="Câu 1"),
                BlockOut(index=2, label="formula", bbox=[190, 5, 290, 45], content=r"$y = \frac{2x + 1}{x - 1}$"),
            ],
            60,
        )

    def ocr_text_viesvtr(self, img: Image.Image) -> tuple[str, list[BlockOut], int]:
        return (
            "Câu 1: Giải phương trình bậc hai (VieSVTR).",
            [BlockOut(index=1, label="text", bbox=[10, 10, 180, 40], content="Câu 1")],
            45,
        )

    def ocr_text_tesseract(self, img: Image.Image) -> tuple[str, list[BlockOut], int]:
        return (
            "Câu 1: Giải phương trình bậc hai (Tesseract).",
            [BlockOut(index=1, label="line", bbox=[10, 10, 180, 40], content="Câu 1")],
            15,
        )

    def ocr_text_rapidocr(self, img: Image.Image) -> tuple[str, list[BlockOut], int]:
        return (
            "Câu 1: Giải phương trình bậc hai (RapidOCR).",
            [BlockOut(index=1, label="text", bbox=[10, 10, 180, 40], content="Câu 1")],
            28,
        )

    def ocr_formula_latex(self, img: Image.Image) -> tuple[str, int]:
        return r"\int_{0}^{1} x^{2} dx = \frac{1}{3}", 22

    def draw_layout_overlay(
        self,
        img: Image.Image,
        blocks: list[BlockOut],
        *,
        scale_from_size: tuple[int, int] | None = None,
    ) -> Image.Image:
        return img.copy()


def test_workbench_api_end_to_end(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app_main.settings, "runs_dir", str(tmp_path))
    monkeypatch.setattr(app_main, "engines", _FakeLightweightEngines())

    client = TestClient(app_main.app)

    assert client.get("/").status_code == 200
    health = client.get("/api/health").json()
    assert health["engines"]["viesvtr_onnx"] is True
    assert health["engines"]["pix2text_mfr_onnx"] is True
    assert health["ai_assist_enabled"] is False

    pdf_bytes = _make_sample_pdf_bytes(num_pages=2)
    res_inspect = client.post(
        "/api/inspect",
        files={"file": ("de_thi.pdf", pdf_bytes, "application/pdf")},
    )
    assert res_inspect.status_code == 200
    assert res_inspect.json()["total_pages"] == 2

    res_sess = client.post(
        "/api/sessions",
        files={"file": ("de_thi.pdf", pdf_bytes, "application/pdf")},
        data={"pages": "1-2"},
    )
    assert res_sess.status_code == 200
    sess = res_sess.json()
    sid = sess["session_id"]
    assert sess["loaded_pages"] == [1, 2]

    res_hybrid = client.post(
        f"/api/sessions/{sid}/pages/1/ocr",
        json={"engine": "viesvtr_math"},
    )
    assert res_hybrid.status_code == 200
    assert "Hybrid" in res_hybrid.json()["text"]

    res_viesvtr = client.post(
        f"/api/sessions/{sid}/pages/1/ocr",
        json={"engine": "viesvtr"},
    )
    assert res_viesvtr.status_code == 200
    assert "VieSVTR" in res_viesvtr.json()["text"]

    res_tess = client.post(
        f"/api/sessions/{sid}/pages/1/ocr",
        json={"engine": "tesseract"},
    )
    assert res_tess.status_code == 200
    assert "Tesseract" in res_tess.json()["text"]

    res_crop = client.post(
        f"/api/sessions/{sid}/pages/1/region",
        json={"action": "crop_figure", "x1": 0.1, "y1": 0.1, "x2": 0.5, "y2": 0.5},
    )
    assert res_crop.status_code == 200
    fig = res_crop.json()["figure"]
    assert client.get(fig["url"]).status_code == 200

    res_formula = client.post(
        f"/api/sessions/{sid}/pages/1/region",
        json={
            "action": "ocr_formula",
            "x1": 0.1,
            "y1": 0.1,
            "x2": 0.6,
            "y2": 0.3,
            "formula_display": True,
        },
    )
    assert res_formula.status_code == 200
    assert r"\int_{0}^{1}" in res_formula.json()["markdown_snippet"]

    res_text = client.post(
        f"/api/sessions/{sid}/pages/1/region",
        json={
            "action": "ocr_text",
            "x1": 0.1,
            "y1": 0.1,
            "x2": 0.7,
            "y2": 0.4,
            "text_engine": "viesvtr",
        },
    )
    assert res_text.status_code == 200
    assert "VieSVTR" in res_text.json()["text"]

    res_save = client.put(
        f"/api/sessions/{sid}/markdown",
        json={"markdown": "# Đề thử nghiệm\n\n$$\nx^2 + 1 = 0\n$$"},
    )
    assert res_save.status_code == 200

    res_pp = client.post(
        f"/api/sessions/{sid}/postprocess",
        json={
            "markdown": "PHÀN I.\nCâu 1. Số 0 < t S 30\nA.1   B.2   C.3   D.4",
        },
    )
    assert res_pp.status_code == 200
    pp_data = res_pp.json()
    assert pp_data["stats"]["question_count"] == 1
    assert client.get(pp_data["questions_download_url"]).status_code == 200

    res_ai = client.post(
        f"/api/sessions/{sid}/pages/1/ai-assist",
        json={"mode": "page"},
    )
    assert res_ai.status_code == 501

    assert client.get(f"/api/sessions/{sid}/files/..%2Fsession.json").status_code in (400, 404)


def _make_digital_pdf_bytes(text_line: str) -> bytes:
    """Create a valid minimal 1-page PDF containing a real embedded Unicode/ASCII text object."""
    stream = f"BT /F1 12 Tf 50 750 Td ({text_line}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    header = b"%PDF-1.4\n"
    offsets = [0]
    body = bytearray(header)
    for o in objs:
        offsets.append(len(body))
        body.extend(o)
    xref_pos = len(body)
    xref = [f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1")]
    for off in offsets[1:]:
        xref.append(f"{off:010d} 00000 n \n".encode("latin-1"))
    trailer = (
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n"
    ).encode("latin-1")
    return bytes(body) + b"".join(xref) + trailer


def test_figure_detector_and_table_border_strip() -> None:
    canvas = Image.new("RGB", (1000, 1200), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)
    # 1) Draw a 3D wireframe cube with diagonal receding edges (y=180..420)
    draw.rectangle([380, 240, 560, 420], outline=(0, 0, 0), width=3)
    draw.rectangle([450, 180, 630, 360], outline=(0, 0, 0), width=3)
    for p1, p2 in [
        ((380, 240), (450, 180)),
        ((560, 240), (630, 180)),
        ((380, 420), (450, 360)),
        ((560, 420), (630, 360)),
    ]:
        draw.line([p1, p2], fill=(0, 0, 0), width=3)

    # 2) Draw a ruled 2x4 stats table (y=680..800) with cell borders
    draw.rectangle([180, 680, 820, 800], outline=(0, 0, 0), width=2)
    draw.line([(180, 740), (820, 740)], fill=(0, 0, 0), width=2)
    for vx in (340, 500, 660):
        draw.line([(vx, 680), (vx, 800)], fill=(0, 0, 0), width=2)

    figs, tables = detect_figure_and_table_regions(canvas)
    assert len(figs) == 1
    assert figs[0][1] <= 200 and figs[0][3] >= 400
    assert len(tables) == 1
    assert tables[0][1] >= 670 and tables[0][3] <= 810

    one_row_canvas = Image.new("RGB", (1650, 2330), (255, 255, 255))
    od = ImageDraw.Draw(one_row_canvas)
    od.rectangle([150, 400, 1450, 456], outline=(0, 0, 0), width=2)
    for vx in range(310, 1450, 160):
        od.line([(vx, 400), (vx, 456)], fill=(0, 0, 0), width=2)
    o_figs, o_tables = detect_figure_and_table_regions(one_row_canvas)
    assert len(o_figs) == 0
    assert len(o_tables) == 1

    assert is_figure_halo_label([410, 425, 490, 445], "O (0; 0; 0)", figs, 1000) is True
    assert is_figure_halo_label([410, 425, 490, 445], r"Q \left(2 ; 5 ; 4 \right)", figs, 1000) is True
    assert is_figure_halo_label([80, 260, 340, 290], "Câu 2. Hình minh họa ngôi nhà", figs, 1000) is False

    bordered_cell = Image.new("RGB", (120, 40), (255, 255, 255))
    cd = ImageDraw.Draw(bordered_cell)
    cd.rectangle([0, 0, 119, 39], outline=(0, 0, 0), width=2)
    cd.text((35, 14), "[0; 50)", fill=(0, 0, 0))
    stripped = strip_table_border_lines(bordered_cell)
    assert stripped.getpixel((60, 0)) == (255, 255, 255)


def test_clean_latex_katex_and_postprocess_fixes() -> None:
    assert clean_latex_output(r"\underrightarrow{A B} + \frac{\i}{3}") == r"\overrightarrow{AB} + \frac{1}{3}"
    assert clean_latex_output(r"\overline{{[0; 50)}}") == r"[0; 50)"
    assert clean_latex_output(r"\} y = 1") == "y = 1"
    assert clean_latex_output(r"\grave\hat{0}") == "0"
    assert clean_latex_output(r"\textsc{s} \| \mathrm{d}") == r"\mathrm{s} \| \mathrm{d}"
    assert clean_latex_output("a = 0\u0338") == r"a \ne 0"
    assert clean_latex_output(r"\underset\circ{s} + 4,\stackrel\smile{12}") == r"s + 4,12"
    assert clean_latex_output(r"\underset{x \to -\infty}\overset{\sim}{\lim} x_{\d 110}") == r"\lim_{x \to -\infty} x_{110}"
    assert clean_latex_output(r"\begin{aligned}\end{aligned}\underbar{4} \quad \\") == r"4 \quad"
    assert clean_latex_output(r"\overrightarrow{A ^ \prime C ^ \prime}") == r"\overrightarrow{A^\prime C^\prime}"
    balanced = clean_latex_output(r"\begin{aligned} \operatorname*{l i m}_{x \to -\infty} \left( \frac{1}{x")
    assert balanced.endswith(r"\end{aligned}")
    assert r"\right." in balanced
    assert r"\lim" in balanced

    from app.engines import LightweightOcrEngines

    assert (
        LightweightOcrEngines._split_inline_option_markers(r"$\mathrm{C . ~} \} y = 1 .}$")
        == r"C. $y = 1 .$"
    )
    assert (
        LightweightOcrEngines._split_inline_option_markers(
            r"$\overrightarrow{a} + \overrightarrow{b} \ D . \overrightarrow{c}$"
        )
        == r"$\overrightarrow{a} + \overrightarrow{b}$   D. $\overrightarrow{c}$"
    )

    raw = (
        "Câu 2. Hình minh họa sơ đồ ngôi nhà.\n"
        "$Q(2; 5; 4)$ $H$\n"
        "$G(4; 5; 3)$ $E(0; 0; 3)$\n"
        "c) Số đo của góc của mái nhà bằng 53,10 (làm tròn kết quả đến hàng phần mười của độ)."
    )
    res = postprocess_ocr_markdown(raw)
    assert "$Q(2; 5; 4)$" not in res.cleaned_markdown
    assert "[Vùng hình vẽ" in res.cleaned_markdown
    assert r"$53,1^\circ$" in res.cleaned_markdown


def test_pdf_hybrid_detection_and_streaming() -> None:
    raster_pdf = _make_sample_pdf_bytes(num_pages=2)
    assert is_digital_pdf_page(raster_pdf, 1) is False

    streamed = list(iter_render_pdf_pages(raster_pdf, [1, 2], dpi=120))
    assert [rp.page_number for _, rp in streamed] == [1, 2]

    digital_pdf = _make_digital_pdf_bytes(
        "Cau 1. Duong tiem can ngang cua do thi ham so y = (2x+1)/(x-1) la A. y = 2"
    )
    assert is_digital_pdf_page(digital_pdf, 1) is True


def test_clean_latex_and_postprocess_refinements() -> None:
    assert clean_latex_output(r"\underset{\circ}{s} + 0 \space , \space 785") == "s + 0,785"
    assert clean_latex_output(r"\frac 23 \boldsymbol c") == r"\frac{2}{3} c"
    assert clean_latex_output(r"^{(1 ; 4)}") == "(1 ; 4)"
    assert clean_latex_output(r"3 \cdot \widetilde{10}^{8} + \mathrm{To \' a n}") == r"3 \cdot 10^{8} + \mathrm{To a n}"
    assert clean_latex_output(r"4 {,} \stackrel\smile{12}") == "4,12"
    assert clean_latex_output(r"B^\prime \acute { C } + \dot{C} \colon A") == r"B^\prime C + C : A"
    assert clean_latex_output(r"A M = 2, P Q G F, \mathrm{~ (k m)}") == r"AM = 2, PQGF, \mathrm{(km)}"
    assert clean_latex_output(r"y = \frac{1}{\sqrt{x - 3}}") == r"y = \frac{1}{\sqrt{x - 3}}"
    assert clean_latex_output(r"\frac{MQ}{\frac{2}{3}}") == r"\frac{MQ}{\frac{2}{3}}"
    assert clean_latex_output(r"\overrightarrow{\overrightarrow{AC}} + \check{\overrightarrow{AB}}") == r"\overrightarrow{AC} + \overrightarrow{AB}"
    assert clean_latex_output(r"A^\prime (\d - 1 ; 1 ; 5) + \d{D} + \sp\cdot") == r"A^\prime (- 1 ; 1 ; 5) + D + \cdot"
    assert clean_latex_output(r"y = \frac{x - 2 {x + 2}}") == r"y = \frac{x - 2}{x + 2}"
    assert clean_latex_output(r"\operatorname{cos} x + \underleftarrow{2}") == r"\cos x + \overleftarrow{2}"
    assert clean_latex_output(r"x_{1} = \frac{5 - \sqrt{7}}{3}") == r"x_{1} = \frac{5 - \sqrt{7}}{3}"
    assert clean_latex_output(r"\frac{4a^{2}}{3} + \frac{t^{4}}{4}") == r"\frac{4a^{2}}{3} + \frac{t^{4}}{4}"
    assert clean_latex_output(r"f(x) \overset{\symbol{eq:fc}}{=} 0") == "f(x) = 0"
    assert clean_latex_output(r"\frac{Q_{1 + Q_{3}}{2}") == r"\frac{Q_{1} + Q_{3}}{2}"
    assert clean_latex_output(r"36t \underset{. .}{-} 11 + 6\phantom{0}") == "36t - 11 + 6"
    assert clean_latex_output(r"\overline{\mathbb{C}} \sb \circ x + \mathrm{C}\sb{\nu} + 9\mathrm{\textsc{\textsc{}}}") == r"\overline{\mathbb{C}}_{\circ} x + \mathrm{C}_{\nu} + 9"
    assert clean_latex_output(r"\root 7,5 - 2 + \o{\iota, \sigma} + \biggl(\frac{1}{2}\biggr)") == r"7,5 - 2 + o(\iota, \sigma) + (\frac{1}{2})"

    assert clean_latex_output(r"750 \ \mathrm{(k m / h)} + 100 \mathcal{Y}_{0}") == r"750 \mathrm{(km/h)} + 100\%"
    assert clean_latex_output(r"\small AB \bot CD + 100 \mathcal{V}_{0}") == r"AB \perp CD + 100\%"
    assert clean_latex_output(r"\fbox{\theta^{2} = 1}") == r"\boxed{\theta^{2} = 1}"
    assert clean_latex_output(r"\fbox{\theta^{2} = \theta^{2}") == r"\boxed{\theta^{2} = \theta^{2}}"
    arr_fixed = clean_latex_output(r"\begin{array}{| c | c |} \hline{\bf{C a u \}} & {64,3} \\ \hline{} \\ \end{array}")
    assert arr_fixed.endswith(r"\end{array}")
    assert arr_fixed.count("{") == arr_fixed.count("}")
    assert "{64,3}" in arr_fixed

    from app.engines import LightweightOcrEngines

    assert LightweightOcrEngines._VIET_LATEX_ARTIFACT_RE.search(r"\dot{\circ}") is not None
    assert LightweightOcrEngines._VIET_LATEX_ARTIFACT_RE.search(r"\dot{\mathbf{y}}") is not None
    assert (
        LightweightOcrEngines._split_inline_option_markers(
            r"$2\overrightarrow{b} - \frac{3}{2}\overrightarrow{a} . ~ (0,5 ~ d i \mathring{e m})$"
        )
        == r"$2\overrightarrow{b} - \frac{3}{2}\overrightarrow{a}$ (0,5 điểm)"
    )

    bracket_cell = Image.new("RGB", (60, 32), (255, 255, 255))
    bd = ImageDraw.Draw(bracket_cell)
    bd.rectangle([0, 0, 59, 31], outline=(0, 0, 0), width=1)
    # Interior vertical stroke of '[' 3px from the left edge (partial height, not full border)
    bd.line([(3, 6), (3, 25)], fill=(0, 0, 0), width=1)
    bd.line([(3, 6), (7, 6)], fill=(0, 0, 0), width=1)
    bd.line([(3, 25), (7, 25)], fill=(0, 0, 0), width=1)
    cleaned_cell = strip_table_border_lines(bracket_cell)
    assert cleaned_cell.getpixel((0, 16)) == (255, 255, 255)
    assert cleaned_cell.getpixel((3, 16)) == (0, 0, 0)

    row_str, _ = _render_baseline_row_tokens(
        [
            {"bbox": [10, 20, 42, 44], "text": "25", "fs": 12.0, "baseline_y": 40.0, "is_formula": False},
            {"bbox": [43, 14, 52, 26], "text": "2", "fs": 8.0, "baseline_y": 24.0, "is_formula": False},
        ],
        img_w=1000,
    )
    assert row_str == "$25^{2}$"

    single_page_md = (
        "ThS. Trương Trần Thu Thủy - 0798851610\n"
        "IrisLời giải.\n"
        "Câu 1. Một mè nuôi cấy có A. (0: 2)   B. $1$ c. $2$   D. $3$\n"
        "OM = 10V46 ~ 67,82 km; OA = v10.\n"
        "| Số học sinh | 2 | 11 | 16 | 8 | 2 | I |\n"
        "| --- | --- | --- | --- | --- | --- | --- |"
    )
    res = postprocess_ocr_markdown(single_page_md)
    assert "0798851610" not in res.cleaned_markdown
    assert "IrisLời" not in res.cleaned_markdown
    assert "Lời giải." in res.cleaned_markdown
    assert "mẻ nuôi cấy" in res.cleaned_markdown
    assert "(0; 2)" in res.cleaned_markdown
    assert "B. $1$ C. $2$" in res.cleaned_markdown
    assert r"$10\sqrt{46} \approx$ 67,82" in res.cleaned_markdown
    assert r"OA = $\sqrt{10}$." in res.cleaned_markdown
    assert "| Số học sinh | 2 | 11 | 16 | 8 | 2 | 1 |" in res.cleaned_markdown

    noisy_table_md = (
        "| Cân nặng (kg) | (30; 40) | (00; 50) | 150:60) | [60:T0) | (70; 80) | (0; 90) |\n"
        "| --- | --- | --- | --- | --- | --- | --- |\n"
        "| Số học sinh | 2 | 11 | 16 | 8 | 2 | I |"
    )
    res_tbl = postprocess_ocr_markdown(noisy_table_md)
    assert "| Cân nặng (kg) | [30; 40) | [40; 50) | [50; 60) | [60; 70) | [70; 80) | [80; 90) |" in res_tbl.cleaned_markdown
    assert "| Số học sinh | 2 | 11 | 16 | 8 | 2 | 1 |" in res_tbl.cleaned_markdown


def test_ocr_full_page_persists_markdown_and_autocrops_figures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _AutoFigFakeEngines(_FakeLightweightEngines):
        def ocr_text_math_hybrid(self, img: Image.Image) -> tuple[str, list[BlockOut], int]:
            return (
                "Câu 1. Cho hình hộp chữ nhật.\n<!-- [Vùng hình vẽ — hãy dùng ✂️ Cắt hình (300 DPI) để chèn ảnh] -->\nA. 1   B. 2   C. 3   D. 4",
                [
                    BlockOut(index=1, label="text", bbox=[10, 10, 220, 40], content="Câu 1."),
                    BlockOut(
                        index=2,
                        label="figure",
                        bbox=[20, 50, 140, 150],
                        content="<!-- [Vùng hình vẽ] -->",
                    ),
                ],
                35,
            )

    monkeypatch.setattr(app_main.settings, "runs_dir", str(tmp_path))
    monkeypatch.setattr(app_main, "engines", _AutoFigFakeEngines())
    client = TestClient(app_main.app)

    pdf_bytes = _make_sample_pdf_bytes(num_pages=1)
    res_sess = client.post(
        "/api/sessions",
        files={"file": ("hinh_hoc.pdf", pdf_bytes, "application/pdf")},
        data={"pages": "1"},
    )
    assert res_sess.status_code == 200
    sid = res_sess.json()["session_id"]

    # First-click OCR must persist markdown + auto-crop figure immediately
    res_ocr = client.post(
        f"/api/sessions/{sid}/pages/1/ocr",
        json={"engine": "viesvtr_math", "auto_postprocess": True},
    )
    assert res_ocr.status_code == 200
    ocr_data = res_ocr.json()
    assert len(ocr_data["auto_cropped_figures"]) == 1
    fig = ocr_data["auto_cropped_figures"][0]
    assert fig["filename"] == "page_1_auto_fig_1.png"
    assert f"![Hình 1]({fig['url']})" in ocr_data["text"]
    assert "Vùng hình vẽ" not in ocr_data["text"]
    assert client.get(fig["url"]).status_code == 200

    # Refetching session.json (what TanStack Query invalidateQueries does) must retain markdown & figure
    sess_meta = client.get(f"/api/sessions/{sid}/files/session.json").json()
    assert sess_meta["page_markdowns"]["1"] == ocr_data["text"]
    assert ocr_data["text"] in sess_meta["markdown"]
    assert any(f["filename"] == "page_1_auto_fig_1.png" for f in sess_meta["figures"])
    res_md = client.get(f"/api/sessions/{sid}/files/result.md").text
    assert ocr_data["text"] == res_md

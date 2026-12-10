"""Tests for unified document conversion (.docx/.tex), live preview, and direct commit."""

from __future__ import annotations

import io
import os
import uuid
from pathlib import Path

import pytest
from docx import Document
from docx.shared import Inches
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.storage import LocalVolumeStorage
from app.models.asset import Asset
from app.models.exam import Exam
from app.models.import_job import ImportJob
from app.models.job_record import JobRecord
from app.models.question import Question
from app.schemas.imports import DirectCommitItemIn, DirectCommitRequest
from app.services.imports.unified_service import (
    convert_document_to_workspace,
    direct_commit_questions,
    preview_markdown_questions,
)
from app.services.ingestion.tex_parser import convert_tex_to_markdown
from app.services.ocr.markdown_importer import (
    extract_referenced_media_keys,
    parse_ocr_markdown_to_import_result,
)


def _sample_png_bytes() -> bytes:
    img = Image.new("RGB", (160, 100), (240, 244, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _sample_docx_with_image_bytes(img_bytes: bytes) -> bytes:
    doc = Document()
    doc.add_paragraph("PHẦN I.")
    doc.add_paragraph("Câu 1. Cho đồ thị hàm số như hình vẽ dưới đây:")
    p_img = doc.add_paragraph()
    p_img.add_run().add_picture(io.BytesIO(img_bytes), width=Inches(1.5))
    doc.add_paragraph("A. $1$   B. $2$   C. $3$   D. $4$")
    doc.add_paragraph("Lời giải.")
    doc.add_paragraph("Chọn B.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_convert_tex_ex_test_to_unified_markdown() -> None:
    raw_tex = r"""
\documentclass{article}
\begin{document}
\section*{PHẦN I. Trắc nghiệm}
\begin{ex}
Cho hàm số $y = x^2 - 2x$. Giá trị cực tiểu là:
\choice{$0$}{\True $-1$}{$1$}{$2$}
\loigiai{Ta có $y' = 2x - 2 = 0 \Leftrightarrow x = 1 \Rightarrow y = -1$.}
\end{ex}

\section*{PHẦN II. Đúng sai}
\begin{ex}
\immini{Cho hàm số $f(x)=x^2$.}{\begin{tikzpicture}\draw (0,0)--(1,1);\end{tikzpicture}}
\choiceTF{\True $f'(x) = 2x$}{$f(0) = 1$}{\True $f(1) = 1$}{$f(-1) = 0$}
\loigiai{Kiểm tra từng mệnh đề.}
\end{ex}

\section*{PHẦN III. Trả lời ngắn}
\begin{ex}
Tính giá trị $2^3 + 1$.
\shortans{$9$}
\loigiai{Ta tính $2^3 + 1 = 9$.}
\end{ex}
\end{document}
"""
    md, stats = convert_tex_to_markdown(raw_tex)
    assert stats["format"] == "ex_test"
    assert stats["question_count"] == 3
    assert stats["tikz_count"] == 1
    assert "PHẦN I." in md
    assert "PHẦN II." in md
    assert "PHẦN III." in md
    assert "Chọn B." in md
    assert "Đáp số: 9" in md
    assert "| Câu 1 | Đ | S | Đ | S |" in md

    parsed = parse_ocr_markdown_to_import_result(md)
    assert len(parsed.items) == 3
    assert parsed.items[0].question_type == "mcq"
    assert parsed.items[1].question_type == "true_false"
    assert parsed.items[2].question_type == "short_answer"


def test_markdown_importer_resolves_pasted_media_urls() -> None:
    png = _sample_png_bytes()
    md = (
        "PHẦN I.\n"
        "Câu 1. Quan sát đồ thị dưới đây:\n"
        "![Hình dán](/media/ab/cd/sample_paste.png)\n"
        "A. $1$   B. $2$   C. $3$   D. $4$\n"
    )
    keys = extract_referenced_media_keys(md)
    assert keys == ["ab/cd/sample_paste.png"]

    parsed = parse_ocr_markdown_to_import_result(
        md,
        image_blobs={"/media/ab/cd/sample_paste.png": png},
    )
    assert len(parsed.items) == 1
    figs = [b for b in parsed.items[0].stem_blocks if b["type"] == "figure_ref"]
    assert len(figs) == 1


async def test_unified_convert_preview_and_direct_commit_db(tmp_path: Path) -> None:
    db_url = os.getenv(
        "TEST_DATABASE_URL",
        os.getenv(
            "DATABASE_URL",
            "postgresql+asyncpg://qbank:qbank_dev_pass@localhost:5432/qbank",
        ),
    )
    engine = create_async_engine(db_url, poolclass=NullPool)
    try:
        async with engine.connect() as conn:
            await conn.execute(__import__("sqlalchemy").text("SELECT 1"))
    except Exception as exc:
        await engine.dispose()
        pytest.skip(f"PostgreSQL 16 not reachable: {exc}")

    sm = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    storage = LocalVolumeStorage(str(tmp_path / "media"))
    settings = Settings(media_root=str(tmp_path / "media"), task_execution_mode="inline")
    png = _sample_png_bytes()
    docx_bytes = _sample_docx_with_image_bytes(png)

    created_q_ids: list[uuid.UUID] = []
    created_job_id: uuid.UUID | None = None
    created_exam_id: uuid.UUID | None = None
    created_asset_ids: list[uuid.UUID] = []

    try:
        async with sm() as db:
            # 1) Convert DOCX -> unified Markdown + Asset
            conv_docx = await convert_document_to_workspace(
                db,
                storage,
                filename="de_test.docx",
                raw_bytes=docx_bytes,
            )
            assert conv_docx.file_type == "docx"
            assert len(conv_docx.assets) == 1
            created_asset_ids.append(conv_docx.assets[0].asset_id)
            assert conv_docx.assets[0].url in conv_docx.markdown

            # 2) Convert TEX -> unified Markdown
            conv_tex = await convert_document_to_workspace(
                db,
                storage,
                filename="de_test.tex",
                raw_bytes=b"\\begin{ex}Tinh $1+1$.\\choice{1}{\\True 2}{3}{4}\\end{ex}",
            )
            assert conv_tex.file_type == "tex"
            assert "Câu 1." in conv_tex.markdown

            # 3) Preview Markdown with pasted /media/ image
            pasted = storage.put_bytes(png, "png", "image/png")
            preview_md = (
                f"{conv_docx.markdown}\n\n"
                "Câu 2. Câu dán ảnh trực tiếp.\n"
                f"![Hình dán](/media/{pasted.key})\n"
                "A. Đúng   B. Sai   C. Không   D. Có\n"
                "Lời giải.\nChọn A.\n"
            )
            preview = await preview_markdown_questions(
                db,
                storage,
                settings,
                markdown=preview_md,
            )
            assert preview.total_items == 2
            assert any(b.get("type") == "figure_ref" for b in preview.items[0].stem_blocks)
            assert any(b.get("type") == "figure_ref" for b in preview.items[1].stem_blocks)

            # 4) Direct Commit to Question Bank + create Exam
            commit_req = DirectCommitRequest(
                filename="de_test.docx",
                mode="docx",
                markdown=preview_md,
                create_exam=True,
                exam_title="Đề kiểm tra thống nhất",
                items=[
                    DirectCommitItemIn(
                        item_index=it.item_index,
                        exam_index=it.exam_index,
                        part_label=it.part_label,
                        question_number=it.question_number,
                        question_type=it.question_type,
                        cognitive_level=it.cognitive_level,
                        stem_blocks=it.stem_blocks,  # type: ignore[arg-type]
                        payload_json=it.payload_json,
                        solution_blocks=it.solution_blocks,  # type: ignore[arg-type]
                        source_label=it.source_label,
                        match_status=it.match_status,
                        warnings_json=it.warnings_json,
                    )
                    for it in preview.items
                ],
            )
            out = await direct_commit_questions(db, storage, settings, commit_req)
            created_job_id = out.import_job_id
            created_q_ids = list(out.question_ids)
            created_exam_id = out.exam_id
            assert out.created_count == 2
            assert created_exam_id is not None

            q1 = await db.get(Question, created_q_ids[0])
            assert q1 is not None
            assert q1.status == "draft"
            assert any(b.get("type") == "figure_ref" for b in q1.stem_blocks)
    finally:
        async with sm() as db:
            if created_exam_id is not None:
                ex = await db.get(Exam, created_exam_id)
                if ex is not None:
                    await db.delete(ex)
            for qid in created_q_ids:
                q = await db.get(Question, qid)
                if q is not None:
                    await db.delete(q)
            if created_job_id is not None:
                job = await db.get(ImportJob, created_job_id)
                jrec_id = job.job_record_id if job is not None else None
                if job is not None:
                    await db.delete(job)
                if jrec_id is not None:
                    jrec = await db.get(JobRecord, jrec_id)
                    if jrec is not None:
                        await db.delete(jrec)
            for aid in created_asset_ids:
                ast = await db.get(Asset, aid)
                if ast is not None:
                    await db.delete(ast)
            await db.commit()
        await engine.dispose()


def test_essay_recognition_phan_ii_tu_luan_and_sub_solutions() -> None:
    md = (
        "PHẦN I. TRẮC NGHIỆM (3,0 điểm)\n"
        "Câu 1. Đạo hàm của $x^2$ là\n"
        "A. $2x$   B. $x$   C. $2$   D. $x^2$\n"
        "Lời giải.\n"
        "Chọn A.\n\n"
        "PHẦN II. TỰ LUẬN (7,0 điểm)\n"
        "Câu 1. Cho biểu thức $P = x^2 - 4x + 3$.\n"
        "a) (0,5 điểm) Tính giá trị của $P$ khi $x = 1$.\n"
        "b) Tìm giá trị nhỏ nhất của $P$. (1,0 điểm)\n"
        "Lời giải.\n"
        "a) Thay $x=1$ ta được $P = 0$.\n"
        "b) Ta có $P = (x-2)^2 - 1 \\ge -1$.\n\n"
        "Bài 2 (2,0 điểm). Giải phương trình $2x - 6 = 0$.\n"
        "Lời giải.\n"
        "Ta có $x = 3$.\n"
    )
    parsed = parse_ocr_markdown_to_import_result(md)
    assert len(parsed.items) == 3

    q1, q2, q3 = parsed.items
    assert q1.question_type == "mcq"
    assert q1.part_label == "I"

    assert q2.question_type == "essay"
    assert q2.part_label == "IV"
    subs = q2.payload_json["sub_questions"]
    assert [s["key"] for s in subs] == ["a", "b"]
    assert subs[0]["points"] == 0.5
    assert subs[0]["prompt_blocks"][0]["text"] == "Tính giá trị của $P$ khi $x = 1$."
    assert subs[0]["solution_blocks"][0]["text"] == "Thay $x=1$ ta được $P = 0$."
    assert subs[1]["points"] == 1.0
    assert subs[1]["prompt_blocks"][0]["text"] == "Tìm giá trị nhỏ nhất của $P$."
    assert subs[1]["solution_blocks"][0]["text"] == "Ta có $P = (x-2)^2 - 1 \\ge -1$."
    assert q2.match_status == "matched"

    assert q3.question_type == "essay"
    assert q3.part_label == "IV"
    assert q3.question_number == 2
    assert q3.stem_blocks[0]["text"] == "Giải phương trình $2x - 6 = 0$."
    assert q3.solution_blocks[0]["text"] == "Ta có $x = 3$."
    assert q3.match_status == "matched"


def test_essay_auto_inference_for_bai_without_part_header() -> None:
    md = (
        "**Bài 1.** Cho tam giác $ABC$ vuông tại $A$.\n"
        "1) Chứng minh $AB^2 + AC^2 = BC^2$. (1,5 điểm)\n"
        "2) (0,5 điểm) Tính $BC$ biết $AB=3, AC=4$.\n"
        "Lời giải.\n"
        "1) Theo định lí Pythagore.\n"
        "2) Ta có $BC = 5$.\n\n"
        "Câu 2 (2,0 điểm). Giải bất phương trình $x + 1 > 0$.\n"
        "a. Tìm nghiệm nguyên dương nhỏ nhất.\n"
        "Lời giải.\n"
        "a. Nghiệm nguyên dương nhỏ nhất là $x = 1$.\n"
    )
    parsed = parse_ocr_markdown_to_import_result(md)
    assert len(parsed.items) == 2

    b1, c2 = parsed.items
    assert b1.question_type == "essay"
    assert b1.part_label == "IV"
    assert [s["key"] for s in b1.payload_json["sub_questions"]] == ["1", "2"]
    assert b1.payload_json["sub_questions"][0]["points"] == 1.5
    assert b1.payload_json["sub_questions"][1]["points"] == 0.5
    assert (
        b1.payload_json["sub_questions"][0]["solution_blocks"][0]["text"]
        == "Theo định lí Pythagore."
    )
    assert b1.payload_json["sub_questions"][1]["solution_blocks"][0]["text"] == "Ta có $BC = 5$."
    assert b1.match_status == "matched"

    assert c2.question_type == "essay"
    assert c2.part_label == "IV"
    assert [s["key"] for s in c2.payload_json["sub_questions"]] == ["a"]
    assert (
        c2.payload_json["sub_questions"][0]["solution_blocks"][0]["text"]
        == "Nghiệm nguyên dương nhỏ nhất là $x = 1$."
    )
    assert c2.match_status == "matched"


def test_multiline_trailing_double_dollar_does_not_swallow_essay_section() -> None:
    md = (
        "PHẦN III. TRẢ LỜI NGẮN\n"
        "Câu 2. Cho mẫu số liệu ghép nhóm:\n"
        "Độ dài (m)   $$\n"
        "\\begin{array}{c|c} [0;2) & 5 \\\\ [2;4) & 7 \\end{array}\n"
        "$$\n"
        "Tính độ lệch chuẩn của mẫu số liệu.\n\n"
        "Câu 3. Tỉ lệ tăng trưởng đạt $2%$ mỗi năm.\n\n"
        "Câu 4. Tính quãng đường đi được.\n\n"
        "PHẦN IV. (3,0 điểm) Tự luận.\n"
        "Câu 1. Cho hàm số $y = x^3 - 3x$.\n"
        "a) (0,25 điểm) Tính $y'$.\n"
        "b) (0,5 điểm) Tìm cực trị.\n\n"
        "Câu 2. Giải phương trình $\\sin x = 0$.\n\n"
        "Câu 3. Tính tích phân $I = \\int_0^1 x\\,dx$.\n"
    )
    parsed = parse_ocr_markdown_to_import_result(md)
    assert len(parsed.items) == 6

    c2, c3, c4, e1, e2, e3 = parsed.items
    assert (c2.part_label, c2.question_number, c2.question_type) == ("III", 2, "short_answer")
    assert any(
        b.get("type") == "rich_text"
        and b.get("text", "").startswith("$$")
        and b.get("text", "").endswith("$$")
        for b in c2.stem_blocks
    )

    assert (c3.part_label, c3.question_number, c3.question_type) == ("III", 3, "short_answer")
    assert "$2\\%$" in c3.stem_blocks[0]["text"]
    assert (c4.part_label, c4.question_number, c4.question_type) == ("III", 4, "short_answer")

    for qnum, item in [(1, e1), (2, e2), (3, e3)]:
        assert item.question_type == "essay"
        assert item.part_label == "IV"
        assert item.question_number == qnum

    subs = e1.payload_json["sub_questions"]
    assert [s["key"] for s in subs] == ["a", "b"]
    assert [s["points"] for s in subs] == [0.25, 0.5]


def test_orphan_double_dollar_stops_before_next_question() -> None:
    md = (
        "PHẦN I.\n"
        "Câu 1. Biểu thức lỗi\n"
        "$$\n"
        "\\frac{1}{2}\n\n"
        "PHẦN IV. Tự luận\n"
        "Câu 1. Giải phương trình $x^2 - 1 = 0$.\n"
    )
    parsed = parse_ocr_markdown_to_import_result(md)
    assert len(parsed.items) == 2
    assert parsed.items[1].question_type == "essay"
    assert parsed.items[1].part_label == "IV"


def test_build_docx_and_tex_source_pages_preserve_layout_and_anchors() -> None:
    import io
    import zipfile

    from app.services.imports.source_preview import build_docx_source_pages, build_tex_source_pages

    doc_xml = """<?xml version="1.0" encoding="UTF-8"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
            xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
  <w:body>
    <w:p>
      <w:pPr><w:jc w:val="center"/></w:pPr>
      <w:r><w:rPr><w:b/><w:color w:val="1D4ED8"/></w:rPr><w:t>ĐỀ KIỂM TRA TOÁN 10</w:t></w:r>
    </w:p>
    <w:p>
      <w:r><w:t>PHẦN II. TRẮC NGHIỆM ĐÚNG SAI</w:t></w:r>
    </w:p>
    <w:p>
      <w:r>
        <w:rPr><w:u w:val="single"/><w:highlight w:val="yellow"/></w:rPr>
        <w:t>» Câu 3. </w:t>
      </w:r>
      <w:r><w:rPr><w:i/></w:rPr><w:t>Giải phương trình </w:t></w:r>
      <m:oMath><m:r><m:t>x=1</m:t></m:r></m:oMath>
    </w:p>
    <w:tbl>
      <w:tr>
        <w:tc><w:p><w:r><w:t>A. Đáp án 1</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>B. Đáp án 2</w:t></w:r></w:p></w:tc>
      </w:tr>
    </w:tbl>
    <w:p>
      <w:pPr><w:pageBreakBefore/></w:pPr>
      <w:r><w:t>PHẦN IV. TỰ LUẬN</w:t></w:r>
    </w:p>
    <w:p>
      <w:r><w:t>Bài 1. Chứng minh bất đẳng thức.</w:t></w:r>
    </w:p>
  </w:body>
</w:document>"""

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", doc_xml)

    pages = build_docx_source_pages(buf.getvalue(), {})
    assert len(pages) == 2
    p1_nodes = pages[0].nodes
    assert p1_nodes[0].kind == "paragraph"
    assert p1_nodes[0].align == "center"
    assert p1_nodes[0].runs[0].bold is True
    assert p1_nodes[0].runs[0].color == "#1d4ed8"

    q3_node = p1_nodes[2]
    assert q3_node.kind == "paragraph"
    assert q3_node.anchor_part == "II"
    assert q3_node.anchor_number == 3
    assert q3_node.runs[0].underline is True
    assert q3_node.runs[0].highlight == "#fef08a"
    assert q3_node.runs[1].italic is True
    assert any(r.kind == "math" and r.latex == "x=1" for r in q3_node.runs)

    assert p1_nodes[3].kind == "table"
    assert len(p1_nodes[3].rows[0]) == 2

    p2_nodes = pages[1].nodes
    assert p2_nodes[1].kind == "paragraph"
    assert p2_nodes[1].anchor_part == "IV"
    assert p2_nodes[1].anchor_number == 1

    tex_pages = build_tex_source_pages(
        "PHẦN I. TRẮC NGHIỆM\n\nCâu 5. Tính $a+b$.\n\n| A. 1 | B. 2 |\n| --- | --- |\n"
    )
    assert len(tex_pages) == 1
    assert any(
        n.kind == "paragraph"
        and n.anchor_part == "I"
        and n.anchor_number == 5
        and any(r.kind == "math" and r.latex == "a+b" for r in n.runs)
        for n in tex_pages[0].nodes
    )


async def test_unified_import_strips_points_until_exam_authoring(tmp_path: Path) -> None:
    db_url = os.getenv(
        "TEST_DATABASE_URL",
        os.getenv(
            "DATABASE_URL",
            "postgresql+asyncpg://qbank:qbank_dev_pass@localhost:5432/qbank",
        ),
    )
    engine = create_async_engine(db_url, poolclass=NullPool)
    try:
        async with engine.connect() as conn:
            await conn.execute(__import__("sqlalchemy").text("SELECT 1"))
    except Exception as exc:
        await engine.dispose()
        pytest.skip(f"PostgreSQL 16 not reachable: {exc}")

    sm = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    storage = LocalVolumeStorage(str(tmp_path / "media"))
    settings = Settings(media_root=str(tmp_path / "media"), task_execution_mode="inline")

    created_q_ids: list[uuid.UUID] = []
    created_job_id: uuid.UUID | None = None
    created_exam_id: uuid.UUID | None = None

    try:
        async with sm() as db:
            essay_md = (
                "PHẦN II. TỰ LUẬN\n"
                "Bài 1. (2,0 điểm) Cho tam giác ABC.\n"
                "a) (1,5 điểm) Chứng minh vuông.\n"
                "b) (0,5 điểm) Tính diện tích.\n"
            )
            preview = await preview_markdown_questions(db, storage, settings, markdown=essay_md)
            assert preview.total_items == 1
            subs = preview.items[0].payload_json["sub_questions"]
            assert [s["points"] for s in subs] == [None, None]

            commit_req = DirectCommitRequest(
                filename="tu_luan_khong_diem.md",
                mode="unified_markdown",
                markdown=essay_md,
                create_exam=True,
                exam_title="Đề tự luận tự nhập điểm",
                items=[
                    DirectCommitItemIn(
                        item_index=it.item_index,
                        exam_index=it.exam_index,
                        part_label=it.part_label,
                        question_number=it.question_number,
                        question_type=it.question_type,
                        cognitive_level=it.cognitive_level,
                        stem_blocks=it.stem_blocks,  # type: ignore[arg-type]
                        payload_json=it.payload_json,
                        solution_blocks=it.solution_blocks,  # type: ignore[arg-type]
                        source_label=it.source_label,
                        match_status=it.match_status,
                        warnings_json=it.warnings_json,
                    )
                    for it in preview.items
                ],
            )
            out = await direct_commit_questions(db, storage, settings, commit_req)
            created_job_id = out.import_job_id
            created_q_ids = list(out.question_ids)
            created_exam_id = out.exam_id

            q_saved = await db.get(Question, created_q_ids[0])
            assert q_saved is not None
            assert q_saved.default_points is None
            assert [s["points"] for s in q_saved.payload_json["sub_questions"]] == [None, None]
    finally:
        async with sm() as db:
            if created_exam_id is not None:
                ex = await db.get(Exam, created_exam_id)
                if ex:
                    await db.delete(ex)
            for qid in created_q_ids:
                q = await db.get(Question, qid)
                if q:
                    await db.delete(q)
            if created_job_id is not None:
                job = await db.get(ImportJob, created_job_id)
                if job:
                    jr_id = job.job_record_id
                    await db.delete(job)
                    jr = await db.get(JobRecord, jr_id)
                    if jr:
                        await db.delete(jr)
            await db.commit()
        await engine.dispose()

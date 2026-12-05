"""End-to-end 2-pass XeLaTeX PDF test compiling all 5 exams (105 questions) from sample DOCX."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import Settings
from app.services.export.latex_builder import build_collection_latex
from app.services.export.models import (
    ExportAssetData,
    ExportBranding,
    ExportCollectionData,
    ExportExam,
    ExportQuestion,
    ExportSection,
)
from app.services.export.toolchain import ToolchainRunner
from app.services.export.xelatex_runner import compile_latex_to_pdf
from app.services.ingestion.matcher import parse_docx_combined

SAMPLE_DOCX = (
    Path(__file__).resolve().parents[3]
    / "example-data"
    / "Bo_de_on_tap_CK1_Toan12_ThS_Truong_Tran_Thu_Thuy.docx"
)

_PART_TITLES = {
    "I": "Câu trắc nghiệm nhiều phương án lựa chọn",
    "II": "Câu trắc nghiệm đúng sai",
    "III": "Câu trắc nghiệm trả lời ngắn",
    "IV": "Tự luận",
}


@pytest.mark.tex
async def test_pdf_export_e2e_sample_105_questions_booklet():
    assert SAMPLE_DOCX.is_file()
    settings = Settings(
        tex_execution_mode="docker_exec",
        tex_docker_container="qbank-dev-tex",
        tex_temp_dir="/tmp/qbank-work",
    )
    runner = ToolchainRunner(settings)
    health = await runner.check_health()
    if not health.get("healthy"):
        pytest.skip(f"qbank-dev-tex toolchain not available: {health}")

    parsed = parse_docx_combined(SAMPLE_DOCX.read_bytes())
    assert len(parsed.items) == 105

    assets_map: dict[str, ExportAssetData] = {
        sha: ExportAssetData(
            id=sha,
            kind="image",
            file_bytes=img.data,
            ext=img.ext,
            mime_type=img.mime_type,
            sha256=sha,
        )
        for sha, img in parsed.images.items()
    }

    by_exam: dict[int, dict[str, list[ExportQuestion]]] = {}
    for draft in parsed.items:
        exam_buckets = by_exam.setdefault(draft.exam_index, {})
        sec_list = exam_buckets.setdefault(draft.part_label, [])
        sec_list.append(
            ExportQuestion(
                id=f"d{draft.exam_index}_{draft.part_label}_{draft.question_number}",
                number=draft.question_number,
                question_type=draft.question_type,
                stem_blocks=draft.stem_blocks,
                payload_json=draft.payload_json,
                solution_blocks=draft.solution_blocks,
                source_label=draft.source_label,
            )
        )

    exams: list[ExportExam] = []
    for exam_idx in sorted(by_exam):
        sections: list[ExportSection] = []
        for part in ("I", "II", "III", "IV"):
            qs = by_exam[exam_idx].get(part, [])
            if qs:
                sections.append(
                    ExportSection(
                        part_label=part,
                        title=_PART_TITLES[part],
                        question_type=qs[0].question_type,
                        questions=qs,
                    )
                )
        exams.append(
            ExportExam(
                id=f"exam_{exam_idx}",
                title=f"Đề số {exam_idx}",
                school_year="2026 - 2027",
                sections=sections,
            )
        )

    collection = ExportCollectionData(
        id="sample_booklet",
        title="Bộ đề ôn tập Cuối Kỳ 1 — Toán 12",
        subtitle="Cấu trúc Công văn 7991/BGDĐT-GDTrH",
        school_year="2026 - 2027",
        foreword_markdown="Tuyển tập 5 đề kiểm tra định kỳ gồm 105 câu hỏi.",
        include_toc=True,
        solution_layout="interleaved",
        exams=exams,
    )
    branding = ExportBranding(
        name="Mặc định — Toán THPT (CV 7991)",
        org_name="Question Bank Toán THPT",
        author_name="Kiểm thử tự động",
    )

    tex_source, asset_files = build_collection_latex(
        collection,
        branding,
        assets_map,
        mode="full_solution",
    )

    work_root = Path(settings.tex_temp_dir)
    before_entries = set(work_root.iterdir()) if work_root.is_dir() else set()

    result = await compile_latex_to_pdf(
        tex_source,
        asset_files,
        runner,
        two_pass=True,
    )
    assert result.ok, f"XeLaTeX failed: {result.error}\n{result.log[-2000:]}"
    assert result.passes == 2
    assert result.pdf_bytes is not None
    assert result.pdf_bytes.startswith(b"%PDF-")
    assert len(result.pdf_bytes) > 50_000

    after_entries = set(work_root.iterdir())
    assert after_entries == before_entries

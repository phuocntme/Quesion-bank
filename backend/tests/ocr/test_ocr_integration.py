"""Tests for integrated OCR service client, Markdown-to-ImportItem converter, and commit flow."""

from __future__ import annotations

import io
import os
import uuid
from pathlib import Path

import pytest
from PIL import Image
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.storage import LocalVolumeStorage
from app.models.asset import Asset
from app.models.import_job import ImportItem, ImportJob
from app.schemas.ocr import OcrCommitImportRequest
from app.services.ocr.markdown_importer import parse_ocr_markdown_to_import_result
from app.services.ocr.service import (
    _rewrite_session_urls,
    check_ocr_health,
    commit_ocr_to_import_job,
)


def _sample_png_bytes() -> bytes:
    img = Image.new("RGB", (120, 80), (255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


async def test_ocr_health_graceful_when_offline() -> None:
    settings = Settings(ocr_service_url="http://127.0.0.1:59999", task_execution_mode="inline")
    health = await check_ocr_health(settings)
    assert health.available is False
    assert health.status == "unavailable"


def test_rewrite_ocr_session_urls() -> None:
    payload = {
        "pages": [{"display_image_url": "/api/sessions/abc123/files/page_1_display.png"}],
        "markdown_snippet": "![Hình 1](/api/sessions/abc123/files/figures/figure_1.png)",
    }
    rewritten = _rewrite_session_urls(payload)
    assert rewritten["pages"][0]["display_image_url"] == (
        "/api/ocr/sessions/abc123/files/page_1_display.png"
    )
    assert rewritten["markdown_snippet"] == (
        "![Hình 1](/api/ocr/sessions/abc123/files/figures/figure_1.png)"
    )


def test_parse_ocr_markdown_to_import_result_all_4_types() -> None:
    png = _sample_png_bytes()
    md = """
ĐỀ SỐ 1
PHẦN I. Câu trắc nghiệm nhiều phương án lựa chọn.
Câu 1. Tiệm cận đứng của đồ thị hàm số $y = \\frac{2x+1}{x-1}$ là:
![Hình 1](/api/ocr/sessions/sess01/files/figures/fig_1.png)
A. $x = -2$   B. $x = 2$   C. $x = 1$   D. $x = -1$

PHẦN II. Câu trắc nghiệm đúng sai.
Câu 1. Cho bảng số liệu ghép nhóm sau:
| Tuổi thọ | [14; 15) | [15; 16) | [16; 17) |
| --- | --- | --- | --- |
| Số con hổ | 1 | 3 | 8 |
a) Khoảng biến thiên là $3$.
b) Tần số lớn nhất là $8$.
c) Giá trị đại diện nhóm đầu là $14,5$.
d) Cỡ mẫu là $12$.

PHẦN III. Câu trắc nghiệm trả lời ngắn.
Câu 1. Tính thời gian thuyền qua sông (giây).

PHẦN IV. Tự luận.
Câu 1. Tính tích phân.
a) Thiết lập biểu thức. (0,5 điểm)
b) Tính giá trị cuối. (0,5 điểm)

ĐÁP ÁN ĐỀ SỐ 1
| 1. C |
| --- |
| 1. C |

| Câu | a) | b) | c) | d) |
| --- | --- | --- | --- | --- |
| Câu 1 | Đ | Đ | Đ | S |

| Câu | 1 |
| --- | --- |
| Đáp số | 25 |

LỜI GIẢI CHI TIẾT ĐỀ SỐ 1
PHẦN I.
Câu 1.
Lời giải.
Mẫu $x - 1 = 0 \\Leftrightarrow x = 1$. Chọn C.
PHẦN III.
Câu 1.
Lời giải.
Đáp số là $25$ giây.
"""
    res = parse_ocr_markdown_to_import_result(
        md,
        image_blobs={"fig_1.png": png},
    )
    assert len(res.items) == 4
    by_part = {it.part_label: it for it in res.items}
    assert by_part["I"].question_type == "mcq"
    assert any(b["type"] == "figure_ref" for b in by_part["I"].stem_blocks)
    assert any(o["is_correct"] for o in by_part["I"].payload_json["options"] if o["key"] == "C")

    assert by_part["II"].question_type == "true_false"
    assert any(b["type"] == "grouped_stats_table" for b in by_part["II"].stem_blocks)
    tf_map = {s["key"]: s["is_true"] for s in by_part["II"].payload_json["statements"]}
    assert tf_map == {"a": True, "b": True, "c": True, "d": False}

    assert by_part["III"].question_type == "short_answer"
    assert by_part["III"].payload_json["answer_display"] == "25"

    assert by_part["IV"].question_type == "essay"
    assert len(by_part["IV"].payload_json["sub_questions"]) == 2


async def test_commit_ocr_to_import_job_persists_items_and_assets(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
            await conn.execute(text("SELECT 1"))
    except Exception as exc:
        await engine.dispose()
        pytest.skip(f"PostgreSQL 16 not reachable: {exc}")

    sm = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    png = _sample_png_bytes()

    async def _fake_fetch(_settings: Settings, _sid: str, _fname: str) -> tuple[bytes, str]:
        return png, "image/png"

    monkeypatch.setattr("app.services.ocr.service.fetch_ocr_session_file", _fake_fetch)

    storage = LocalVolumeStorage(str(tmp_path / "media"))
    md = """
PHẦN I.
Câu 1. Câu hỏi thử nghiệm OCR.
![Đồ thị](/api/ocr/sessions/sess99/files/figures/crop_1.png)
A. $1$
B. $2$
C. $3$
D. $4$

LỜI GIẢI.
PHẦN I.
Câu 1.
Lời giải.
Chọn B.
"""
    created_job_id: uuid.UUID | None = None
    created_jrec_id: uuid.UUID | None = None
    created_asset_id: uuid.UUID | None = None
    try:
        async with sm() as db:
            out = await commit_ocr_to_import_job(
                db,
                storage,
                Settings(media_root=str(tmp_path / "media"), task_execution_mode="inline"),
                "sess99",
                OcrCommitImportRequest(
                    markdown=md,
                    filename="ocr_sample.pdf",
                    source_label="OCR Đề test",
                ),
            )
            created_job_id = out.import_job_id
            created_jrec_id = out.job_record_id
            assert out.total_items == 1
            assert out.unique_images == 1

            job = await db.get(ImportJob, out.import_job_id)
            assert job is not None
            assert job.mode == "ocr_markdown"
            assert job.status == "ready_for_review"

            items = list(
                (
                    await db.execute(
                        select(ImportItem).where(ImportItem.import_job_id == out.import_job_id)
                    )
                )
                .scalars()
                .all()
            )
            assert len(items) == 1
            fig_blocks = [b for b in items[0].stem_blocks if b["type"] == "figure_ref"]
            assert len(fig_blocks) == 1
            created_asset_id = uuid.UUID(fig_blocks[0]["asset_id"])
            asset = await db.get(Asset, created_asset_id)
            assert asset is not None
            assert asset.kind == "image"
    finally:
        async with sm() as db:
            if created_job_id is not None:
                job = await db.get(ImportJob, created_job_id)
                if job is not None:
                    await db.delete(job)
            if created_jrec_id is not None:
                from app.models.job_record import JobRecord

                jrec = await db.get(JobRecord, created_jrec_id)
                if jrec is not None:
                    await db.delete(jrec)
            if created_asset_id is not None:
                ast = await db.get(Asset, created_asset_id)
                if ast is not None:
                    await db.delete(ast)
            await db.commit()
        await engine.dispose()

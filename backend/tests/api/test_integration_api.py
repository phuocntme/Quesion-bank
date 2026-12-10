"""PostgreSQL 16 integration tests for taxonomy, questions/versioning, DOCX import, and media."""

from __future__ import annotations

import asyncio
import io
import os
import zipfile
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.storage import LocalVolumeStorage
from app.main import create_app

SAMPLE_DOCX = (
    Path(__file__).resolve().parents[3]
    / "example-data"
    / "Bo_de_on_tap_CK1_Toan12_ThS_Truong_Tran_Thu_Thuy.docx"
)


async def _make_pg_client(tmp_path: Path, *, media_serve_mode: str = "direct"):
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
        pytest.skip(f"PostgreSQL 16 not reachable for integration test: {exc}")

    sm = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    settings = Settings(
        database_url=db_url,
        task_execution_mode="inline",
        media_root=str(tmp_path / "media"),
        media_serve_mode=media_serve_mode,
        app_access_key="",
    )
    storage = LocalVolumeStorage(settings.media_root)
    app = create_app(settings=settings, sessionmaker=sm, storage=storage)
    return app, engine


async def test_integration_taxonomy_questions_versioning_and_docx_import(tmp_path):
    app, engine = await _make_pg_client(tmp_path, media_serve_mode="direct")
    created_tax_ids: list[str] = []
    created_question_ids: list[str] = []
    created_import_id: str | None = None

    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            # 1. Health & blueprints
            r_health = await client.get("/api/health")
            assert r_health.status_code == 200
            assert r_health.json()["database"] == "ok"

            r_bps = await client.get("/api/blueprints")
            assert r_bps.status_code == 200
            bp_codes = {b["code"] for b in r_bps.json()}
            assert {"cv_7991_thpt", "tn_thpt_2025"}.issubset(bp_codes)

            # 2. Taxonomy supports unlimited tree + cycle guard (safe on populated dev DB)
            r_tree_init = await client.get("/api/taxonomy/tree")
            assert r_tree_init.status_code == 200
            init_tree = r_tree_init.json()
            assert isinstance(init_tree, list)
            assert not any(n["name"] == "Toán 12 Test" for n in init_tree)

            r_root = await client.post(
                "/api/taxonomy",
                json={"name": "Toán 12 Test", "level_kind": "grade", "sort_order": 1},
            )
            assert r_root.status_code == 201
            root_id = r_root.json()["id"]
            created_tax_ids.append(root_id)

            r_child = await client.post(
                "/api/taxonomy",
                json={
                    "parent_id": root_id,
                    "name": "Chương I. Hàm số",
                    "level_kind": "chapter",
                    "sort_order": 1,
                },
            )
            assert r_child.status_code == 201
            child_id = r_child.json()["id"]

            # Reject moving root under its own child (cycle)
            r_cycle = await client.patch(
                f"/api/taxonomy/{root_id}",
                json={"update_parent": True, "parent_id": child_id},
            )
            assert r_cycle.status_code == 400

            # Reject non-cascade delete when children exist
            r_del_409 = await client.delete(f"/api/taxonomy/{root_id}")
            assert r_del_409.status_code == 409

            # 3. Question CRUD + versioning + restore
            r_q_create = await client.post(
                "/api/questions",
                json={
                    "question_type": "short_answer",
                    "cognitive_level": "vd",
                    "status": "draft",
                    "stem_blocks": [{"type": "rich_text", "text": "Tính $2 + 3$."}],
                    "payload_json": {"answer_display": "5", "accepted_values": ["5"]},
                    "solution_blocks": [{"type": "rich_text", "text": "$2 + 3 = 5$."}],
                    "taxonomy_node_ids": [child_id],
                },
            )
            assert r_q_create.status_code == 201
            q_id = r_q_create.json()["id"]
            created_question_ids.append(q_id)

            r_q_patch = await client.patch(
                f"/api/questions/{q_id}",
                json={
                    "stem_blocks": [{"type": "rich_text", "text": "Tính $2 + 4$."}],
                    "payload_json": {"answer_display": "6", "accepted_values": ["6"]},
                    "change_note": "Đổi số liệu",
                },
            )
            assert r_q_patch.status_code == 200
            assert "2 + 4" in r_q_patch.json()["search_text"]

            r_vers = await client.get(f"/api/questions/{q_id}/versions")
            assert r_vers.status_code == 200
            versions = r_vers.json()
            assert len(versions) == 2
            v1 = next(v for v in versions if v["version_number"] == 1)

            r_restore = await client.post(f"/api/questions/{q_id}/versions/{v1['id']}/restore")
            assert r_restore.status_code == 200
            assert "2 + 3" in r_restore.json()["search_text"]

            # Search via pg_trgm/ILIKE
            r_search = await client.get("/api/questions", params={"q": "2 + 3"})
            assert r_search.status_code == 200
            assert any(item["id"] == q_id for item in r_search.json()["items"])

            # 4. DOCX Import end-to-end (inline mode on sample 105-question DOCX)
            assert SAMPLE_DOCX.is_file()
            with SAMPLE_DOCX.open("rb") as fh:
                r_imp = await client.post(
                    "/api/imports/docx",
                    data={"mode": "combined", "validation_profile_code": "cv_7991_thpt"},
                    files={
                        "exam_file": (
                            SAMPLE_DOCX.name,
                            fh,
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        )
                    },
                )
            assert r_imp.status_code == 202
            imp_job = r_imp.json()
            created_import_id = imp_job["id"]
            job_rec_id = imp_job["job_record_id"]

            # Wait for inline background task via SSE endpoint (already completes fast)
            for _ in range(60):
                r_jr = await client.get(f"/api/jobs/{job_rec_id}")
                assert r_jr.status_code == 200
                if r_jr.json()["status"] in ("completed", "failed"):
                    break
                import asyncio

                await asyncio.sleep(0.2)

            assert r_jr.json()["status"] == "completed"
            r_imp_detail = await client.get(f"/api/imports/{created_import_id}")
            assert r_imp_detail.status_code == 200
            assert r_imp_detail.json()["total_items"] == 105
            assert r_imp_detail.json()["warning_items"] == 2
            assert r_imp_detail.json()["clean_items"] == 103

            r_items = await client.get(f"/api/imports/{created_import_id}/items")
            assert r_items.status_code == 200
            items = r_items.json()
            assert len(items) == 105

            # Verify extracted media URL serves 200 OK
            fig_urls = [
                b["url"]
                for it in items
                for b in it["stem_blocks"]
                if b.get("type") == "figure_ref" and b.get("url")
            ]
            assert len(fig_urls) > 0
            r_img = await client.get(fig_urls[0])
            assert r_img.status_code == 200
            assert r_img.headers["content-type"].startswith("image/")

            # Approve all clean items -> stored as status='draft'
            r_approve_clean = await client.post(f"/api/imports/{created_import_id}/approve-clean")
            assert r_approve_clean.status_code == 200
            ac_data = r_approve_clean.json()
            assert ac_data["approved_count"] == 103
            assert ac_data["skipped_count"] == 2
            created_question_ids.extend(ac_data["created_question_ids"])

            r_check_q = await client.get(f"/api/questions/{ac_data['created_question_ids'][0]}")
            assert r_check_q.status_code == 200
            assert r_check_q.json()["status"] == "draft"
    finally:
        # Clean up test artifacts from PostgreSQL
        async with engine.begin() as conn:
            for qid in created_question_ids:
                await conn.execute(text("DELETE FROM questions WHERE id = :id"), {"id": qid})
            if created_import_id:
                await conn.execute(
                    text("DELETE FROM import_jobs WHERE id = :id"), {"id": created_import_id}
                )
            for tid in created_tax_ids:
                await conn.execute(text("DELETE FROM taxonomy_nodes WHERE id = :id"), {"id": tid})
        await engine.dispose()


def _build_svg_and_ole_docx() -> bytes:
    content_types = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="svg" ContentType="image/svg+xml"/>
  <Override PartName="/word/document.xml"
    ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""
    root_rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1"
    Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
    Target="word/document.xml"/>
</Relationships>"""
    doc_rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rSvgSafe"
    Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
    Target="media/safe.svg"/>
  <Relationship Id="rSvgBad"
    Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
    Target="media/bad.svg"/>
</Relationships>"""

    def _p(inner: str) -> str:
        return f"<w:p>{inner}</w:p>"

    def _t(txt: str) -> str:
        return f'<w:r><w:t xml:space="preserve">{txt}</w:t></w:r>'

    def _svg_run(rid: str) -> str:
        return (
            "<w:r><w:drawing><wp:inline><a:graphic><a:graphicData><pic:pic><pic:blipFill>"
            f'<a:blip r:embed="{rid}"/>'
            "</pic:blipFill></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>"
        )

    def _tbl(rows: list[list[str]]) -> str:
        trs = []
        for row in rows:
            tcs = "".join(f"<w:tc>{_p(_t(c))}</w:tc>" for c in row)
            trs.append(f"<w:tr>{tcs}</w:tr>")
        return f"<w:tbl>{''.join(trs)}</w:tbl>"

    body_items = [
        _p(_t("PHẦN I. Trắc nghiệm nhiều phương án")),
        _p(
            _t("Câu 1. Đề có SVG và OLE ")
            + "<w:r><w:object><w:t>x</w:t></w:object></w:r>"
            + _svg_run("rSvgSafe")
        ),
        _p(_t("\tA. 1\tB. 2\tC. 3\tD. 4")),
        _p(_t("PHẦN III. Trả lời ngắn")),
        _p(_t("Câu 1. Đề có SVG lỗi ") + _svg_run("rSvgBad")),
        _p(_t("ĐÁP ÁN ĐỀ SỐ 1")),
        _tbl([["Câu", "1"], ["Chọn", "A"]]),
        _tbl([["Câu", "1"], ["Đáp án", "42"]]),
        _p(_t("LỜI GIẢI CHI TIẾT ĐỀ SỐ 1")),
        _p(_t("PHẦN I. Trắc nghiệm nhiều phương án")),
        _p(_t("Câu 1. Đề có SVG và OLE")),
        _p(_t("Lời giải.")),
        _p(_t("Chọn B.")),
    ]
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f"<w:body>{''.join(body_items)}<w:sectPr/></w:body></w:document>"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr(
            "word/media/safe.svg",
            (
                b'<svg xmlns="http://www.w3.org/2000/svg">'
                b'<script>alert(1)</script><circle r="4"/></svg>'
            ),
        )
        zf.writestr("word/media/bad.svg", b"not-valid-xml<<>>")
    return buf.getvalue()


async def test_integration_phase1_regressions(tmp_path):
    app, engine = await _make_pg_client(tmp_path, media_serve_mode="direct")
    created_question_ids: list[str] = []
    created_job_record_ids: list[str] = []
    created_tag_ids: list[str] = []
    created_asset_ids: list[str] = []

    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            # 1. Malformed payload_json -> 422 on create & update
            r_bad_create = await client.post(
                "/api/questions",
                json={
                    "question_type": "mcq",
                    "payload_json": {"options": "not-a-list"},
                },
            )
            assert r_bad_create.status_code == 422

            r_q1 = await client.post(
                "/api/questions",
                json={
                    "code": "REG-CLR-1",
                    "question_type": "short_answer",
                    "cognitive_level": "th",
                    "stem_blocks": [{"type": "rich_text", "text": "Tỉ lệ đạt 50%_ok trong lớp"}],
                    "payload_json": {"answer_display": "50", "accepted_values": ["50"]},
                    "solution_blocks": [{"type": "rich_text", "text": "50"}],
                    "default_points": 0.5,
                    "source_label": "Đề thử nghiệm",
                },
            )
            assert r_q1.status_code == 201
            q1_id = r_q1.json()["id"]
            created_question_ids.append(q1_id)

            r_q2 = await client.post(
                "/api/questions",
                json={
                    "question_type": "short_answer",
                    "stem_blocks": [{"type": "rich_text", "text": "Tỉ lệ đạt 500Xok trong lớp"}],
                    "payload_json": {"answer_display": "500"},
                    "solution_blocks": [{"type": "rich_text", "text": "500"}],
                },
            )
            assert r_q2.status_code == 201
            q2_id = r_q2.json()["id"]
            created_question_ids.append(q2_id)

            r_bad_patch = await client.patch(
                f"/api/questions/{q1_id}",
                json={"payload_json": {"numeric_value": "not-a-float"}},
            )
            assert r_bad_patch.status_code == 422

            # 2. PATCH omitting nullable fields preserves them; explicit null clears them
            r_keep = await client.patch(
                f"/api/questions/{q1_id}",
                json={"cognitive_level": "vd"},
            )
            assert r_keep.status_code == 200
            assert r_keep.json()["default_points"] == 0.5
            assert r_keep.json()["source_label"] == "Đề thử nghiệm"
            assert r_keep.json()["code"] == "REG-CLR-1"

            r_clear = await client.patch(
                f"/api/questions/{q1_id}",
                json={"default_points": None, "source_label": None, "code": None},
            )
            assert r_clear.status_code == 200
            assert r_clear.json()["default_points"] is None
            assert r_clear.json()["source_label"] is None
            assert r_clear.json()["code"] is None

            # 3. Search q wildcard escaping (%/ _)
            r_pct = await client.get("/api/questions", params={"q": "50%"})
            assert r_pct.status_code == 200
            pct_ids = {it["id"] for it in r_pct.json()["items"]}
            assert q1_id in pct_ids
            assert q2_id not in pct_ids

            r_under = await client.get("/api/questions", params={"q": "50%_"})
            assert r_under.status_code == 200
            under_ids = {it["id"] for it in r_under.json()["items"]}
            assert q1_id in under_ids
            assert q2_id not in under_ids

            # 4. SVG upload dedup (same asset.id) + security headers
            svg_bytes = (
                b'<svg xmlns="http://www.w3.org/2000/svg">'
                b"<script>evil()</script>"
                b'<rect width="10" height="10"/></svg>'
            )
            r_svg1 = await client.post(
                "/api/assets/upload",
                files={"file": ("shape.svg", svg_bytes, "image/svg+xml")},
            )
            assert r_svg1.status_code == 201
            a1 = r_svg1.json()
            created_asset_ids.append(a1["id"])
            assert a1["kind"] == "svg"

            r_svg2 = await client.post(
                "/api/assets/upload",
                files={"file": ("shape2.svg", svg_bytes, "image/svg+xml")},
            )
            assert r_svg2.status_code == 201
            assert r_svg2.json()["id"] == a1["id"]

            r_svg_media = await client.get(a1["url"])
            assert r_svg_media.status_code == 200
            assert "<script" not in r_svg_media.text
            assert r_svg_media.headers.get("x-content-type-options") == "nosniff"
            assert (
                r_svg_media.headers.get("content-security-policy")
                == "default-src 'none'; style-src 'unsafe-inline'; sandbox"
            )

            # 5. POST /api/tags returns 201 on create and 200 on existing
            tag_name = "Regression Tag 201-200"
            r_tag1 = await client.post("/api/tags", json={"name": tag_name})
            assert r_tag1.status_code == 201
            created_tag_ids.append(r_tag1.json()["id"])

            r_tag2 = await client.post("/api/tags", json={"name": tag_name})
            assert r_tag2.status_code == 200
            assert r_tag2.json()["id"] == r_tag1.json()["id"]

            # 6. DOCX import w/ embedded SVGs + staging PATCH & 409 guards
            docx_bytes = _build_svg_and_ole_docx()
            r_imp = await client.post(
                "/api/imports/docx",
                data={"mode": "combined", "validation_profile_code": "cv_7991_thpt"},
                files={
                    "exam_file": (
                        "svg_ole_test.docx",
                        docx_bytes,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )
            assert r_imp.status_code == 202
            imp_job = r_imp.json()
            imp_id = imp_job["id"]
            jr_id = imp_job["job_record_id"]
            created_job_record_ids.append(jr_id)

            for _ in range(50):
                r_jr = await client.get(f"/api/jobs/{jr_id}")
                assert r_jr.status_code == 200
                if r_jr.json()["status"] in ("completed", "failed"):
                    break
                await asyncio.sleep(0.1)
            assert r_jr.json()["status"] == "completed"

            r_items = await client.get(f"/api/imports/{imp_id}/items")
            assert r_items.status_code == 200
            items = r_items.json()
            assert len(items) == 2

            it1, it2 = items[0], items[1]
            # Item 1 has sanitized SVG asset & conflict + OLE warning
            fig1 = next(b for b in it1["stem_blocks"] if b.get("type") == "figure_ref")
            assert fig1["asset_id"] is not None
            created_asset_ids.append(fig1["asset_id"])
            r_emb_svg = await client.get(fig1["url"])
            assert r_emb_svg.status_code == 200
            assert "<script" not in r_emb_svg.text
            assert r_emb_svg.headers.get("x-content-type-options") == "nosniff"
            assert "content-security-policy" in r_emb_svg.headers

            assert it1["match_status"] == "answer_conflict"
            assert {w["code"] for w in it1["warnings_json"]} >= {
                "ANSWER_MISMATCH",
                "LEGACY_OLE_EQUATION",
            }

            # Item 2 had invalid SVG -> skipped with UNSAFE_SVG_SKIPPED, no asset created
            fig2 = next(b for b in it2["stem_blocks"] if b.get("type") == "figure_ref")
            assert fig2["asset_id"] is None
            assert it2["match_status"] == "missing_solution"
            assert {w["code"] for w in it2["warnings_json"]} >= {
                "UNSAFE_SVG_SKIPPED",
                "MISSING_SOLUTION",
            }

            # Metadata-only PATCH on Item 1 preserves answer_conflict & LEGACY_OLE_EQUATION
            r_meta = await client.patch(
                f"/api/imports/{imp_id}/items/{it1['id']}",
                json={"cognitive_level": "vd"},
            )
            assert r_meta.status_code == 200
            assert r_meta.json()["match_status"] == "answer_conflict"
            meta_codes = {w["code"] for w in r_meta.json()["warnings_json"]}
            assert "ANSWER_MISMATCH" in meta_codes
            assert "LEGACY_OLE_EQUATION" in meta_codes

            # Fixing payload clears answer_conflict; dismissing LEGACY_OLE_EQUATION removes it
            fixed_payload = dict(it1["payload_json"])
            for opt in fixed_payload["options"]:
                opt["is_correct"] = opt["key"] == "B"
            r_fix1 = await client.patch(
                f"/api/imports/{imp_id}/items/{it1['id']}",
                json={
                    "payload_json": fixed_payload,
                    "dismiss_warning_codes": ["LEGACY_OLE_EQUATION"],
                },
            )
            assert r_fix1.status_code == 200
            assert r_fix1.json()["match_status"] == "matched"
            assert r_fix1.json()["warnings_json"] == []

            # Fixing missing_solution on Item 2 transitions to matched (keeps UNSAFE_SVG_SKIPPED)
            r_fix2 = await client.patch(
                f"/api/imports/{imp_id}/items/{it2['id']}",
                json={"solution_blocks": [{"type": "rich_text", "text": "Đáp số là 42."}]},
            )
            assert r_fix2.status_code == 200
            assert r_fix2.json()["match_status"] == "matched"
            fix2_codes = {w["code"] for w in r_fix2.json()["warnings_json"]}
            assert "MISSING_SOLUTION" not in fix2_codes
            assert "UNSAFE_SVG_SKIPPED" in fix2_codes

            # Approve Item 1 -> 200, then PATCH/reject on approved -> 409
            r_app1 = await client.post(f"/api/imports/{imp_id}/items/{it1['id']}/approve")
            assert r_app1.status_code == 200
            created_question_ids.append(r_app1.json()["id"])

            assert (
                await client.patch(
                    f"/api/imports/{imp_id}/items/{it1['id']}",
                    json={"cognitive_level": "nb"},
                )
            ).status_code == 409
            assert (
                await client.post(f"/api/imports/{imp_id}/items/{it1['id']}/reject")
            ).status_code == 409

            # Reject Item 2 -> 200 (idempotent), then approve rejected -> 409
            assert (
                await client.post(f"/api/imports/{imp_id}/items/{it2['id']}/reject")
            ).status_code == 200
            assert (
                await client.post(f"/api/imports/{imp_id}/items/{it2['id']}/reject")
            ).status_code == 200
            assert (
                await client.post(f"/api/imports/{imp_id}/items/{it2['id']}/approve")
            ).status_code == 409

            r_imp_after = await client.get(f"/api/imports/{imp_id}")
            assert r_imp_after.status_code == 200
            assert r_imp_after.json()["approved_items"] == 1
    finally:
        async with engine.begin() as conn:
            for qid in created_question_ids:
                await conn.execute(text("DELETE FROM questions WHERE id = :id"), {"id": qid})
            for jid in created_job_record_ids:
                await conn.execute(text("DELETE FROM job_records WHERE id = :id"), {"id": jid})
            for tid in created_tag_ids:
                await conn.execute(text("DELETE FROM tags WHERE id = :id"), {"id": tid})
            for aid in created_asset_ids:
                await conn.execute(text("DELETE FROM assets WHERE id = :id"), {"id": aid})
        await engine.dispose()

"""PG16 integration tests for branding, vector assets, exams, collections, and exports."""

from __future__ import annotations

import asyncio
import io
import os
import uuid
import zipfile
from pathlib import Path
from typing import Any

import httpx
import openpyxl
import pytest
from lxml import etree
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.storage import LocalVolumeStorage
from app.main import create_app
from app.services.export.omml_writer import M
from app.services.export.toolchain import ToolchainRunner

DEFAULT_BRANDING_ID = "00000000-0000-0000-0000-000000000101"


def _db_url() -> str:
    return os.getenv(
        "TEST_DATABASE_URL",
        os.getenv(
            "DATABASE_URL",
            "postgresql+asyncpg://qbank:qbank_dev_pass@localhost:5432/qbank",
        ),
    )


async def _resolve_tex_settings() -> tuple[str, str, str, bool]:
    """Detect whether local or docker_exec (qbank-dev-tex) toolchain is reachable."""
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
        if health.get("healthy"):
            return (
                cand.tex_execution_mode,
                cand.tex_docker_container,
                cand.tex_temp_dir,
                True,
            )
    return cfg.tex_execution_mode, cfg.tex_docker_container, cfg.tex_temp_dir, False


async def _make_pg_app(
    tmp_path: Path,
    *,
    app_access_key: str = "",
    tex_execution_mode: str = "local",
    tex_docker_container: str = "qbank-dev-tex",
    tex_temp_dir: str = "/tmp/qbank-work",
) -> tuple[Any, AsyncEngine]:
    url = _db_url()
    engine = create_async_engine(url, poolclass=NullPool)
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
        database_url=url,
        task_execution_mode="inline",
        media_root=str(tmp_path / "media"),
        media_serve_mode="direct",
        app_access_key=app_access_key,
        app_secret_key="phase2-integration-secret",
        tex_execution_mode=tex_execution_mode,
        tex_docker_container=tex_docker_container,
        tex_temp_dir=tex_temp_dir,
    )
    storage = LocalVolumeStorage(settings.media_root)
    app = create_app(settings=settings, sessionmaker=sm, storage=storage)
    return app, engine


async def _wait_for_job(
    client: httpx.AsyncClient,
    job_id: str,
    *,
    headers: dict[str, str] | None = None,
    timeout_sec: float = 15.0,
) -> dict[str, Any]:
    steps = max(1, int(timeout_sec / 0.05))
    for _ in range(steps):
        res = await client.get(f"/api/jobs/{job_id}", headers=headers)
        assert res.status_code == 200
        data = res.json()
        if data["status"] in ("completed", "failed"):
            return data
        await asyncio.sleep(0.05)
    pytest.fail(f"Timed out waiting for job {job_id}")


async def _wait_for_export(
    client: httpx.AsyncClient,
    export_id: str,
    *,
    headers: dict[str, str] | None = None,
    timeout_sec: float = 30.0,
) -> dict[str, Any]:
    steps = max(1, int(timeout_sec / 0.05))
    for _ in range(steps):
        res = await client.get(f"/api/exports/{export_id}", headers=headers)
        assert res.status_code == 200
        data = res.json()
        if data["status"] in ("completed", "failed"):
            return data
        await asyncio.sleep(0.05)
    pytest.fail(f"Timed out waiting for export {export_id}")


async def _cleanup_db(
    engine: AsyncEngine,
    *,
    export_ids: list[str] | None = None,
    collection_ids: list[str] | None = None,
    exam_ids: list[str] | None = None,
    import_ids: list[str] | None = None,
    job_record_ids: list[str] | None = None,
    question_ids: list[str] | None = None,
    branding_ids: list[str] | None = None,
    asset_ids: list[str] | None = None,
    restore_default_branding: bool = True,
) -> None:
    async with engine.begin() as conn:
        for eid in export_ids or []:
            await conn.execute(text("DELETE FROM export_jobs WHERE id = :id"), {"id": eid})
        for cid in collection_ids or []:
            await conn.execute(
                text("DELETE FROM exam_collection_items WHERE collection_id = :id"),
                {"id": cid},
            )
            await conn.execute(
                text("DELETE FROM exam_collections WHERE id = :id"),
                {"id": cid},
            )
        for ex_id in exam_ids or []:
            await conn.execute(text("DELETE FROM exam_items WHERE exam_id = :id"), {"id": ex_id})
            await conn.execute(
                text("DELETE FROM exam_sections WHERE exam_id = :id"),
                {"id": ex_id},
            )
            await conn.execute(text("DELETE FROM exams WHERE id = :id"), {"id": ex_id})
        for imp_id in import_ids or []:
            await conn.execute(text("DELETE FROM import_jobs WHERE id = :id"), {"id": imp_id})
        for jid in job_record_ids or []:
            await conn.execute(text("DELETE FROM job_records WHERE id = :id"), {"id": jid})
        for qid in question_ids or []:
            await conn.execute(text("DELETE FROM questions WHERE id = :id"), {"id": qid})
        if restore_default_branding:
            await conn.execute(
                text("UPDATE branding_profiles SET is_default = true WHERE id = :id"),
                {"id": DEFAULT_BRANDING_ID},
            )
        for bid in branding_ids or []:
            if bid != DEFAULT_BRANDING_ID:
                await conn.execute(
                    text("DELETE FROM branding_profiles WHERE id = :id"),
                    {"id": bid},
                )
        for aid in asset_ids or []:
            await conn.execute(text("DELETE FROM assets WHERE id = :id"), {"id": aid})
    await engine.dispose()


def _build_two_exam_clean_docx() -> bytes:
    """Create a synthetic combined DOCX with 2 clean exams and zero QA warnings."""
    content_types = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override
    PartName="/word/document.xml"
    ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
  />
</Types>"""
    root_rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1"
    Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
    Target="word/document.xml"/>
</Relationships>"""

    def _p(inner: str) -> str:
        return f"<w:p>{inner}</w:p>"

    def _t(txt: str) -> str:
        return f'<w:r><w:t xml:space="preserve">{txt}</w:t></w:r>'

    def _tbl(rows: list[list[str]]) -> str:
        trs = []
        for row in rows:
            tcs = "".join(f"<w:tc>{_p(_t(c))}</w:tc>" for c in row)
            trs.append(f"<w:tr>{tcs}</w:tr>")
        return f"<w:tbl>{''.join(trs)}</w:tbl>"

    body_items = [
        _p(_t("ĐỀ SỐ 1")),
        _p(_t("PHẦN I. Trắc nghiệm nhiều phương án lựa chọn")),
        _p(_t("Câu 1. Giá trị của 1 + 1 bằng")),
        _p(_t("\tA. 1\tB. 2\tC. 3\tD. 4")),
        _p(_t("PHẦN III. Câu trắc nghiệm trả lời ngắn")),
        _p(_t("Câu 1. Tìm giá trị x thỏa mãn 2x = 10.")),
        _p(_t("ĐÁP ÁN ĐỀ SỐ 1")),
        _tbl([["Câu", "1"], ["Chọn", "B"]]),
        _tbl([["Câu", "1"], ["Đáp án", "5"]]),
        _p(_t("LỜI GIẢI CHI TIẾT ĐỀ SỐ 1")),
        _p(_t("PHẦN I. Trắc nghiệm nhiều phương án lựa chọn")),
        _p(_t("Câu 1. Giá trị của 1 + 1 bằng")),
        _p(_t("Lời giải.")),
        _p(_t("Ta có 1 + 1 = 2. Chọn B.")),
        _p(_t("PHẦN III. Câu trắc nghiệm trả lời ngắn")),
        _p(_t("Câu 1. Tìm giá trị x thỏa mãn 2x = 10.")),
        _p(_t("Lời giải.")),
        _p(_t("Suy ra x = 5.")),
        _p(_t("Đáp số: 5")),
        _p(_t("ĐỀ SỐ 2")),
        _p(_t("PHẦN I. Trắc nghiệm nhiều phương án lựa chọn")),
        _p(_t("Câu 1. Giá trị của 2 + 3 bằng")),
        _p(_t("\tA. 4\tB. 5\tC. 6\tD. 7")),
        _p(_t("ĐÁP ÁN ĐỀ SỐ 2")),
        _tbl([["Câu", "1"], ["Chọn", "B"]]),
        _p(_t("LỜI GIẢI CHI TIẾT ĐỀ SỐ 2")),
        _p(_t("PHẦN I. Trắc nghiệm nhiều phương án lựa chọn")),
        _p(_t("Câu 1. Giá trị của 2 + 3 bằng")),
        _p(_t("Lời giải.")),
        _p(_t("Ta có 2 + 3 = 5. Chọn B.")),
    ]
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(body_items)}<w:sectPr/></w:body></w:document>"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("word/document.xml", doc_xml)
    return buf.getvalue()


def _mcq_opt(key: str, text_val: str, *, is_correct: bool = False) -> dict[str, Any]:
    return {
        "key": key,
        "blocks": [{"type": "rich_text", "text": text_val}],
        "is_correct": is_correct,
    }


def _tf_stmt(key: str, text_val: str, is_true: bool) -> dict[str, Any]:
    return {
        "key": key,
        "blocks": [{"type": "rich_text", "text": text_val}],
        "is_true": is_true,
    }


async def _create_sample_questions(
    client: httpx.AsyncClient,
    vt_asset_id: str,
) -> list[str]:
    q_ids: list[str] = []
    mcq_payload = {
        "question_type": "mcq",
        "cognitive_level": "th",
        "status": "approved",
        "stem_blocks": [
            {"type": "rich_text", "text": r"Cho hàm số $f(x) = \frac{x^3}{3} - x$ có đồ thị:"},
            {
                "type": "figure_ref",
                "asset_id": vt_asset_id,
                "placement": "center",
                "width_cm": 11.0,
                "caption": "Bảng biến thiên",
            },
        ],
        "payload_json": {
            "options": [
                _mcq_opt("A", "$x = 0$"),
                _mcq_opt("B", "$x = -1$", is_correct=True),
                _mcq_opt("C", "$x = 2$"),
                _mcq_opt("D", "$x = 3$"),
            ]
        },
        "solution_blocks": [
            {
                "type": "rich_text",
                "text": r"Ta có $f'(x) = x^2 - 1 = 0 \Leftrightarrow x = \pm 1$.",
            },
            {
                "type": "grouped_stats_table",
                "orientation": "horizontal",
                "group_header": "Khoảng",
                "groups": [
                    {"label": "[10; 20)", "lower": 10.0, "upper": 20.0},
                    {"label": "[20; 30)", "lower": 20.0, "upper": 30.0},
                ],
                "value_kind": "frequency",
                "series": [{"label": "Số liệu", "values": [4.0, 6.0], "summary_label": "10"}],
            },
        ],
        "default_points": 0.25,
    }
    tf_payload = {
        "question_type": "true_false",
        "cognitive_level": "vd",
        "status": "approved",
        "stem_blocks": [{"type": "rich_text", "text": "Xét tính đúng sai của các mệnh đề sau:"}],
        "payload_json": {
            "statements": [
                _tf_stmt("a", "$1+1=2$", True),
                _tf_stmt("b", "$2+2=5$", False),
                _tf_stmt("c", "$3^2=9$", True),
                _tf_stmt("d", "$4<1$", False),
            ]
        },
        "solution_blocks": [{"type": "rich_text", "text": "Kiểm tra trực tiếp từng mệnh đề."}],
        "default_points": 1.0,
    }
    sa_payload = {
        "question_type": "short_answer",
        "cognitive_level": "vd",
        "status": "approved",
        "stem_blocks": [{"type": "rich_text", "text": r"Tính $\int_0^1 5x\,dx$."}],
        "payload_json": {
            "answer_display": "2,5",
            "accepted_values": ["2,5", "2.5"],
            "numeric_value": 2.5,
        },
        "solution_blocks": [{"type": "rich_text", "text": r"Giá trị bằng $\frac{5}{2} = 2,5$."}],
        "default_points": 0.5,
    }
    essay_payload = {
        "question_type": "essay",
        "cognitive_level": "vdc",
        "status": "approved",
        "stem_blocks": [{"type": "rich_text", "text": "Giải phương trình $x^2 - 5x + 6 = 0$."}],
        "payload_json": {
            "sub_questions": [
                {
                    "key": "a",
                    "prompt_blocks": [{"type": "rich_text", "text": "Tìm nghiệm thực."}],
                    "points": 1.0,
                    "solution_blocks": [{"type": "rich_text", "text": "Nghiệm $x=2, x=3$."}],
                }
            ]
        },
        "solution_blocks": [{"type": "rich_text", "text": "Phân tích $(x-2)(x-3)=0$."}],
        "default_points": 1.0,
    }
    for body in (mcq_payload, tf_payload, sa_payload, essay_payload):
        res = await client.post("/api/questions", json=body)
        assert res.status_code == 201
        q_ids.append(res.json()["id"])
    return q_ids


async def test_phase2_branding_assets_exams_collections_and_exports_api(tmp_path: Path) -> None:
    tex_mode, tex_container, tex_temp_dir, tex_healthy = await _resolve_tex_settings()
    access_key = "phase2-secret-key"
    app, engine = await _make_pg_app(
        tmp_path,
        app_access_key=access_key,
        tex_execution_mode=tex_mode,
        tex_docker_container=tex_container,
        tex_temp_dir=tex_temp_dir,
    )

    branding_ids: list[str] = []
    asset_ids: list[str] = []
    question_ids: list[str] = []
    exam_ids: list[str] = []
    collection_ids: list[str] = []
    export_ids: list[str] = []
    job_record_ids: list[str] = []

    try:
        key_headers = {"X-Access-Key": access_key}
        transport = httpx.ASGITransport(app=app)
        base_url = "http://testserver"
        async with (
            httpx.AsyncClient(
                transport=transport,
                base_url=base_url,
                headers=key_headers,
            ) as client,
            httpx.AsyncClient(transport=transport, base_url=base_url) as anon_client,
            httpx.AsyncClient(transport=transport, base_url=base_url) as cookie_client,
        ):
            # Access gate check & cookie login
            r_unauth_bp = await anon_client.get("/api/branding")
            assert r_unauth_bp.status_code == 401
            r_verify = await cookie_client.post(
                "/api/access/verify",
                json={"access_key": access_key},
            )
            assert r_verify.status_code == 200
            assert r_verify.json()["authenticated"] is True

            # 1. Branding CRUD + default toggle + 409 delete guard
            r_bp_list = await client.get("/api/branding")
            assert r_bp_list.status_code == 200
            has_default = any(
                bp["id"] == DEFAULT_BRANDING_ID and bp["is_default"] for bp in r_bp_list.json()
            )
            assert has_default

            r_bad_font = await client.post(
                "/api/branding",
                json={"name": "Bad Font", "font_family": "comic_sans"},
            )
            assert r_bad_font.status_code == 422

            r_bp1 = await client.post(
                "/api/branding",
                json={
                    "name": "Trường THPT Phase 2",
                    "is_default": True,
                    "org_name": "Sở GDĐT Mẫu",
                    "author_name": "Tổ Toán",
                    "font_family": "stix_two",
                    "primary_color_hex": "#1e3a8a",
                    "accent_color_hex": "#c62828",
                    "watermark_text": "MẪU THỬ",
                },
            )
            assert r_bp1.status_code == 201
            bp1 = r_bp1.json()
            branding_ids.append(bp1["id"])
            assert bp1["is_default"] is True
            assert bp1["primary_color_hex"] == "#1E3A8A"

            # Deleting current default or turning off sole default -> 409
            r_del_def = await client.delete(f"/api/branding/{bp1['id']}")
            assert r_del_def.status_code == 409
            r_unset_def = await client.patch(
                f"/api/branding/{bp1['id']}",
                json={"is_default": False},
            )
            assert r_unset_def.status_code == 409

            # Restore seeded default & test deleting a non-default profile
            r_restore = await client.patch(
                f"/api/branding/{DEFAULT_BRANDING_ID}",
                json={"is_default": True},
            )
            assert r_restore.status_code == 200
            assert r_restore.json()["is_default"] is True

            r_bp_tmp = await client.post(
                "/api/branding",
                json={"name": "Hồ sơ tạm", "is_default": False},
            )
            assert r_bp_tmp.status_code == 201
            r_del_tmp = await client.delete(f"/api/branding/{r_bp_tmp.json()['id']}")
            assert r_del_tmp.status_code == 204

            # 2. Vector Assets CRUD (variation_table, function_plot_2d, svg dedup, tikz)
            vt_spec = {
                "x_label": "x",
                "deriv_label": "f'(x)",
                "func_label": "f(x)",
                "points": [
                    {"x": r"-\infty", "deriv_mark": "", "y_pos": "bot", "y_text": r"-\infty"},
                    {"x": "-1", "deriv_mark": "0", "y_pos": "top", "y_text": "2"},
                    {"x": "1", "deriv_mark": "0", "y_pos": "bot", "y_text": "-2"},
                    {"x": r"+\infty", "deriv_mark": "", "y_pos": "top", "y_text": r"+\infty"},
                ],
                "interval_signs": ["+", "-", "+"],
            }
            r_vt = await client.post(
                "/api/assets/vector",
                json={"kind": "variation_table", "spec_json": vt_spec, "width_cm": 11.0},
            )
            assert r_vt.status_code == 201
            vt_asset = r_vt.json()
            asset_ids.append(vt_asset["id"])
            assert vt_asset["rendered_svg_url"].startswith("/media/")

            r_unauth_svg = await anon_client.get(vt_asset["rendered_svg_url"])
            assert r_unauth_svg.status_code == 401
            r_vt_svg = await cookie_client.get(vt_asset["rendered_svg_url"])
            assert r_vt_svg.status_code == 200
            assert "<svg" in r_vt_svg.text
            assert r_vt_svg.headers.get("x-content-type-options") == "nosniff"
            assert "content-security-policy" in r_vt_svg.headers

            r_plot = await client.post(
                "/api/assets/vector",
                json={
                    "kind": "function_plot_2d",
                    "spec_json": {
                        "x_min": -3,
                        "x_max": 3,
                        "y_min": -3,
                        "y_max": 4,
                        "curves": [{"expr": "x^3 - 3*x", "color": "#1D4ED8"}],
                    },
                },
            )
            assert r_plot.status_code == 201
            asset_ids.append(r_plot.json()["id"])

            uid_int = uuid.uuid4().int
            svg_w = 40 + (uid_int % 400)
            svg_h = 25 + ((uid_int >> 10) % 400)
            dirty_svg = (
                f'<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w}" height="{svg_h}">'
                "<script>alert(1)</script>"
                f'<rect x="2" y="3" width="{svg_w}" height="{svg_h}"/>'
                "</svg>"
            )
            clean_svg = (
                f'<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w}" height="{svg_h}">'
                f'<rect x="2" y="3" width="{svg_w}" height="{svg_h}"/></svg>'
            )
            r_svg1 = await client.post(
                "/api/assets/vector",
                json={"kind": "svg", "source_code": dirty_svg},
            )
            assert r_svg1.status_code == 201
            svg1 = r_svg1.json()
            asset_ids.append(svg1["id"])
            assert "<script" not in (svg1["source_code"] or "").lower()

            r_svg2 = await client.post(
                "/api/assets/vector",
                json={"kind": "svg", "source_code": clean_svg},
            )
            assert r_svg2.status_code == 201
            assert r_svg2.json()["id"] == svg1["id"]

            r_tpls = await client.get("/api/assets/tikz/templates")
            assert r_tpls.status_code == 200
            tpls = r_tpls.json()
            assert len(tpls) >= 1 and "source_code" in tpls[0]

            r_unsafe_prev = await client.post(
                "/api/assets/tikz/preview",
                json={"source_code": r"\begin{tikzpicture}\write18{id}\end{tikzpicture}"},
            )
            assert r_unsafe_prev.status_code == 400
            r_unsafe_vec = await client.post(
                "/api/assets/vector",
                json={"kind": "tikz", "source_code": r"\input{/etc/passwd}"},
            )
            assert r_unsafe_vec.status_code == 400

            r_tikz_asset = await client.post(
                "/api/assets/vector",
                json={"kind": "tikz", "source_code": tpls[0]["source_code"]},
            )
            assert r_tikz_asset.status_code == 201
            asset_ids.append(r_tikz_asset.json()["id"])

            if tex_healthy:
                r_prev = await client.post(
                    "/api/assets/tikz/preview",
                    json={
                        "source_code": tpls[0]["source_code"],
                        "font_family": "tex_gyre_termes",
                    },
                )
                assert r_prev.status_code == 200
                prev_data = r_prev.json()
                assert prev_data["success"] is True
                assert prev_data["svg_url"].startswith("/media/")
                r_prev_svg = await cookie_client.get(prev_data["svg_url"])
                assert r_prev_svg.status_code == 200
                assert "<svg" in r_prev_svg.text

            # 3. Question referencing vector asset hydrates metadata & URL
            question_ids = await _create_sample_questions(client, vt_asset["id"])
            r_q1 = await client.get(f"/api/questions/{question_ids[0]}")
            assert r_q1.status_code == 200
            stem_blocks = r_q1.json()["stem_blocks"]
            fig_block = next(b for b in stem_blocks if b.get("type") == "figure_ref")
            assert fig_block["asset_kind"] == "variation_table"
            assert fig_block["spec_json"] is not None
            assert fig_block["rendered_svg_url"] == vt_asset["rendered_svg_url"]

            # 4. Exam CRUD, structure builder, and collection FK delete guard
            r_bps = await client.get("/api/blueprints")
            assert r_bps.status_code == 200
            cv_bp = next(b for b in r_bps.json() if b["code"] == "cv_7991_thpt")

            r_ex1 = await client.post(
                "/api/exams",
                json={
                    "title": "Đề kiểm tra thử HK1",
                    "code": "DE-P2-001",
                    "school_year": "2025-2026",
                    "blueprint_id": cv_bp["id"],
                    "branding_profile_id": bp1["id"],
                },
            )
            assert r_ex1.status_code == 201
            ex1_id = r_ex1.json()["id"]
            exam_ids.append(ex1_id)

            sections_payload = [
                {
                    "order_index": 0,
                    "part_label": "I",
                    "title": "Phần I. Trắc nghiệm nhiều phương án",
                    "question_type": "mcq",
                    "items": [
                        {
                            "question_id": question_ids[0],
                            "order_index": 0,
                            "points_override": 0.25,
                            "lock_position": True,
                        }
                    ],
                },
                {
                    "order_index": 1,
                    "part_label": "II",
                    "title": "Phần II. Đúng sai",
                    "question_type": "true_false",
                    "items": [{"question_id": question_ids[1], "order_index": 0}],
                },
                {
                    "order_index": 2,
                    "part_label": "III",
                    "title": "Phần III. Trả lời ngắn",
                    "question_type": "short_answer",
                    "items": [{"question_id": question_ids[2], "order_index": 0}],
                },
                {
                    "order_index": 3,
                    "part_label": "IV",
                    "title": "Phần IV. Tự luận",
                    "question_type": "essay",
                    "items": [{"question_id": question_ids[3], "order_index": 0}],
                },
            ]
            r_struct = await client.put(
                f"/api/exams/{ex1_id}/structure",
                json={"sections": sections_payload},
            )
            assert r_struct.status_code == 200
            assert len(r_struct.json()["sections"]) == 4

            r_ex2 = await client.post(
                "/api/exams",
                json={
                    "title": "Đề bổ sung số 2",
                    "code": "DE-P2-002",
                    "sections": [
                        {
                            "order_index": 0,
                            "part_label": "I",
                            "title": "Phần I",
                            "question_type": "mcq",
                            "items": [{"question_id": question_ids[0], "order_index": 0}],
                        }
                    ],
                },
            )
            assert r_ex2.status_code == 201
            ex2_id = r_ex2.json()["id"]
            exam_ids.append(ex2_id)

            r_col = await client.post(
                "/api/collections",
                json={
                    "title": "Tuyển tập thử nghiệm",
                    "school_year": "2025-2026",
                    "include_toc": True,
                    "solution_layout": "end_of_book",
                    "branding_profile_id": bp1["id"],
                    "items": [
                        {"exam_id": ex1_id, "order_index": 0},
                        {"exam_id": ex2_id, "order_index": 1},
                    ],
                },
            )
            assert r_col.status_code == 201
            col_id = r_col.json()["id"]
            collection_ids.append(col_id)

            # Deleting exam while referenced by collection -> 409 Conflict
            r_del_ex = await client.delete(f"/api/exams/{ex1_id}")
            assert r_del_ex.status_code == 409

            r_reord = await client.put(
                f"/api/collections/{col_id}/items",
                json={
                    "items": [
                        {"exam_id": ex2_id, "order_index": 0, "display_title_override": "Đề A"},
                        {"exam_id": ex1_id, "order_index": 1, "display_title_override": "Đề B"},
                    ]
                },
            )
            assert r_reord.status_code == 200
            assert [it["exam_id"] for it in r_reord.json()["items"]] == [ex2_id, ex1_id]

            # 5. Exports (CSV BOM, XLSX, TEX ZIP, DOCX + auth/media isolation, PDF)
            r_tc = await client.get("/api/exports/toolchain-status")
            assert r_tc.status_code == 200
            tools = r_tc.json()["tools"]
            assert {"xelatex", "dvisvgm", "pandoc", "rsvg_convert"}.issubset(tools.keys())
            if tex_healthy:
                assert r_tc.json()["healthy"] is True

            async def _run_export(
                target_type: str,
                target_id: str,
                fmt: str,
                options_json: dict[str, Any] | None = None,
            ) -> tuple[dict[str, Any], bytes]:
                r_start = await client.post(
                    "/api/exports",
                    json={
                        "target_type": target_type,
                        "target_id": target_id,
                        "format": fmt,
                        "mode": "full_solution",
                        "options_json": options_json or {},
                    },
                )
                assert r_start.status_code == 202
                started = r_start.json()
                export_ids.append(started["id"])
                job_record_ids.append(started["job_record_id"])

                done = await _wait_for_export(client, started["id"])
                assert done["status"] == "completed", done.get("error_message")

                # Unauthenticated download blocked with 401
                r_unauth_dl = await anon_client.get(f"/api/exports/{started['id']}/download")
                assert r_unauth_dl.status_code == 401
                # Direct /media/{output_file_key} blocked with 404
                r_media_leak = await cookie_client.get(f"/media/{done['output_file_key']}")
                assert r_media_leak.status_code == 404

                # Cookie download & X-Access-Key download both succeed with attachment headers
                r_dl_key = await client.get(f"/api/exports/{started['id']}/download")
                assert r_dl_key.status_code == 200
                r_dl_ck = await cookie_client.get(f"/api/exports/{started['id']}/download")
                assert r_dl_ck.status_code == 200
                assert r_dl_ck.headers.get("x-content-type-options") == "nosniff"
                assert r_dl_ck.headers.get("content-disposition", "").startswith("attachment;")
                return done, r_dl_ck.content

            _, csv_bytes = await _run_export("exam", ex1_id, "csv", {"csv_preset": "general"})
            assert csv_bytes.startswith(b"\xef\xbb\xbf")
            assert "2,5" in csv_bytes.decode("utf-8-sig")

            _, xlsx_bytes = await _run_export("exam", ex1_id, "xlsx", {"csv_preset": "general"})
            wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
            assert "Tổng hợp" in wb.sheetnames
            assert len(wb.sheetnames) >= 2

            _, zip_bytes = await _run_export("exam", ex1_id, "tex_zip")
            with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
                tex_names = [n for n in zf.namelist() if n.endswith(".tex")]
                assert tex_names
                tex_src = zf.read(tex_names[0]).decode("utf-8")
                assert r"\usepackage{fontspec}" in tex_src
                assert "vietnam" not in tex_src

            _, docx_bytes = await _run_export("exam", ex1_id, "docx")
            with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
                doc_root = etree.fromstring(zf.read("word/document.xml"))
                assert len(doc_root.findall(f".//{M}oMath")) >= 1
                if tex_healthy:
                    assert any(
                        n.startswith("word/media/") and n.endswith(".png") for n in zf.namelist()
                    )

            # Collection TEX ZIP verification & filtered export list check
            await _run_export("collection", col_id, "tex_zip")
            r_exp_list = await client.get(
                "/api/exports",
                params={"target_type": "exam", "target_id": ex1_id, "status": "completed"},
            )
            assert r_exp_list.status_code == 200
            assert len(r_exp_list.json()) >= 4

            if tex_healthy:
                pdf_job, pdf_bytes = await _run_export("exam", ex1_id, "pdf")
                assert pdf_bytes.startswith(b"%PDF-")
                r_log = await client.get(f"/api/exports/{pdf_job['id']}/log")
                assert r_log.status_code == 200
                assert r_log.json()["status"] == "completed"
                assert r_log.json()["log_text"]
    finally:
        await _cleanup_db(
            engine,
            export_ids=export_ids,
            collection_ids=collection_ids,
            exam_ids=exam_ids,
            job_record_ids=job_record_ids,
            question_ids=question_ids,
            branding_ids=branding_ids,
            asset_ids=asset_ids,
        )


async def test_phase2_from_import_creates_exams_and_collection(tmp_path: Path) -> None:
    app, engine = await _make_pg_app(tmp_path)
    import_ids: list[str] = []
    job_record_ids: list[str] = []
    question_ids: list[str] = []
    exam_ids: list[str] = []
    collection_ids: list[str] = []
    export_ids: list[str] = []

    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            docx_bytes = _build_two_exam_clean_docx()
            r_imp = await client.post(
                "/api/imports/docx",
                files={
                    "exam_file": (
                        "bo_de_2.docx",
                        docx_bytes,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
                data={"mode": "combined", "validation_profile_code": "cv_7991_thpt"},
            )
            assert r_imp.status_code == 202
            imp = r_imp.json()
            imp_id = imp["id"]
            import_ids.append(imp_id)
            job_record_ids.append(imp["job_record_id"])

            done_job = await _wait_for_job(client, imp["job_record_id"])
            assert done_job["status"] == "completed", done_job.get("error_message")

            r_detail = await client.get(f"/api/imports/{imp_id}")
            assert r_detail.status_code == 200
            assert r_detail.json()["total_items"] == 3
            assert r_detail.json()["warning_items"] == 0

            r_app = await client.post(f"/api/imports/{imp_id}/approve-clean")
            assert r_app.status_code == 200
            app_data = r_app.json()
            assert app_data["approved_count"] == 3
            assert app_data["skipped_count"] == 0
            question_ids.extend(app_data["created_question_ids"])

            r_from = await client.post(
                f"/api/exams/from-import/{imp_id}",
                json={
                    "blueprint_code": "cv_7991_thpt",
                    "title_prefix": "Đề ôn tập",
                    "school_year": "2025-2026",
                    "create_collection": True,
                    "collection_title": "Tuyển tập Import Phase 2",
                },
            )
            assert r_from.status_code == 201
            created = r_from.json()
            assert len(created["exams"]) == 2
            assert created["collection_id"] is not None
            col_id = created["collection_id"]
            collection_ids.append(col_id)
            exam_ids.extend(ex["id"] for ex in created["exams"])

            r_col = await client.get(f"/api/collections/{col_id}")
            assert r_col.status_code == 200
            assert [it["exam_id"] for it in r_col.json()["items"]] == exam_ids

            r_ex1 = await client.get(f"/api/exams/{exam_ids[0]}")
            assert r_ex1.status_code == 200
            assert [sec["part_label"] for sec in r_ex1.json()["sections"]] == ["I", "III"]

            # Export imported collection to CSV
            r_exp = await client.post(
                "/api/exports",
                json={
                    "target_type": "collection",
                    "target_id": col_id,
                    "format": "csv",
                    "mode": "answer_key",
                },
            )
            assert r_exp.status_code == 202
            exp_id = r_exp.json()["id"]
            export_ids.append(exp_id)
            job_record_ids.append(r_exp.json()["job_record_id"])
            done_exp = await _wait_for_export(client, exp_id)
            assert done_exp["status"] == "completed"
            r_dl = await client.get(f"/api/exports/{exp_id}/download")
            assert r_dl.status_code == 200
            assert r_dl.content.startswith(b"\xef\xbb\xbf")
    finally:
        await _cleanup_db(
            engine,
            export_ids=export_ids,
            collection_ids=collection_ids,
            exam_ids=exam_ids,
            import_ids=import_ids,
            job_record_ids=job_record_ids,
            question_ids=question_ids,
            restore_default_branding=False,
        )


@pytest.mark.tex
async def test_phase2_live_tex_preview_error_and_collection_pdf(tmp_path: Path) -> None:
    tex_mode, tex_container, tex_temp_dir, tex_healthy = await _resolve_tex_settings()
    if not tex_healthy:
        pytest.skip("qbank-dev-tex toolchain not reachable")

    app, engine = await _make_pg_app(
        tmp_path,
        tex_execution_mode=tex_mode,
        tex_docker_container=tex_container,
        tex_temp_dir=tex_temp_dir,
    )
    question_ids: list[str] = []
    exam_ids: list[str] = []
    collection_ids: list[str] = []
    export_ids: list[str] = []
    job_record_ids: list[str] = []

    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            r_bad_tikz = await client.post(
                "/api/assets/tikz/preview",
                json={
                    "source_code": r"\begin{tikzpicture}\badtikzcmd\end{tikzpicture}",
                    "font_family": "tex_gyre_termes",
                },
            )
            assert r_bad_tikz.status_code == 200
            assert r_bad_tikz.json()["success"] is False
            assert r_bad_tikz.json()["log_text"]

            r_q = await client.post(
                "/api/questions",
                json={
                    "question_type": "short_answer",
                    "cognitive_level": "nb",
                    "status": "approved",
                    "stem_blocks": [{"type": "rich_text", "text": r"Tính $2 + 3$."}],
                    "payload_json": {"answer_display": "5", "accepted_values": ["5"]},
                    "solution_blocks": [{"type": "rich_text", "text": r"Bằng $5$."}],
                },
            )
            assert r_q.status_code == 201
            qid = r_q.json()["id"]
            question_ids.append(qid)

            r_ex = await client.post(
                "/api/exams",
                json={
                    "title": "Đề PDF TeX Live",
                    "code": "PDF-01",
                    "sections": [
                        {
                            "order_index": 0,
                            "part_label": "III",
                            "title": "Phần III. Trả lời ngắn",
                            "question_type": "short_answer",
                            "items": [{"question_id": qid, "order_index": 0}],
                        }
                    ],
                },
            )
            assert r_ex.status_code == 201
            ex_id = r_ex.json()["id"]
            exam_ids.append(ex_id)

            r_col = await client.post(
                "/api/collections",
                json={
                    "title": "Tuyển tập PDF TeX",
                    "include_toc": True,
                    "solution_layout": "interleaved",
                    "items": [{"exam_id": ex_id, "order_index": 0}],
                },
            )
            assert r_col.status_code == 201
            col_id = r_col.json()["id"]
            collection_ids.append(col_id)

            r_exp = await client.post(
                "/api/exports",
                json={
                    "target_type": "collection",
                    "target_id": col_id,
                    "format": "pdf",
                    "mode": "full_solution",
                },
            )
            assert r_exp.status_code == 202
            exp_id = r_exp.json()["id"]
            export_ids.append(exp_id)
            job_record_ids.append(r_exp.json()["job_record_id"])
            done = await _wait_for_export(client, exp_id, timeout_sec=30.0)
            assert done["status"] == "completed", done.get("error_message")

            r_dl = await client.get(f"/api/exports/{exp_id}/download")
            assert r_dl.status_code == 200
            assert r_dl.content.startswith(b"%PDF-")
    finally:
        await _cleanup_db(
            engine,
            export_ids=export_ids,
            collection_ids=collection_ids,
            exam_ids=exam_ids,
            job_record_ids=job_record_ids,
            question_ids=question_ids,
            restore_default_branding=False,
        )

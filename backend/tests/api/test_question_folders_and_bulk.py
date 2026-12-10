"""PostgreSQL 16 integration tests for question folders, subtree filtering, and bulk actions."""

from __future__ import annotations

import os
import uuid
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.storage import LocalVolumeStorage
from app.main import create_app


async def _make_pg_client(tmp_path: Path):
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
        media_serve_mode="direct",
        app_access_key="",
    )
    storage = LocalVolumeStorage(settings.media_root)
    app = create_app(settings=settings, sessionmaker=sm, storage=storage)
    return app, engine


async def _create_short_q(
    client: httpx.AsyncClient,
    *,
    stem: str,
    ans: str,
    tax_ids: list[str],
    status_val: str = "draft",
    code: str | None = None,
) -> str:
    resp = await client.post(
        "/api/questions",
        json={
            "code": code,
            "question_type": "short_answer",
            "cognitive_level": "th",
            "status": status_val,
            "stem_blocks": [{"type": "rich_text", "text": stem}],
            "payload_json": {"answer_display": ans, "accepted_values": [ans]},
            "solution_blocks": [],
            "taxonomy_node_ids": tax_ids,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def test_question_folders_counts_filters_bulk_and_direct_commit(tmp_path):
    app, engine = await _make_pg_client(tmp_path)
    created_tax_ids: list[str] = []
    created_q_ids: list[str] = []
    created_exam_ids: list[str] = []
    created_import_ids: list[str] = []

    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            r_stats0 = await client.get("/api/taxonomy/stats")
            assert r_stats0.status_code == 200
            stats0 = r_stats0.json()

            # 1. Create parent & 2 child folders
            r_parent = await client.post(
                "/api/taxonomy",
                json={"name": f"Folder Root {uuid.uuid4().hex[:6]}", "level_kind": "chapter"},
            )
            assert r_parent.status_code == 201
            parent_id = r_parent.json()["id"]
            created_tax_ids.append(parent_id)

            r_c1 = await client.post(
                "/api/taxonomy",
                json={"parent_id": parent_id, "name": "Con A", "level_kind": "topic"},
            )
            assert r_c1.status_code == 201
            c1_id = r_c1.json()["id"]

            r_c2 = await client.post(
                "/api/taxonomy",
                json={"parent_id": parent_id, "name": "Con B", "level_kind": "topic"},
            )
            assert r_c2.status_code == 201
            c2_id = r_c2.json()["id"]

            # 2. Create questions:
            # - q_parent in parent_id
            # - q_shared in BOTH c1_id and c2_id (should count once in parent total_question_count!)
            # - q_archived in c1_id with status=archived (should NOT count in folder active count)
            # - q_unassigned in no folder
            q_parent = await _create_short_q(
                client, stem="Folder parent question", ans="1", tax_ids=[parent_id]
            )
            q_shared = await _create_short_q(
                client, stem="Folder shared child question", ans="2", tax_ids=[c1_id, c2_id]
            )
            q_archived = await _create_short_q(
                client,
                stem="Folder archived child question",
                ans="3",
                tax_ids=[c1_id],
                status_val="archived",
            )
            q_unassigned = await _create_short_q(
                client, stem="Folder unassigned question", ans="4", tax_ids=[]
            )
            created_q_ids.extend([q_parent, q_shared, q_archived, q_unassigned])

            # Verify folder counts in /api/taxonomy/tree
            r_tree = await client.get("/api/taxonomy/tree")
            assert r_tree.status_code == 200
            parent_node = next(n for n in r_tree.json() if n["id"] == parent_id)
            assert parent_node["direct_question_count"] == 1
            assert parent_node["total_question_count"] == 2  # q_parent + q_shared (deduped)
            c1_node = next(ch for ch in parent_node["children"] if ch["id"] == c1_id)
            assert c1_node["direct_question_count"] == 1
            assert c1_node["total_question_count"] == 1

            # Verify /api/taxonomy/stats deltas
            r_stats1 = await client.get("/api/taxonomy/stats")
            assert r_stats1.status_code == 200
            stats1 = r_stats1.json()
            assert stats1["total_questions"] == stats0["total_questions"] + 3
            assert stats1["unassigned_questions"] == stats0["unassigned_questions"] + 1
            assert stats1["archived_questions"] == stats0["archived_questions"] + 1

            # 3. Verify GET /api/questions folder filters
            r_sub_true = await client.get(
                f"/api/questions?taxonomy_node_id={parent_id}&include_subfolders=true&page_size=100"
            )
            assert r_sub_true.status_code == 200
            sub_true_ids = {it["id"] for it in r_sub_true.json()["items"]}
            assert sub_true_ids == {q_parent, q_shared}

            r_sub_false = await client.get(
                f"/api/questions?taxonomy_node_id={parent_id}&include_subfolders=false&page_size=100"
            )
            assert r_sub_false.status_code == 200
            sub_false_ids = {it["id"] for it in r_sub_false.json()["items"]}
            assert sub_false_ids == {q_parent}

            r_un = await client.get("/api/questions?unassigned=true&page_size=100")
            assert r_un.status_code == 200
            assert q_unassigned in {it["id"] for it in r_un.json()["items"]}

            # 4. Verify direct-commit into a folder places questions directly in c2_id
            r_commit = await client.post(
                "/api/imports/direct-commit",
                json={
                    "filename": "folder_import.md",
                    "mode": "unified_markdown",
                    "items": [
                        {
                            "item_index": 0,
                            "exam_index": 1,
                            "part_label": "III",
                            "question_number": 1,
                            "question_type": "short_answer",
                            "cognitive_level": "th",
                            "stem_blocks": [{"type": "rich_text", "text": "Imported to c2"}],
                            "payload_json": {"answer_display": "10", "accepted_values": ["10"]},
                            "solution_blocks": [],
                            "taxonomy_node_ids": [c2_id],
                            "tag_names": [],
                        }
                    ],
                },
            )
            assert r_commit.status_code == 201, r_commit.text
            commit_data = r_commit.json()
            created_import_ids.append(commit_data["import_job_id"])
            q_imported = commit_data["question_ids"][0]
            created_q_ids.append(q_imported)

            r_c2_list = await client.get(f"/api/questions?taxonomy_node_id={c2_id}&page_size=100")
            assert r_c2_list.status_code == 200
            assert q_imported in {it["id"] for it in r_c2_list.json()["items"]}

            # 5. Bulk actions: set_status (publish & archive), move_to_folder
            r_pub = await client.post(
                "/api/questions/bulk",
                json={
                    "question_ids": [q_parent, q_imported],
                    "action": "set_status",
                    "status": "approved",
                },
            )
            assert r_pub.status_code == 200
            assert r_pub.json()["affected_count"] == 2
            assert (await client.get(f"/api/questions/{q_parent}")).json()["status"] == "approved"

            r_move = await client.post(
                "/api/questions/bulk",
                json={
                    "question_ids": [q_unassigned],
                    "action": "move_to_folder",
                    "folder_id": c1_id,
                },
            )
            assert r_move.status_code == 200
            assert (await client.get(f"/api/questions/{q_unassigned}")).json()[
                "taxonomy_node_ids"
            ] == [c1_id]

            # 6. Safe hard delete guard when a question is used in an Exam
            r_exam = await client.post(
                "/api/exams",
                json={
                    "title": "Đề test khóa xóa",
                    "sections": [
                        {
                            "part_label": "III",
                            "title": "Trả lời ngắn",
                            "question_type": "short_answer",
                            "items": [{"question_id": q_parent, "order_index": 0}],
                        }
                    ],
                },
            )
            assert r_exam.status_code == 201, r_exam.text
            exam_id = r_exam.json()["id"]
            created_exam_ids.append(exam_id)

            # Single hard delete should return 409 Conflict with Vietnamese reason
            r_del_conflict = await client.delete(f"/api/questions/{q_parent}?hard=true")
            assert r_del_conflict.status_code == 409
            assert "đề thi" in r_del_conflict.json()["detail"].lower()

            # Bulk hard delete on [q_parent (in exam), q_unassigned (free)]
            r_bulk_del = await client.post(
                "/api/questions/bulk",
                json={
                    "question_ids": [q_parent, q_unassigned],
                    "action": "delete",
                    "hard": True,
                },
            )
            assert r_bulk_del.status_code == 200
            bulk_del_data = r_bulk_del.json()
            assert bulk_del_data["affected_count"] == 1
            assert bulk_del_data["skipped_ids"] == [q_parent]
            assert len(bulk_del_data["skipped_reasons"]) == 1

            created_q_ids.remove(q_unassigned)
            assert (await client.get(f"/api/questions/{q_unassigned}")).status_code == 404
            assert (await client.get(f"/api/questions/{q_parent}")).status_code == 200
    finally:
        async with engine.begin() as conn:
            for eid in created_exam_ids:
                await conn.execute(text("DELETE FROM exams WHERE id = :id"), {"id": eid})
            for imp_id in created_import_ids:
                await conn.execute(
                    text(
                        "DELETE FROM job_records WHERE id IN "
                        "(SELECT job_record_id FROM import_jobs WHERE id = :id)"
                    ),
                    {"id": imp_id},
                )
                await conn.execute(text("DELETE FROM import_jobs WHERE id = :id"), {"id": imp_id})
            for qid in created_q_ids:
                await conn.execute(text("DELETE FROM questions WHERE id = :id"), {"id": qid})
            for tid in created_tax_ids:
                await conn.execute(text("DELETE FROM taxonomy_nodes WHERE id = :id"), {"id": tid})
        await engine.dispose()

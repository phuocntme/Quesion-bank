"""Phase 3 tests: offline dedup, blueprint CRUD, generator, swap, shuffle & bundle ZIP."""

from __future__ import annotations

import asyncio
import csv
import io
import os
import uuid
import zipfile
from pathlib import Path

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import DEFAULT_OWNER_ID, Settings
from app.core.exceptions import BadRequestError, ConflictError
from app.core.storage import LocalVolumeStorage
from app.models.blueprint import ExamBlueprint
from app.models.exam import Exam, ExamItem
from app.models.export_job import ExportJob
from app.models.job_record import JobRecord
from app.models.question import Question, QuestionTaxonomy
from app.models.taxonomy import TaxonomyNode
from app.schemas.blueprints import ExamBlueprintCreate, ExamBlueprintUpdate
from app.schemas.exams import (
    ExamCreate,
    ExamGenerateRequest,
    ExamItemSwapRequest,
    ExamVariantsGenerateRequest,
    MatrixSlotIn,
)
from app.schemas.exports import ExportCreate
from app.services.blueprints.service import create_blueprint, delete_blueprint, update_blueprint
from app.services.dedup.service import (
    check_exam_duplicates,
    compute_similarity,
    find_duplicates_for_text,
)
from app.services.exams.generator import generate_exam_from_matrix, swap_exam_item
from app.services.exams.service import create_exam as create_exam_svc
from app.services.exams.service import get_exam as get_exam_svc
from app.services.exams.shuffler import build_variant_permutation, generate_exam_variants
from app.services.exports.service import start_export


def test_offline_near_duplicate_catches_sample_airplane_problem() -> None:
    """SPEC Mục 7 acceptance: detect Đề 1 P.III C4 <-> Đề 2 P.IV C3 changed numbers (3/4 ratio)."""
    q1 = (
        "Một chiếc máy bay bay lên với vận tốc $v = 600\\text{ km/h}$ từ vị trí $A$ "
        "sau $30$ phút đạt độ cao $6\\text{ km}$ và tọa độ $(400; 300; 6)$."
    )
    q2 = (
        "Một chiếc máy bay bay lên với vận tốc $v = 600\\text{ km/h}$ từ vị trí $A$ "
        "sau $40$ phút đạt độ cao $6\\text{ km}$ và tọa độ $(400; 300; 6)$."
    )
    score, kind = compute_similarity(q1, q2)
    assert score >= 0.90
    assert kind == "near_duplicate"

    unrelated = "Cho hàm số $y = \\frac{2x + 1}{x - 1}$ có đồ thị $(C)$. Tìm tiệm cận ngang."
    low_score, _ = compute_similarity(q1, unrelated)
    assert low_score < 0.35


async def _get_pg_sm() -> tuple[object, async_sessionmaker[AsyncSession]]:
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
    return engine, sm


async def test_phase3_blueprint_generator_shuffler_and_bundle_zip(tmp_path: Path) -> None:
    engine, sm = await _get_pg_sm()
    created_q_ids: list[uuid.UUID] = []
    created_tax_ids: list[uuid.UUID] = []
    created_bp_ids: list[uuid.UUID] = []
    created_exam_ids: list[uuid.UUID] = []
    created_export_ids: list[uuid.UUID] = []
    created_job_ids: list[uuid.UUID] = []

    try:
        async with sm() as db:
            # 1) Blueprint CRUD + system protection
            sys_bp = (
                await db.execute(select(ExamBlueprint).where(ExamBlueprint.code == "cv_7991_thpt"))
            ).scalar_one()
            with pytest.raises(ConflictError):
                await delete_blueprint(db, sys_bp.id)

            bp = await create_blueprint(
                db,
                ExamBlueprintCreate(
                    code=f"custom_p3_{uuid.uuid4().hex[:6]}",
                    name="Ma trận thử nghiệm Phase 3",
                    duration_minutes=45,
                    total_points=5.0,
                    sections_json=[
                        {
                            "part": "I",
                            "title": "Trắc nghiệm",
                            "question_type": "mcq",
                            "count": 2,
                            "total_points": 0.5,
                        }
                    ],
                ),
            )
            created_bp_ids.append(bp.id)
            bp = await update_blueprint(db, bp.id, ExamBlueprintUpdate(name="Ma trận P3 Đã Sửa"))
            assert bp.name == "Ma trận P3 Đã Sửa"

            # 2) Taxonomy tree + sample questions (MCQ + TF locked + Short Answer + duplicate)
            root_tax = TaxonomyNode(id=uuid.uuid4(), name="Oxyz Phase 3", level_kind="chapter")
            child_tax = TaxonomyNode(
                id=uuid.uuid4(),
                parent_id=root_tax.id,
                name="Đường thẳng Oxyz",
                level_kind="topic",
            )
            db.add_all([root_tax, child_tax])
            created_tax_ids.extend([root_tax.id, child_tax.id])
            await db.flush()

            q_mcq1 = Question(
                id=uuid.uuid4(),
                code=f"P3-MCQ1-{uuid.uuid4().hex[:4]}",
                question_type="mcq",
                cognitive_level="nb",
                status="approved",
                stem_blocks=[
                    {
                        "type": "rich_text",
                        "text": "Đường tiệm cận ngang của $y=\\frac{2x+1}{x-3}$ là",
                    }
                ],
                payload_json={
                    "options": [
                        {
                            "key": "A",
                            "blocks": [{"type": "rich_text", "text": "$y=2$"}],
                            "is_correct": True,
                            "lock_position": False,
                        },
                        {
                            "key": "B",
                            "blocks": [{"type": "rich_text", "text": "$y=3$"}],
                            "is_correct": False,
                            "lock_position": False,
                        },
                        {
                            "key": "C",
                            "blocks": [{"type": "rich_text", "text": "$y=1$"}],
                            "is_correct": False,
                            "lock_position": False,
                        },
                        {
                            "key": "D",
                            "blocks": [{"type": "rich_text", "text": "Cả A và B đều sai"}],
                            "is_correct": False,
                            "lock_position": True,
                        },
                    ]
                },
                solution_blocks=[{"type": "rich_text", "text": "Chọn A."}],
                owner_id=DEFAULT_OWNER_ID,
                search_text="Đường tiệm cận ngang của y = (2x+1)/(x-3) là",
            )
            q_mcq2 = Question(
                id=uuid.uuid4(),
                code=f"P3-MCQ2-{uuid.uuid4().hex[:4]}",
                question_type="mcq",
                cognitive_level="th",
                status="approved",
                stem_blocks=[
                    {
                        "type": "rich_text",
                        "text": "Một máy bay sau 30 phút đạt tọa độ $(400; 300; 6)$.",
                    }
                ],
                payload_json={
                    "options": [
                        {
                            "key": "A",
                            "blocks": [{"type": "rich_text", "text": "$500$"}],
                            "is_correct": False,
                            "lock_position": False,
                        },
                        {
                            "key": "B",
                            "blocks": [{"type": "rich_text", "text": "$704$"}],
                            "is_correct": True,
                            "lock_position": False,
                        },
                        {
                            "key": "C",
                            "blocks": [{"type": "rich_text", "text": "$750$"}],
                            "is_correct": False,
                            "lock_position": False,
                        },
                        {
                            "key": "D",
                            "blocks": [{"type": "rich_text", "text": "$800$"}],
                            "is_correct": False,
                            "lock_position": False,
                        },
                    ]
                },
                solution_blocks=[{"type": "rich_text", "text": "Chọn B."}],
                owner_id=DEFAULT_OWNER_ID,
                search_text="Một máy bay sau 30 phút đạt tọa độ (400; 300; 6).",
            )
            q_mcq_swap = Question(
                id=uuid.uuid4(),
                code=f"P3-MCQ3-{uuid.uuid4().hex[:4]}",
                question_type="mcq",
                cognitive_level="th",
                status="approved",
                stem_blocks=[
                    {
                        "type": "rich_text",
                        "text": "Tâm đối xứng của hàm phân thức bậc nhất trên bậc nhất",
                    }
                ],
                payload_json={
                    "options": [
                        {
                            "key": "A",
                            "blocks": [{"type": "rich_text", "text": "$I(1;2)$"}],
                            "is_correct": True,
                            "lock_position": False,
                        },
                        {
                            "key": "B",
                            "blocks": [{"type": "rich_text", "text": "$I(2;1)$"}],
                            "is_correct": False,
                            "lock_position": False,
                        },
                        {
                            "key": "C",
                            "blocks": [{"type": "rich_text", "text": "$I(0;0)$"}],
                            "is_correct": False,
                            "lock_position": False,
                        },
                        {
                            "key": "D",
                            "blocks": [{"type": "rich_text", "text": "$I(-1;2)$"}],
                            "is_correct": False,
                            "lock_position": False,
                        },
                    ]
                },
                solution_blocks=[{"type": "rich_text", "text": "Chọn A."}],
                owner_id=DEFAULT_OWNER_ID,
                search_text="Tâm đối xứng của hàm phân thức bậc nhất trên bậc nhất",
            )
            q_tf = Question(
                id=uuid.uuid4(),
                code=f"P3-TF1-{uuid.uuid4().hex[:4]}",
                question_type="true_false",
                cognitive_level="th",
                status="approved",
                shuffle_options_locked=True,
                stem_blocks=[{"type": "rich_text", "text": "Cho hàm số $y = x^3 - 3x + 2$."}],
                payload_json={
                    "statements": [
                        {
                            "key": "a",
                            "blocks": [{"type": "rich_text", "text": "Ý a"}],
                            "is_true": True,
                            "lock_position": False,
                        },
                        {
                            "key": "b",
                            "blocks": [{"type": "rich_text", "text": "Ý b"}],
                            "is_true": False,
                            "lock_position": False,
                        },
                        {
                            "key": "c",
                            "blocks": [{"type": "rich_text", "text": "Ý c"}],
                            "is_true": True,
                            "lock_position": False,
                        },
                        {
                            "key": "d",
                            "blocks": [{"type": "rich_text", "text": "Ý d"}],
                            "is_true": False,
                            "lock_position": False,
                        },
                    ]
                },
                solution_blocks=[],
                owner_id=DEFAULT_OWNER_ID,
                search_text="Cho hàm số y = x^3 - 3x + 2.",
            )
            q_sa = Question(
                id=uuid.uuid4(),
                code=f"P3-SA1-{uuid.uuid4().hex[:4]}",
                question_type="short_answer",
                cognitive_level="vd",
                status="approved",
                stem_blocks=[
                    {
                        "type": "rich_text",
                        "text": "Tính phương sai ghép nhóm làm tròn đến hàng phần mười.",
                    }
                ],
                payload_json={"answer_display": "12,5", "accepted_values": ["12,5"]},
                solution_blocks=[],
                owner_id=DEFAULT_OWNER_ID,
                search_text="Tính phương sai ghép nhóm làm tròn đến hàng phần mười.",
            )
            db.add_all([q_mcq1, q_mcq2, q_mcq_swap, q_tf, q_sa])
            created_q_ids.extend([q_mcq1.id, q_mcq2.id, q_mcq_swap.id, q_tf.id, q_sa.id])
            await db.flush()
            for qx in (q_mcq1, q_mcq2, q_mcq_swap, q_tf, q_sa):
                db.add(QuestionTaxonomy(question_id=qx.id, taxonomy_node_id=child_tax.id))
            await db.commit()

            # Check DB offline duplicate query finds q_mcq2 with changed minutes (40 vs 30)
            dups = await find_duplicates_for_text(
                db,
                "Một máy bay sau 40 phút đạt tọa độ (400; 300; 6).",
                question_type="mcq",
                threshold=0.70,
            )
            assert any(d.question_id == q_mcq2.id for d in dups)

            # 3) Matrix auto-generator (testing taxonomy subtree inheritance + deficit detection)
            gen = await generate_exam_from_matrix(
                db,
                ExamGenerateRequest(
                    title="Đề thi thử Phase 3",
                    code="P3-001",
                    blueprint_id=bp.id,
                    seed=777,
                    slots=[
                        MatrixSlotIn(
                            part_label="I",
                            question_type="mcq",
                            taxonomy_node_ids=[root_tax.id],
                            count=2,
                            points_each=0.25,
                        ),
                        MatrixSlotIn(
                            part_label="II",
                            question_type="true_false",
                            taxonomy_node_ids=[root_tax.id],
                            count=2,  # Only 1 TF exists -> expect missing=1 deficit!
                            points_each=1.0,
                        ),
                        MatrixSlotIn(
                            part_label="III",
                            question_type="short_answer",
                            taxonomy_node_ids=[root_tax.id],
                            count=1,
                            points_each=0.5,
                        ),
                    ],
                ),
            )
            exam = gen.exam
            created_exam_ids.append(exam.id)
            assert len(gen.deficits) == 1
            assert gen.deficits[0].question_type == "true_false"
            assert gen.deficits[0].missing == 1

            # 4) 1-click question swap in Section I
            first_mcq_item = exam.sections[0].items[0]
            old_qid = first_mcq_item.question_id
            swapped = await swap_exam_item(
                db, exam.id, first_mcq_item.id, ExamItemSwapRequest(seed=99)
            )
            assert swapped.sections[0].items[0].question_id != old_qid

            # Verify no near-duplicates inside exam
            exam_dups = await check_exam_duplicates(db, exam.id)
            assert exam_dups == []

            # Lock position of Section I item 0 and generate 4 variants (101..104)
            ex_item_orm = await db.get(ExamItem, first_mcq_item.id)
            assert ex_item_orm is not None
            ex_item_orm.lock_position = True
            await db.commit()
            swapped = await get_exam_svc(db, exam.id)

            variants = await generate_exam_variants(
                db,
                exam.id,
                ExamVariantsGenerateRequest(
                    variant_codes=["101", "102", "103", "104"],
                    base_seed=2026,
                    shuffle_questions=True,
                    shuffle_options=True,
                ),
            )
            assert [v.variant_code for v in variants] == ["101", "102", "103", "104"]

            # Seed reproducibility + lock_position + option D lock + TF shuffle_options_locked check
            locked_orig_qid = str(swapped.sections[0].items[0].question_id)
            used_q_ids = {it.question_id for sec in swapped.sections for it in sec.items}
            q_map = {
                q.id: q
                for q in (await db.execute(select(Question).where(Question.id.in_(used_q_ids))))
                .scalars()
                .all()
            }
            for v in variants:
                # Re-running permutation with exact seed must match 100%
                perm_again, ak_again = build_variant_permutation(
                    swapped,
                    q_map,
                    seed=v.seed,
                    shuffle_questions=True,
                    shuffle_options=True,
                )
                assert v.permutation_json == perm_again
                assert v.answer_key_json == ak_again
                sec1_items = v.permutation_json["sections"][0]["items"]
                assert sec1_items[0]["question_id"] == locked_orig_qid
                # Check TF statements preserved a,b,c,d because shuffle_options_locked=True
                tf_entry = v.permutation_json["sections"][1]["items"][0]
                assert tf_entry["statement_order"] == [0, 1, 2, 3]
                # Check MCQ option 'D' stayed locked at index 3 whenever q_mcq1 is present
                for item_ent in sec1_items:
                    if item_ent["question_id"] == str(q_mcq1.id):
                        assert item_ent["option_order"][3] == 3
                        assert item_ent["option_key_map"]["D"] == "D"

            # 5) Bundle ZIP export containing DOCX + TEX + XLSX + CSV across all 4 variants
            storage = LocalVolumeStorage(str(tmp_path / "media"))
            cfg = Settings(
                media_root=str(tmp_path / "media"),
                task_execution_mode="inline",
                media_serve_mode="direct",
            )
            exp = await start_export(
                db,
                storage,
                cfg,
                sm,
                ExportCreate(
                    target_type="exam_variants_bundle",
                    target_id=exam.id,
                    format="bundle_zip",
                    mode="answer_key",
                    options_json={"bundle_formats": ["docx", "tex_zip", "xlsx", "csv"]},
                ),
            )
            created_export_ids.append(exp.id)
            created_job_ids.append(exp.job_record_id)
            refreshed_exp: ExportJob | None = None
            for _ in range(80):
                await asyncio.sleep(0.1)
                async with sm() as poll_db:
                    refreshed_exp = await poll_db.get(ExportJob, exp.id)
                    if refreshed_exp is not None and refreshed_exp.status in (
                        "completed",
                        "failed",
                    ):
                        break

            assert refreshed_exp is not None
            assert refreshed_exp.status == "completed", refreshed_exp.error_message
            assert refreshed_exp.output_file_key is not None
            zip_bytes = storage.get_bytes(refreshed_exp.output_file_key)
            with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
                names = set(zf.namelist())
                assert "bang_dap_an_tat_ca_ma_de.csv" in names
                assert "bang_dap_an_tat_ca_ma_de.xlsx" in names
                for code in ("101", "102", "103", "104"):
                    assert f"de_{code}_answer_key.docx" in names
                    assert f"de_{code}_answer_key_tex.zip" in names

                # Verify CSV answer key matches variant 101 answer_key_json 100%
                csv_text = zf.read("bang_dap_an_tat_ca_ma_de.csv").decode("utf-8-sig")
                rows = list(csv.DictReader(io.StringIO(csv_text)))
                v101 = next(v for v in variants if v.variant_code == "101")
                v101_csv_p1 = {
                    r["Câu"]: r["Đáp án"] for r in rows if r["Mã đề"] == "101" and r["Phần"] == "I"
                }
                assert v101_csv_p1 == v101.answer_key_json["by_part"]["I"]
    finally:
        async with sm() as db:
            for eid in created_export_ids:
                eo = await db.get(ExportJob, eid)
                if eo:
                    await db.delete(eo)
            for jid in created_job_ids:
                jo = await db.get(JobRecord, jid)
                if jo:
                    await db.delete(jo)
            for xid in created_exam_ids:
                xo = await db.get(Exam, xid)
                if xo:
                    await db.delete(xo)
            for bid in created_bp_ids:
                bo = await db.get(ExamBlueprint, bid)
                if bo:
                    await db.delete(bo)
            for qid in created_q_ids:
                qo = await db.get(Question, qid)
                if qo:
                    await db.delete(qo)
            for tid in created_tax_ids:
                to = await db.get(TaxonomyNode, tid)
                if to:
                    await db.delete(to)
            await db.commit()
        await engine.dispose()


async def test_empty_exam_safeguards_and_blueprint_section_init(tmp_path: Path) -> None:
    engine, sm = await _get_pg_sm()
    created_exam_ids: list[uuid.UUID] = []
    created_tax_ids: list[uuid.UUID] = []

    try:
        async with sm() as db:
            sys_bp = (
                await db.execute(select(ExamBlueprint).where(ExamBlueprint.code == "cv_7991_thpt"))
            ).scalar_one()

            # 1) create_exam with blueprint_id and empty sections initializes blueprint skeleton
            blank_exam = await create_exam_svc(
                db,
                ExamCreate(
                    title="Đề tạo từ blueprint không câu hỏi",
                    blueprint_id=sys_bp.id,
                    duration_minutes=sys_bp.duration_minutes,
                    total_points=sys_bp.total_points,
                ),
            )
            created_exam_ids.append(blank_exam.id)
            assert [s.part_label for s in blank_exam.sections] == ["I", "II", "III", "IV"]
            assert all(len(s.items) == 0 for s in blank_exam.sections)

            # 2) generate_exam_variants & start_export must reject 0-question exams cleanly
            with pytest.raises(BadRequestError):
                await generate_exam_variants(
                    db,
                    blank_exam.id,
                    ExamVariantsGenerateRequest(variant_codes=["101"]),
                )

            storage = LocalVolumeStorage(str(tmp_path / "media"))
            cfg = Settings(
                media_root=str(tmp_path / "media"),
                task_execution_mode="inline",
                media_serve_mode="direct",
            )
            with pytest.raises(BadRequestError):
                await start_export(
                    db,
                    storage,
                    cfg,
                    sm,
                    ExportCreate(
                        target_type="exam",
                        target_id=blank_exam.id,
                        format="pdf",
                        mode="exam_only",
                    ),
                )

            # 3) generate_exam_from_matrix rejects 0 matches instead of creating empty exam
            empty_tax = TaxonomyNode(
                id=uuid.uuid4(),
                name=f"Thư mục trống {uuid.uuid4().hex[:6]}",
                level_kind="chapter",
            )
            db.add(empty_tax)
            await db.commit()
            created_tax_ids.append(empty_tax.id)

            with pytest.raises(BadRequestError):
                await generate_exam_from_matrix(
                    db,
                    ExamGenerateRequest(
                        title="Đề ma trận trống",
                        blueprint_id=sys_bp.id,
                        slots=[
                            MatrixSlotIn(
                                part_label="I",
                                question_type="mcq",
                                taxonomy_node_ids=[empty_tax.id],
                                count=4,
                                points_each=0.25,
                            )
                        ],
                    ),
                )
    finally:
        async with sm() as db:
            for xid in created_exam_ids:
                xo = await db.get(Exam, xid)
                if xo:
                    await db.delete(xo)
            for tid in created_tax_ids:
                to = await db.get(TaxonomyNode, tid)
                if to:
                    await db.delete(to)
            await db.commit()
        await engine.dispose()

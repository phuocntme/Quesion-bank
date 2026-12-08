"""Phase 4 tests for declarative SymPy templates (grouped stats + Oxyz) & AST security sandbox."""

from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.exceptions import BadRequestError, UnprocessableError
from app.models.question import Question
from app.models.template import QuestionTemplate
from app.schemas.templates import QuestionTemplateBase, QuestionTemplateCreate
from app.services.templates.sandbox import run_template_sandbox, validate_safe_expr
from app.services.templates.service import (
    create_template,
    delete_template,
    generate_questions_from_template,
)


def test_ast_sandbox_blocks_unsafe_expressions() -> None:
    malicious_exprs = [
        "__import__('os').system('id')",
        "open('/etc/passwd').read()",
        "(1).__class__.__mro__",
        "lambda x: x + 1",
        "[x for x in range(10)]",
        "_secret + 1",
        "eval('1+1')",
        "sum(*[1, 2])",
    ]
    for expr in malicious_exprs:
        with pytest.raises(BadRequestError):
            validate_safe_expr(expr)

    # Whitelisted expressions succeed cleanly
    validate_safe_expr("round_vn(grouped_mean([10, 20, 30], freqs), 2)")
    validate_safe_expr("vec_dot(vec_cross([a, b, 1], [1, c, 2]), [1, 1, 1])")


def test_grouped_stats_template_20_unique_variants() -> None:
    spec = {
        "params_schema_json": [
            {"name": "freqs", "kind": "grouped_freq_list", "low": 2, "high": 14, "length": 4},
        ],
        "expressions_json": [
            {"name": "bounds", "expr": "[10, 20, 30, 40, 50]"},
            {"name": "mean_s", "expr": "round_vn(grouped_mean(bounds, freqs), 2)"},
            {"name": "iqr_s", "expr": "round_vn(grouped_iqr(bounds, freqs), 1)"},
            {"name": "total_n", "expr": "sum(freqs)"},
        ],
        "constraints_json": [
            "total_n >= 16",
            "len(str(iqr_s)) <= 4",
        ],
        "stem_template": [
            {
                "type": "rich_text",
                "text": (
                    "Cho mẫu số liệu ghép nhóm (cỡ mẫu $n={{total_n}}$). "
                    "Tính khoảng tứ phân vị $\\Delta_Q$."
                ),
            },
            {
                "type": "grouped_stats_table",
                "orientation": "horizontal",
                "group_header": "Giá trị",
                "groups": [
                    {
                        "label": "[10; 20)",
                        "lower": 10,
                        "upper": 20,
                        "lower_closed": True,
                        "upper_closed": False,
                    },
                    {
                        "label": "[20; 30)",
                        "lower": 20,
                        "upper": 30,
                        "lower_closed": True,
                        "upper_closed": False,
                    },
                    {
                        "label": "[30; 40)",
                        "lower": 30,
                        "upper": 40,
                        "lower_closed": True,
                        "upper_closed": False,
                    },
                    {
                        "label": "[40; 50]",
                        "lower": 40,
                        "upper": 50,
                        "lower_closed": True,
                        "upper_closed": True,
                    },
                ],
                "value_kind": "frequency",
                "unit_suffix": "",
                "series": [
                    {"label": "Tần số", "values": "{{freqs}}", "summary_label": "n = {{total_n}}"}
                ],
            },
        ],
        "payload_template": {
            "answer_display": "{{iqr_s}}",
            "accepted_values": ["{{iqr_s}}"],
        },
        "solution_template": [
            {
                "type": "rich_text",
                "text": (
                    "Trung bình mẫu $\\overline{x} \\approx {{mean_s}}$; $\\Delta_Q = {{iqr_s}}$."
                ),
            },
        ],
    }
    samples, attempts = run_template_sandbox(spec, count=20, seed=1234, timeout_sec=5)
    assert len(samples) == 20
    assert attempts >= 20
    sigs = {tuple(s["variables"]["freqs"]) for s in samples}
    assert len(sigs) == 20
    for s in samples:
        tbl = s["stem_blocks"][1]
        assert tbl["series"][0]["values"] == s["variables"]["freqs"]


def test_oxyz_template_20_unique_variants() -> None:
    spec = {
        "params_schema_json": [
            {"name": "x1", "kind": "nonzero_int", "low": -5, "high": 5},
            {"name": "y1", "kind": "randint", "low": -4, "high": 4},
            {"name": "z1", "kind": "randint", "low": 1, "high": 6},
            {"name": "x2", "kind": "randint", "low": -3, "high": 6},
        ],
        "expressions_json": [
            {"name": "dot_val", "expr": "vec_dot([x1, y1, z1], [x2, 2, -1])"},
            {"name": "norm_a_sq", "expr": "vec_norm_sq([x1, y1, z1])"},
        ],
        "constraints_json": [
            "abs(dot_val) <= 99",
            "len(str(dot_val)) <= 3",
        ],
        "stem_template": [
            {
                "type": "rich_text",
                "text": (
                    "Trong không gian $Oxyz$, cho $\\vec{u}=({{x1}};{{y1}};{{z1}})$ "
                    "và $\\vec{v}=({{x2}};2;-1)$. Tính $\\vec{u}\\cdot\\vec{v}$."
                ),
            }
        ],
        "payload_template": {
            "answer_display": "{{dot_val}}",
            "accepted_values": ["{{dot_val}}"],
        },
        "solution_template": [
            {
                "type": "rich_text",
                "text": (
                    "Ta có $\\vec{u}\\cdot\\vec{v} = {{dot_val}}$ "
                    "và $|\\vec{u}|^2 = {{norm_a_sq}}$."
                ),
            }
        ],
    }
    samples, _ = run_template_sandbox(spec, count=20, seed=99, timeout_sec=5)
    assert len(samples) == 20
    stems = {s["stem_blocks"][0]["text"] for s in samples}
    assert len(stems) == 20


def test_impossible_constraint_triggers_unprocessable() -> None:
    spec = {
        "params_schema_json": [{"name": "a", "kind": "randint", "low": 1, "high": 3}],
        "expressions_json": [],
        "constraints_json": ["a > 100"],
        "stem_template": [{"type": "rich_text", "text": "{{a}}"}],
        "payload_template": {"answer_display": "{{a}}"},
        "solution_template": [],
    }
    with pytest.raises(UnprocessableError):
        run_template_sandbox(spec, count=2, seed=1, timeout_sec=3)


async def test_template_crud_and_generate_db_questions() -> None:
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
    created_tpl_id: uuid.UUID | None = None
    created_q_ids: list[uuid.UUID] = []
    settings = Settings(task_execution_mode="inline")

    try:
        async with sm() as db:
            tpl_in = QuestionTemplateCreate(
                name=f"Tpl DB {uuid.uuid4().hex[:6]}",
                question_type="short_answer",
                cognitive_level="th",
                params_schema_json=[{"name": "a", "kind": "randint", "low": 2, "high": 20}],  # type: ignore[list-item]
                expressions_json=[{"name": "ans", "expr": "a * 2"}],  # type: ignore[list-item]
                constraints_json=["len(str(ans)) <= 4"],
                stem_template=[{"type": "rich_text", "text": "Tính $2 \\cdot {{a}}$."}],
                payload_template={"answer_display": "{{ans}}", "accepted_values": ["{{ans}}"]},
                solution_template=[{"type": "rich_text", "text": "Kết quả: ${{ans}}$."}],
            )
            _ = QuestionTemplateBase.model_validate(tpl_in.model_dump())
            tpl = await create_template(db, tpl_in)
            created_tpl_id = tpl.id

            out = await generate_questions_from_template(db, settings, tpl.id, count=5, seed=7)
            assert out.created_count == 5
            for q in out.questions:
                created_q_ids.append(q.id)
                assert q.status == "draft"
                assert len(q.qa_warnings) == 0
    finally:
        async with sm() as db:
            for qid in created_q_ids:
                qo = await db.get(Question, qid)
                if qo:
                    await db.delete(qo)
            if created_tpl_id is not None:
                await db.commit()
                if await db.get(QuestionTemplate, created_tpl_id):
                    await delete_template(db, created_tpl_id)
            await db.commit()
        await engine.dispose()

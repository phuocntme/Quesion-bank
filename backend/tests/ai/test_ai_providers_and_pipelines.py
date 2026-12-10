"""Phase 4 tests: BYOK Fernet masking, disabled-AI mode, 5 AI workflows, Tier-2 dedup."""

from __future__ import annotations

import os
import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import DEFAULT_OWNER_ID, Settings
from app.core.exceptions import ConflictError
from app.models.ai_provider import AiProviderConfig
from app.models.question import Question
from app.models.taxonomy import TaxonomyNode
from app.schemas.ai import (
    AiDraftTemplateRequest,
    AiEmbedQuestionsRequest,
    AiGenerateFromSlotRequest,
    AiGenerateVariantRequest,
    AiProviderCreate,
    AiSolveQuestionRequest,
    AiSuggestTagsRequest,
)
from app.services.ai.service import (
    ai_draft_template,
    ai_embed_questions,
    ai_generate_from_slot,
    ai_generate_variant,
    ai_solve_question,
    ai_suggest_tags,
    create_ai_provider,
    delete_ai_provider,
    get_ai_status,
)
from app.services.dedup.service import compute_similarity


class _FakeLLM:
    async def generate_json(self, _sys: str, user_prompt: str) -> dict[str, Any]:
        if "biến thể" in user_prompt:
            return {
                "stem_blocks": [
                    {"type": "rich_text", "text": "Tìm tiệm cận ngang của $y = \\frac{5x+1}{x-2}$."}
                ],
                "payload_json": {
                    "options": [
                        {
                            "key": "A",
                            "blocks": [{"type": "rich_text", "text": "$y = 5$"}],
                            "is_correct": True,
                            "lock_position": False,
                        },
                        {
                            "key": "B",
                            "blocks": [{"type": "rich_text", "text": "$y = 2$"}],
                            "is_correct": False,
                            "lock_position": False,
                        },
                        {
                            "key": "C",
                            "blocks": [{"type": "rich_text", "text": "$y = 1$"}],
                            "is_correct": False,
                            "lock_position": False,
                        },
                        {
                            "key": "D",
                            "blocks": [{"type": "rich_text", "text": "$y = -2$"}],
                            "is_correct": False,
                            "lock_position": False,
                        },
                    ]
                },
                "solution_blocks": [
                    {"type": "rich_text", "text": "Chọn A vì $\\lim_{x\\to\\infty} y = 5$."}
                ],
            }
        if "bù ma trận" in user_prompt or "Sinh 1 câu hỏi" in user_prompt:
            return {
                "stem_blocks": [
                    {"type": "rich_text", "text": "Tính thời gian đi hết quãng đường."}
                ],
                "payload_json": {"answer_display": "18", "accepted_values": ["18"]},
                "solution_blocks": [{"type": "rich_text", "text": "Đáp số $18$."}],
            }
        if "Phân loại câu hỏi" in user_prompt:
            # Extract UUID matching temp test node "Oxyz AI Test" first
            import re

            uuid_pat = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
            m = re.search(rf'"id":\s*"({uuid_pat})"[^}}]*Oxyz AI Test', user_prompt) or re.search(
                uuid_pat, user_prompt
            )
            tids = [m.group(1) if m and m.lastindex else m.group(0)] if m else []
            return {
                "taxonomy_node_ids": tids,
                "cognitive_level": "vd",
                "suggested_tags": ["thực tế", "Oxyz"],
                "rationale": "Bài toán tọa độ Oxyz",
            }
        if "Giải chi tiết" in user_prompt:
            return {
                "payload_json": {"answer_display": "42", "accepted_values": ["42"]},
                "solution_blocks": [{"type": "rich_text", "text": "Lời giải chuẩn xác: $42$."}],
            }
        return {
            "template": {
                "name": "AI Template Oxyz",
                "question_type": "short_answer",
                "cognitive_level": "th",
                "params_schema_json": [{"name": "a", "kind": "randint", "low": 1, "high": 9}],
                "expressions_json": [{"name": "ans", "expr": "a + 5"}],
                "constraints_json": ["len(str(ans)) <= 4"],
                "stem_template": [{"type": "rich_text", "text": "Tính ${{a}} + 5$."}],
                "payload_template": {"answer_display": "{{ans}}"},
                "solution_template": [{"type": "rich_text", "text": "Đáp số ${{ans}}$."}],
            },
            "rationale": "Tham số hóa tuyến tính an toàn.",
        }

    async def embed_text(self, text: str) -> list[float] | None:
        if "máy bay" in text.lower() or "phi cơ" in text.lower():
            return [0.9, 0.4, 0.1]
        return [0.1, 0.1, 0.9]


def test_tier2_semantic_embedding_cosine_boost() -> None:
    score, kind = compute_similarity(
        "Một phi cơ di chuyển đạt độ cao mới",
        "Hỏi giá trị cực đại của hàm bậc ba",
        emb_a=[0.9, 0.4, 0.1],
        emb_b=[0.9, 0.4, 0.1],
    )
    assert score > 0.99
    assert kind == "semantic"


async def test_byok_encryption_disabled_fallback_and_5_ai_workflows(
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
    settings = Settings(app_secret_key="test-phase4-fernet-secret", task_execution_mode="inline")
    created_provider_ids: list[uuid.UUID] = []
    created_q_ids: list[uuid.UUID] = []
    created_tax_ids: list[uuid.UUID] = []

    try:
        async with sm() as db:
            # 1) Create BYOK provider & verify Fernet encryption + masked return
            secret_token = "AIzaSyTestSecretKey987654"
            p_out = await create_ai_provider(
                db,
                settings,
                AiProviderCreate(
                    provider="gemini",
                    display_name="Gemini Test",
                    model_name="gemini-2.0-flash",
                    embedding_model="text-embedding-004",
                    api_key=secret_token,
                    is_default=True,
                    enabled=False,
                ),
            )
            created_provider_ids.append(p_out.id)
            assert p_out.has_api_key is True
            assert secret_token not in p_out.api_key_masked
            assert p_out.api_key_masked == "••••7654"

            row = await db.get(AiProviderConfig, p_out.id)
            assert row is not None and row.api_key_encrypted is not None
            assert secret_token not in row.api_key_encrypted

            # When disabled, core works & AI returns clean ConflictError (409)
            st = await get_ai_status(db, settings)
            assert st.enabled is False

            src_q = Question(
                id=uuid.uuid4(),
                code=f"AI-SRC-{uuid.uuid4().hex[:4]}",
                question_type="mcq",
                cognitive_level="th",
                status="approved",
                stem_blocks=[{"type": "rich_text", "text": "Tiệm cận ngang $y=\\frac{2x}{x-1}$"}],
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
                            "blocks": [{"type": "rich_text", "text": "$y=1$"}],
                            "is_correct": False,
                            "lock_position": False,
                        },
                        {
                            "key": "C",
                            "blocks": [{"type": "rich_text", "text": "$y=0$"}],
                            "is_correct": False,
                            "lock_position": False,
                        },
                        {
                            "key": "D",
                            "blocks": [{"type": "rich_text", "text": "$y=-1$"}],
                            "is_correct": False,
                            "lock_position": False,
                        },
                    ]
                },
                solution_blocks=[],
                owner_id=DEFAULT_OWNER_ID,
                search_text="Một chiếc máy bay bay trong 30 phút",
            )
            unsolved_sa = Question(
                id=uuid.uuid4(),
                code=f"AI-SA-{uuid.uuid4().hex[:4]}",
                question_type="short_answer",
                cognitive_level="vd",
                status="draft",
                stem_blocks=[{"type": "rich_text", "text": "Một phi cơ di chuyển 40 phút."}],
                payload_json={"answer_display": "", "accepted_values": []},
                solution_blocks=[],
                owner_id=DEFAULT_OWNER_ID,
                search_text="Một phi cơ di chuyển 40 phút",
            )
            tax = TaxonomyNode(id=uuid.uuid4(), name="Oxyz AI Test", level_kind="chapter")
            db.add_all([src_q, unsolved_sa, tax])
            created_q_ids.extend([src_q.id, unsolved_sa.id])
            created_tax_ids.append(tax.id)
            await db.commit()

            with pytest.raises(ConflictError):
                await ai_generate_variant(
                    db, settings, AiGenerateVariantRequest(question_id=src_q.id)
                )

            # Enable & mock LLM adapter for all 5 AI workflows
            row.enabled = True
            await db.commit()
            fake_llm = _FakeLLM()

            async def _fake_resolve(_db: AsyncSession, _s: Settings, provider_id=None):
                return row, fake_llm

            monkeypatch.setattr("app.services.ai.service._resolve_active_provider", _fake_resolve)

            # Flow 1: variant (must persist as draft + ai_generated=True)
            v_res = await ai_generate_variant(
                db, settings, AiGenerateVariantRequest(question_id=src_q.id)
            )
            assert v_res.question is not None
            created_q_ids.append(v_res.question.id)
            assert v_res.question.status == "draft"
            assert v_res.question.ai_generated is True

            # Flow 2: slot fill
            s_res = await ai_generate_from_slot(
                db,
                settings,
                AiGenerateFromSlotRequest(
                    question_type="short_answer",
                    topic_name="Chuyển động",
                    taxonomy_node_ids=[tax.id],
                ),
            )
            assert s_res.question is not None
            created_q_ids.append(s_res.question.id)
            assert s_res.question.status == "draft"
            assert s_res.question.ai_generated is True

            # Flow 3: suggest tags
            tag_res = await ai_suggest_tags(
                db, settings, AiSuggestTagsRequest(question_id=src_q.id)
            )
            assert tax.id in tag_res.taxonomy_node_ids
            assert tag_res.cognitive_level == "vd"

            # Flow 4: solve & apply rubric/solution
            solve_res = await ai_solve_question(
                db,
                settings,
                AiSolveQuestionRequest(question_id=unsolved_sa.id, apply_to_question=True),
            )
            assert solve_res.applied is True
            assert solve_res.payload_json["answer_display"] == "42"
            assert len(solve_res.solution_blocks) == 1

            # Flow 5: draft SymPy template
            tpl_res = await ai_draft_template(
                db, settings, AiDraftTemplateRequest(question_id=src_q.id)
            )
            assert tpl_res.template.question_type == "short_answer"
            assert len(tpl_res.template.params_schema_json) == 1

            # Optional Tier-2 embedding generation
            emb_res = await ai_embed_questions(db, settings, AiEmbedQuestionsRequest(limit=10))
            assert emb_res.embedded_count >= 2
    finally:
        async with sm() as db:
            for qid in created_q_ids:
                qo = await db.get(Question, qid)
                if qo:
                    await db.delete(qo)
            for tid in created_tax_ids:
                to = await db.get(TaxonomyNode, tid)
                if to:
                    await db.delete(to)
            for pid in created_provider_ids:
                await db.commit()
                if await db.get(AiProviderConfig, pid):
                    await delete_ai_provider(db, pid)
            await db.commit()
        await engine.dispose()

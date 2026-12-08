"""BYOK AI configuration service & 5 QA-gated question workflows."""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import DEFAULT_OWNER_ID, Settings
from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.core.security import decrypt_secret, encrypt_secret, mask_secret
from app.models.ai_provider import AiProviderConfig
from app.models.import_job import ImportItem
from app.models.question import Question, QuestionVersion
from app.models.taxonomy import TaxonomyNode
from app.schemas.ai import (
    AiDraftTemplateOut,
    AiDraftTemplateRequest,
    AiEmbedQuestionsOut,
    AiEmbedQuestionsRequest,
    AiGeneratedQuestionOut,
    AiGenerateFromSlotRequest,
    AiGenerateVariantRequest,
    AiProviderCreate,
    AiProviderOut,
    AiProviderUpdate,
    AiSolveQuestionOut,
    AiSolveQuestionRequest,
    AiStatusOut,
    AiSuggestTagsOut,
    AiSuggestTagsRequest,
    AiTestOut,
)
from app.schemas.blocks import extract_search_text
from app.schemas.payloads import validate_payload_for_type
from app.schemas.templates import QuestionTemplateBase
from app.services.ai.providers import LLMProvider, build_llm_provider
from app.services.blueprints.service import load_validation_profile
from app.services.ingestion.qa_validator import validate_question_draft
from app.services.questions.service import (
    hydrate_questions,
    make_question_snapshot,
    replace_question_links,
)

_SYSTEM_QUESTION_JSON = (
    "Bạn là trợ lý soạn đề Toán THPT Việt Nam chuẩn Công văn 7991. "
    "Luôn trả về duy nhất một JSON object hợp lệ dùng LaTeX chuẩn KaTeX ($...$ hoặc $$...$$)."
)


def _to_provider_out(cfg: AiProviderConfig, secret_key: str) -> AiProviderOut:
    raw_key = ""
    if cfg.api_key_encrypted:
        try:
            raw_key = decrypt_secret(cfg.api_key_encrypted, secret_key)
        except Exception:
            raw_key = ""
    return AiProviderOut(
        id=cfg.id,
        provider=cfg.provider,
        display_name=cfg.display_name,
        base_url=cfg.base_url,
        model_name=cfg.model_name,
        embedding_model=cfg.embedding_model,
        has_api_key=bool(cfg.api_key_encrypted),
        api_key_masked=mask_secret(raw_key),
        is_default=cfg.is_default,
        enabled=cfg.enabled,
        created_at=cfg.created_at,
        updated_at=cfg.updated_at,
    )


async def list_ai_providers(
    db: AsyncSession,
    settings: Settings,
) -> list[AiProviderOut]:
    res = await db.execute(
        select(AiProviderConfig).order_by(
            AiProviderConfig.is_default.desc(), AiProviderConfig.created_at.desc()
        )
    )
    return [_to_provider_out(row, settings.app_secret_key) for row in res.scalars().all()]


async def get_ai_status(db: AsyncSession, settings: Settings) -> AiStatusOut:
    configs = await list_ai_providers(db, settings)
    active = next((c for c in configs if c.enabled and c.is_default), None)
    if active is None:
        active = next((c for c in configs if c.enabled), None)
    return AiStatusOut(
        enabled=active is not None,
        active_provider=active,
        total_configs=len(configs),
    )


async def create_ai_provider(
    db: AsyncSession,
    settings: Settings,
    payload: AiProviderCreate,
    *,
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> AiProviderOut:
    existing_any = (await db.execute(select(AiProviderConfig.id).limit(1))).first()
    should_default = payload.is_default or (existing_any is None)
    if should_default:
        await db.execute(update(AiProviderConfig).values(is_default=False))

    enc = (
        encrypt_secret(payload.api_key.strip(), settings.app_secret_key)
        if payload.api_key and payload.api_key.strip()
        else None
    )
    cfg = AiProviderConfig(
        id=uuid.uuid4(),
        provider=payload.provider,
        display_name=payload.display_name.strip(),
        base_url=payload.base_url.strip() if payload.base_url else None,
        model_name=payload.model_name.strip(),
        embedding_model=payload.embedding_model.strip() if payload.embedding_model else None,
        api_key_encrypted=enc,
        is_default=should_default,
        enabled=payload.enabled,
        owner_id=owner_id,
    )
    db.add(cfg)
    await db.commit()
    await db.refresh(cfg)
    return _to_provider_out(cfg, settings.app_secret_key)


async def update_ai_provider(
    db: AsyncSession,
    settings: Settings,
    provider_id: uuid.UUID,
    payload: AiProviderUpdate,
) -> AiProviderOut:
    cfg = await db.get(AiProviderConfig, provider_id)
    if cfg is None:
        raise NotFoundError("Không tìm thấy cấu hình AI.")

    data = payload.model_dump(exclude_unset=True)
    if data.get("is_default") is True:
        await db.execute(update(AiProviderConfig).values(is_default=False))

    if "api_key" in data:
        new_key = data.pop("api_key")
        if new_key is not None and str(new_key).strip():
            cfg.api_key_encrypted = encrypt_secret(str(new_key).strip(), settings.app_secret_key)

    for k, v in data.items():
        setattr(cfg, k, v)
    await db.commit()
    await db.refresh(cfg)
    return _to_provider_out(cfg, settings.app_secret_key)


async def delete_ai_provider(db: AsyncSession, provider_id: uuid.UUID) -> None:
    cfg = await db.get(AiProviderConfig, provider_id)
    if cfg is None:
        raise NotFoundError("Không tìm thấy cấu hình AI.")
    was_default = cfg.is_default
    await db.delete(cfg)
    await db.flush()
    if was_default:
        nxt = (
            await db.execute(
                select(AiProviderConfig).order_by(AiProviderConfig.created_at.desc()).limit(1)
            )
        ).scalar_one_or_none()
        if nxt is not None:
            nxt.is_default = True
    await db.commit()


async def _resolve_active_provider(
    db: AsyncSession,
    settings: Settings,
    provider_id: uuid.UUID | None = None,
) -> tuple[AiProviderConfig, LLMProvider]:
    cfg: AiProviderConfig | None = None
    if provider_id is not None:
        cfg = await db.get(AiProviderConfig, provider_id)
    else:
        cfg = (
            await db.execute(
                select(AiProviderConfig)
                .where(AiProviderConfig.enabled.is_(True), AiProviderConfig.is_default.is_(True))
                .limit(1)
            )
        ).scalar_one_or_none()
        if cfg is None:
            cfg = (
                await db.execute(
                    select(AiProviderConfig).where(AiProviderConfig.enabled.is_(True)).limit(1)
                )
            ).scalar_one_or_none()
    if cfg is None:
        raise ConflictError(
            "Chưa bật hoặc chưa cấu hình nhà cung cấp AI (BYOK). "
            "Hệ thống vẫn hoạt động bình thường với các tính năng lõi."
        )
    if not cfg.enabled:
        raise ConflictError("Nhà cung cấp AI được chọn đang tắt.")

    api_key = (
        decrypt_secret(cfg.api_key_encrypted, settings.app_secret_key)
        if cfg.api_key_encrypted
        else None
    )
    adapter = build_llm_provider(
        provider=cfg.provider,
        api_key=api_key,
        model_name=cfg.model_name,
        embedding_model=cfg.embedding_model,
        base_url=cfg.base_url,
        timeout_sec=settings.ai_request_timeout_sec,
    )
    return cfg, adapter


async def test_ai_provider(
    db: AsyncSession,
    settings: Settings,
    provider_id: uuid.UUID,
) -> AiTestOut:
    cfg, adapter = await _resolve_active_provider(db, settings, provider_id=provider_id)
    data = await adapter.generate_json(
        "Return JSON object only.",
        'Respond strictly with {"ok": true, "pong": "ready"}.',
    )
    return AiTestOut(
        ok=bool(data.get("ok", True)),
        provider=cfg.provider,
        model_name=cfg.model_name,
        message="Kết nối AI thành công.",
    )


async def _persist_ai_draft_question(
    db: AsyncSession,
    *,
    question_type: str,
    cognitive_level: str,
    stem_blocks: list[dict[str, Any]],
    payload_json: dict[str, Any],
    solution_blocks: list[dict[str, Any]],
    source_label: str,
    taxonomy_node_ids: list[uuid.UUID],
    change_note: str,
    validation_profile_code: str = "cv_7991_thpt",
    save_to_bank: bool = True,
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> AiGeneratedQuestionOut:
    validated_payload = validate_payload_for_type(question_type, payload_json)  # type: ignore[arg-type]
    profile = await load_validation_profile(db, validation_profile_code)
    warnings = validate_question_draft(
        question_type=question_type,
        stem_blocks=stem_blocks,
        payload_json=validated_payload,
        solution_blocks=solution_blocks,
        profile=profile,
    )
    draft_dict = {
        "question_type": question_type,
        "cognitive_level": cognitive_level,
        "status": "draft",
        "stem_blocks": stem_blocks,
        "payload_json": validated_payload,
        "solution_blocks": solution_blocks,
        "ai_generated": True,
    }
    if not save_to_bank:
        return AiGeneratedQuestionOut(question=None, draft=draft_dict, warnings=warnings)

    q = Question(
        id=uuid.uuid4(),
        question_type=question_type,
        cognitive_level=cognitive_level,
        status="draft",
        stem_blocks=stem_blocks,
        payload_json=validated_payload,
        solution_blocks=solution_blocks,
        source_label=source_label,
        ai_generated=True,
        owner_id=owner_id,
        search_text=extract_search_text(stem_blocks, validated_payload, solution_blocks),
    )
    db.add(q)
    await db.flush()
    await replace_question_links(db, q.id, taxonomy_node_ids, [])
    db.add(
        QuestionVersion(
            id=uuid.uuid4(),
            question_id=q.id,
            version_number=1,
            snapshot_json=make_question_snapshot(q, taxonomy_node_ids, []),
            change_note=change_note,
            created_by=owner_id,
        )
    )
    await db.commit()
    hydrated = await hydrate_questions(db, [q], profile_code=validation_profile_code)
    return AiGeneratedQuestionOut(question=hydrated[0], draft=draft_dict, warnings=warnings)


async def ai_generate_variant(
    db: AsyncSession,
    settings: Settings,
    payload: AiGenerateVariantRequest,
) -> AiGeneratedQuestionOut:
    """Flow 1: Generate an isomorphic variant (new numbers/context) as draft."""
    src = await db.get(Question, payload.question_id)
    if src is None:
        raise NotFoundError("Không tìm thấy câu hỏi gốc.")
    _, adapter = await _resolve_active_provider(db, settings, payload.provider_id)

    target_type = payload.target_question_type or src.question_type
    prompt = (
        f"Hãy tạo 1 câu hỏi biến thể (đổi số liệu/ngữ cảnh, giữ mức độ {src.cognitive_level}) "
        f"dạng '{target_type}'.\nCâu gốc JSON:\n"
        + json.dumps(
            {
                "question_type": src.question_type,
                "stem_blocks": src.stem_blocks,
                "payload_json": src.payload_json,
                "solution_blocks": src.solution_blocks,
            },
            ensure_ascii=False,
        )
        + (f"\nYêu cầu thêm: {payload.instruction}" if payload.instruction else "")
        + '\nTrả về JSON dạng {"stem_blocks": [{"type": "rich_text", "text": "..."}], '
        '"payload_json": {...}, "solution_blocks": [{"type": "rich_text", "text": "..."}]}'
    )
    res = await adapter.generate_json(_SYSTEM_QUESTION_JSON, prompt)
    return await _persist_ai_draft_question(
        db,
        question_type=target_type,
        cognitive_level=src.cognitive_level,
        stem_blocks=list(res.get("stem_blocks") or []),
        payload_json=dict(res.get("payload_json") or {}),
        solution_blocks=list(res.get("solution_blocks") or []),
        source_label=f"AI biến thể từ {src.code or src.id}",
        taxonomy_node_ids=[],
        change_note="AI sinh biến thể từ câu mẫu",
        save_to_bank=payload.save_to_bank,
    )


async def ai_generate_from_slot(
    db: AsyncSession,
    settings: Settings,
    payload: AiGenerateFromSlotRequest,
) -> AiGeneratedQuestionOut:
    """Flow 2: Generate a new question filling an exam matrix deficit slot."""
    _, adapter = await _resolve_active_provider(db, settings, payload.provider_id)
    samples: list[dict[str, Any]] = []
    if payload.sample_question_ids:
        s_rows = (
            (await db.execute(select(Question).where(Question.id.in_(payload.sample_question_ids))))
            .scalars()
            .all()
        )
        samples = [
            {"stem_blocks": q.stem_blocks, "payload_json": q.payload_json} for q in s_rows[:2]
        ]

    prompt = (
        f"Sinh 1 câu hỏi Toán mới chuẩn CV 7991.\n"
        f"- Loại: {payload.question_type}\n- Mức độ: {payload.cognitive_level}\n"
        f"- Chủ đề: {payload.topic_name}\n"
        + (f"- Gợi ý ngữ cảnh: {payload.context_hint}\n" if payload.context_hint else "")
        + (f"- Câu mẫu tham khảo: {json.dumps(samples, ensure_ascii=False)}\n" if samples else "")
        + 'Trả về JSON dạng {"stem_blocks": [{"type": "rich_text", "text": "..."}], '
        '"payload_json": {...}, "solution_blocks": [{"type": "rich_text", "text": "..."}]}'
    )
    res = await adapter.generate_json(_SYSTEM_QUESTION_JSON, prompt)
    return await _persist_ai_draft_question(
        db,
        question_type=payload.question_type,
        cognitive_level=payload.cognitive_level,
        stem_blocks=list(res.get("stem_blocks") or []),
        payload_json=dict(res.get("payload_json") or {}),
        solution_blocks=list(res.get("solution_blocks") or []),
        source_label=f"AI bù ma trận: {payload.topic_name}",
        taxonomy_node_ids=payload.taxonomy_node_ids,
        change_note=f"AI sinh câu mới cho chủ đề {payload.topic_name}",
        validation_profile_code=payload.validation_profile_code,
        save_to_bank=payload.save_to_bank,
    )


async def ai_suggest_tags(
    db: AsyncSession,
    settings: Settings,
    payload: AiSuggestTagsRequest,
) -> AiSuggestTagsOut:
    """Flow 3: Suggest taxonomy nodes, cognitive level, and tags for an item/question."""
    _, adapter = await _resolve_active_provider(db, settings, payload.provider_id)

    text_body = (payload.stem_text or "").strip()
    if not text_body and payload.import_item_id is not None:
        item = await db.get(ImportItem, payload.import_item_id)
        if item is None:
            raise NotFoundError("Không tìm thấy mục import.")
        text_body = extract_search_text(item.stem_blocks, item.payload_json, item.solution_blocks)
    elif not text_body and payload.question_id is not None:
        q = await db.get(Question, payload.question_id)
        if q is None:
            raise NotFoundError("Không tìm thấy câu hỏi.")
        text_body = q.search_text

    if not text_body:
        raise UnprocessableError("Không có nội dung câu hỏi để gợi ý gắn nhãn.")

    nodes = list(
        (await db.execute(select(TaxonomyNode).order_by(TaxonomyNode.name.asc()))).scalars().all()
    )
    tax_catalog = [{"id": str(n.id), "name": n.name, "level": n.level_kind} for n in nodes]

    prompt = (
        f"Phân loại câu hỏi sau theo cây phân loại của giáo viên.\n"
        f"Nội dung câu hỏi:\n{text_body}\n\n"
        f"Danh sách nút phân loại hiện có:\n{json.dumps(tax_catalog, ensure_ascii=False)}\n"
        'Trả về JSON: {"taxonomy_node_ids": ["uuid..."], "cognitive_level": "nb|th|vd|vdc", '
        '"suggested_tags": ["tag1"], "rationale": "giải thích ngắn"}'
    )
    res = await adapter.generate_json(_SYSTEM_QUESTION_JSON, prompt)

    valid_ids = {n.id: n.name for n in nodes}
    picked_ids: list[uuid.UUID] = []
    picked_names: list[str] = []
    for raw_id in res.get("taxonomy_node_ids") or []:
        try:
            uid = uuid.UUID(str(raw_id))
            if uid in valid_ids and uid not in picked_ids:
                picked_ids.append(uid)
                picked_names.append(valid_ids[uid])
        except ValueError:
            continue

    cog = str(res.get("cognitive_level") or "th").lower()
    if cog not in ("nb", "th", "vd", "vdc"):
        cog = "th"

    return AiSuggestTagsOut(
        taxonomy_node_ids=picked_ids,
        taxonomy_names=picked_names,
        cognitive_level=cog,  # type: ignore[arg-type]
        suggested_tags=[
            str(t).strip() for t in (res.get("suggested_tags") or []) if str(t).strip()
        ],
        rationale=str(res.get("rationale") or ""),
    )


async def ai_solve_question(
    db: AsyncSession,
    settings: Settings,
    payload: AiSolveQuestionRequest,
) -> AiSolveQuestionOut:
    """Flow 4: Generate answer key, detailed solution, and rubric notes for an existing Question."""
    q = await db.get(Question, payload.question_id)
    if q is None:
        raise NotFoundError("Không tìm thấy câu hỏi.")
    _, adapter = await _resolve_active_provider(db, settings, payload.provider_id)

    prompt = (
        f"Giải chi tiết và cung cấp đáp án + biểu điểm chuẩn cho câu hỏi Toán "
        f"dạng '{q.question_type}'.\n"
        + json.dumps(
            {"stem_blocks": q.stem_blocks, "payload_json": q.payload_json}, ensure_ascii=False
        )
        + '\nTrả về JSON: {"payload_json": <payload đã điền đáp án/rubric>, '
        '"solution_blocks": [{"type": "rich_text", "text": "Lời giải chi tiết..."}]}'
    )
    res = await adapter.generate_json(_SYSTEM_QUESTION_JSON, prompt)
    validated_payload = validate_payload_for_type(
        q.question_type,  # type: ignore[arg-type]
        dict(res.get("payload_json") or q.payload_json),
    )
    sol_blocks = list(res.get("solution_blocks") or [])
    profile = await load_validation_profile(db, "cv_7991_thpt")
    warnings = validate_question_draft(
        question_type=q.question_type,
        stem_blocks=q.stem_blocks,
        payload_json=validated_payload,
        solution_blocks=sol_blocks,
        profile=profile,
    )

    applied = False
    if payload.apply_to_question:
        q.payload_json = validated_payload
        q.solution_blocks = sol_blocks
        q.ai_generated = True
        q.status = "draft"
        q.search_text = extract_search_text(q.stem_blocks, validated_payload, sol_blocks)
        latest_ver = (
            await db.execute(
                select(QuestionVersion.version_number)
                .where(QuestionVersion.question_id == q.id)
                .order_by(QuestionVersion.version_number.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        db.add(
            QuestionVersion(
                id=uuid.uuid4(),
                question_id=q.id,
                version_number=int(latest_ver or 0) + 1,
                snapshot_json=make_question_snapshot(q, [], []),
                change_note="AI tự giải & gợi ý biểu điểm",
            )
        )
        await db.commit()
        applied = True

    return AiSolveQuestionOut(
        question_id=q.id,
        payload_json=validated_payload,
        solution_blocks=sol_blocks,
        warnings=warnings,
        applied=applied,
    )


async def ai_draft_template(
    db: AsyncSession,
    settings: Settings,
    payload: AiDraftTemplateRequest,
) -> AiDraftTemplateOut:
    """Flow 5: Draft a declarative JSON + SymPy sandbox QuestionTemplate from a question/prompt."""
    _, adapter = await _resolve_active_provider(db, settings, payload.provider_id)
    src_desc = (payload.prompt_text or "").strip()
    q_type = payload.question_type or "mcq"
    if payload.question_id is not None:
        q = await db.get(Question, payload.question_id)
        if q is None:
            raise NotFoundError("Không tìm thấy câu hỏi gốc.")
        q_type = q.question_type  # type: ignore[arg-type]
        src_desc = json.dumps(
            {
                "question_type": q.question_type,
                "stem_blocks": q.stem_blocks,
                "payload_json": q.payload_json,
                "solution_blocks": q.solution_blocks,
            },
            ensure_ascii=False,
        )
    if not src_desc:
        raise UnprocessableError("Cần chọn câu hỏi hoặc nhập mô tả bài toán mẫu.")

    prompt = (
        f"Chuyển bài toán sau thành JSON QuestionTemplate dùng SymPy sandbox an toàn "
        f"(dạng '{q_type}').\n"
        f"Đầu vào:\n{src_desc}\n"
        'Trả về JSON: {"template": {"name": "...", "question_type": "'
        + q_type
        + '", "cognitive_level": "th", "params_schema_json": [...], '
        '"expressions_json": [...], "constraints_json": [...], '
        '"stem_template": [...], "payload_template": {...}, "solution_template": [...]}, '
        '"rationale": "..."}'
    )
    res = await adapter.generate_json(_SYSTEM_QUESTION_JSON, prompt)
    tpl = QuestionTemplateBase.model_validate(res.get("template") or {})
    return AiDraftTemplateOut(template=tpl, rationale=str(res.get("rationale") or ""))


async def ai_embed_questions(
    db: AsyncSession,
    settings: Settings,
    payload: AiEmbedQuestionsRequest,
) -> AiEmbedQuestionsOut:
    """Populate embedding_json vectors for un-embedded questions using BYOK embedding_model."""
    cfg, adapter = await _resolve_active_provider(db, settings, payload.provider_id)
    if not cfg.embedding_model:
        raise UnprocessableError("Nhà cung cấp AI hiện tại chưa cấu hình embedding_model.")

    rows = list(
        (
            await db.execute(
                select(Question)
                .where(Question.embedding_json.is_(None), Question.status != "archived")
                .limit(payload.limit)
            )
        )
        .scalars()
        .all()
    )
    embedded = 0
    skipped = 0
    for q in rows:
        vec = await adapter.embed_text(q.search_text[:2000])
        if vec:
            q.embedding_json = vec
            embedded += 1
        else:
            skipped += 1
    await db.commit()
    return AiEmbedQuestionsOut(embedded_count=embedded, skipped_count=skipped)

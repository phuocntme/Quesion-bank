"""QuestionTemplate CRUD, sandbox preview, and batch draft generation service."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import DEFAULT_OWNER_ID, Settings
from app.core.exceptions import NotFoundError
from app.models.question import Question, QuestionVersion
from app.models.template import QuestionTemplate
from app.schemas.blocks import extract_search_text
from app.schemas.payloads import validate_payload_for_type
from app.schemas.questions import QuestionOut
from app.schemas.templates import (
    QuestionTemplateBase,
    QuestionTemplateCreate,
    QuestionTemplateUpdate,
    TemplateGeneratedSampleOut,
    TemplateGenerateQuestionsOut,
    TemplatePreviewOut,
)
from app.services.blueprints.service import load_validation_profile
from app.services.ingestion.qa_validator import validate_question_draft
from app.services.questions.service import (
    hydrate_questions,
    make_question_snapshot,
    replace_question_links,
)
from app.services.tags.service import ensure_tag_ids
from app.services.templates.sandbox import run_template_sandbox, validate_safe_expr


def _validate_template_expressions(
    expressions_json: list[dict[str, Any]],
    constraints_json: list[str],
) -> None:
    for ex in expressions_json:
        validate_safe_expr(str(ex.get("expr") or ""))
    for c_expr in constraints_json:
        validate_safe_expr(str(c_expr))


async def list_templates(db: AsyncSession) -> list[QuestionTemplate]:
    res = await db.execute(select(QuestionTemplate).order_by(QuestionTemplate.updated_at.desc()))
    return list(res.scalars().all())


async def get_template(db: AsyncSession, template_id: uuid.UUID) -> QuestionTemplate:
    tpl = await db.get(QuestionTemplate, template_id)
    if tpl is None:
        raise NotFoundError("Không tìm thấy template câu hỏi.")
    return tpl


async def create_template(
    db: AsyncSession,
    payload: QuestionTemplateCreate,
    *,
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> QuestionTemplate:
    exprs = [e.model_dump() for e in payload.params_schema_json]
    expr_list = [e.model_dump() for e in payload.expressions_json]
    _validate_template_expressions(expr_list, payload.constraints_json)

    tpl = QuestionTemplate(
        id=uuid.uuid4(),
        name=payload.name.strip(),
        description=payload.description,
        question_type=payload.question_type,
        cognitive_level=payload.cognitive_level,
        taxonomy_node_ids=[str(tid) for tid in payload.taxonomy_node_ids],
        tag_names=list(payload.tag_names),
        params_schema_json=exprs,
        expressions_json=expr_list,
        constraints_json=list(payload.constraints_json),
        stem_template=list(payload.stem_template),
        payload_template=dict(payload.payload_template),
        solution_template=list(payload.solution_template),
        figure_templates_json=list(payload.figure_templates_json),
        validation_profile_code=payload.validation_profile_code,
        owner_id=owner_id,
    )
    db.add(tpl)
    await db.commit()
    await db.refresh(tpl)
    return tpl


async def update_template(
    db: AsyncSession,
    template_id: uuid.UUID,
    payload: QuestionTemplateUpdate,
) -> QuestionTemplate:
    tpl = await get_template(db, template_id)
    data = payload.model_dump(exclude_unset=True)
    if "taxonomy_node_ids" in data and data["taxonomy_node_ids"] is not None:
        data["taxonomy_node_ids"] = [str(x) for x in data["taxonomy_node_ids"]]
    new_exprs = data.get("expressions_json", tpl.expressions_json)
    new_constraints = data.get("constraints_json", tpl.constraints_json)
    _validate_template_expressions(new_exprs or [], new_constraints or [])

    for k, v in data.items():
        setattr(tpl, k, v)
    await db.commit()
    await db.refresh(tpl)
    return tpl


async def delete_template(db: AsyncSession, template_id: uuid.UUID) -> None:
    tpl = await get_template(db, template_id)
    await db.delete(tpl)
    await db.commit()


async def preview_template_draft(
    db: AsyncSession,
    settings: Settings,
    template: QuestionTemplateBase,
    *,
    count: int = 5,
    seed: int = 42,
) -> TemplatePreviewOut:
    """Preview sample variants from an unsaved template payload inside the SymPy sandbox."""
    spec = template.model_dump(mode="json")
    raw_samples, attempts = run_template_sandbox(
        spec,
        count=count,
        seed=seed,
        timeout_sec=settings.sympy_sandbox_timeout_sec,
    )
    profile = await load_validation_profile(db, template.validation_profile_code)
    out_samples: list[TemplateGeneratedSampleOut] = []
    for s in raw_samples:
        validated_payload = validate_payload_for_type(template.question_type, s["payload_json"])
        warnings = validate_question_draft(
            question_type=template.question_type,
            stem_blocks=s["stem_blocks"],
            payload_json=validated_payload,
            solution_blocks=s["solution_blocks"],
            profile=profile,
        )
        out_samples.append(
            TemplateGeneratedSampleOut(
                sample_index=s["sample_index"],
                variables=s["variables"],
                stem_blocks=s["stem_blocks"],
                payload_json=validated_payload,
                solution_blocks=s["solution_blocks"],
                warnings=warnings,
            )
        )
    return TemplatePreviewOut(samples=out_samples, attempts_used=attempts)


async def preview_saved_template(
    db: AsyncSession,
    settings: Settings,
    template_id: uuid.UUID,
    *,
    count: int = 5,
    seed: int = 42,
) -> TemplatePreviewOut:
    tpl = await get_template(db, template_id)
    spec = QuestionTemplateBase(
        name=tpl.name,
        description=tpl.description,
        question_type=tpl.question_type,  # type: ignore[arg-type]
        cognitive_level=tpl.cognitive_level,  # type: ignore[arg-type]
        taxonomy_node_ids=[uuid.UUID(str(x)) for x in tpl.taxonomy_node_ids or []],
        tag_names=list(tpl.tag_names or []),
        params_schema_json=tpl.params_schema_json,  # type: ignore[arg-type]
        expressions_json=tpl.expressions_json,  # type: ignore[arg-type]
        constraints_json=list(tpl.constraints_json or []),
        stem_template=list(tpl.stem_template or []),
        payload_template=dict(tpl.payload_template or {}),
        solution_template=list(tpl.solution_template or []),
        figure_templates_json=list(tpl.figure_templates_json or []),
        validation_profile_code=tpl.validation_profile_code,
    )
    return await preview_template_draft(db, settings, spec, count=count, seed=seed)


async def generate_questions_from_template(
    db: AsyncSession,
    settings: Settings,
    template_id: uuid.UUID,
    *,
    count: int = 5,
    seed: int = 42,
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> TemplateGenerateQuestionsOut:
    """Instantiate batch of distinct draft Questions from a saved template."""
    tpl = await get_template(db, template_id)
    preview = await preview_saved_template(db, settings, template_id, count=count, seed=seed)

    tax_ids = [uuid.UUID(str(x)) for x in (tpl.taxonomy_node_ids or [])]
    tag_ids = await ensure_tag_ids(db, list(tpl.tag_names or []))

    created_qs: list[Question] = []
    for sample in preview.samples:
        search_txt = extract_search_text(
            sample.stem_blocks, sample.payload_json, sample.solution_blocks
        )
        q = Question(
            id=uuid.uuid4(),
            question_type=tpl.question_type,
            cognitive_level=tpl.cognitive_level,
            status="draft",
            stem_blocks=sample.stem_blocks,
            payload_json=sample.payload_json,
            solution_blocks=sample.solution_blocks,
            default_points=None,
            shuffle_options_locked=False,
            source_label=f"Template: {tpl.name}",
            source_template_id=tpl.id,
            ai_generated=False,
            owner_id=owner_id,
            search_text=search_txt,
        )
        db.add(q)
        await db.flush()
        await replace_question_links(db, q.id, tax_ids, tag_ids)
        db.add(
            QuestionVersion(
                id=uuid.uuid4(),
                question_id=q.id,
                version_number=1,
                snapshot_json=make_question_snapshot(q, tax_ids, tag_ids),
                change_note=f"Sinh từ template '{tpl.name}' (seed={seed}, #{sample.sample_index})",
                created_by=owner_id,
            )
        )
        created_qs.append(q)

    await db.commit()
    hydrated: list[QuestionOut] = await hydrate_questions(
        db, created_qs, profile_code=tpl.validation_profile_code
    )
    return TemplateGenerateQuestionsOut(created_count=len(hydrated), questions=hydrated)

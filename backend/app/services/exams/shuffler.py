"""Deterministic multi-variant exam shuffler preserving lock flags."""

from __future__ import annotations

import random
import uuid
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.exam import Exam
from app.models.exam_variant import ExamVariant
from app.models.question import Question
from app.schemas.exams import ExamDetailOut, ExamVariantsGenerateRequest
from app.services.exams.service import hydrate_exams

_MCQ_KEYS = ["A", "B", "C", "D", "E", "F"]
_TF_KEYS = ["a", "b", "c", "d", "e", "f"]


def _shuffle_preserving_locks(
    indices: list[int], locked: set[int], rng: random.Random
) -> list[int]:
    """Shuffle list positions while keeping indices present in `locked` at fixed slots."""
    unlocked_vals = [idx for pos, idx in enumerate(indices) if pos not in locked]
    rng.shuffle(unlocked_vals)
    u_iter = iter(unlocked_vals)
    result: list[int] = []
    for pos, idx in enumerate(indices):
        if pos in locked:
            result.append(idx)
        else:
            result.append(next(u_iter))
    return result


def build_variant_permutation(
    exam_detail: ExamDetailOut,
    questions_map: dict[uuid.UUID, Question],
    *,
    seed: int,
    shuffle_questions: bool = True,
    shuffle_options: bool = True,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (permutation_json, answer_key_json) reproducibly for a single variant seed."""
    rng = random.Random(seed)
    sections_perm: list[dict[str, Any]] = []
    answer_key_sections: dict[str, Any] = {}
    flat_answers: list[dict[str, Any]] = []

    for sec in exam_detail.sections:
        items = list(sec.items)
        item_indices = list(range(len(items)))
        locked_item_positions = {pos for pos, it in enumerate(items) if it.lock_position}
        if shuffle_questions and len(items) > 1:
            perm_positions = _shuffle_preserving_locks(item_indices, locked_item_positions, rng)
        else:
            perm_positions = item_indices

        sec_item_entries: list[dict[str, Any]] = []
        sec_ans_map: dict[str, Any] = {}

        for new_num, orig_pos in enumerate(perm_positions, start=1):
            ex_item = items[orig_pos]
            q = questions_map.get(ex_item.question_id)
            if q is None:
                continue
            payload = dict(q.payload_json or {})
            entry: dict[str, Any] = {
                "item_id": str(ex_item.id),
                "question_id": str(ex_item.question_id),
                "original_order": orig_pos,
                "new_number": new_num,
                "question_type": q.question_type,
            }

            if q.question_type == "mcq":
                opts = list(payload.get("options") or [])
                opt_indices = list(range(len(opts)))
                locked_opts = {
                    idx for idx, opt in enumerate(opts) if bool(opt.get("lock_position"))
                }
                if shuffle_options and not ex_item.lock_inner_shuffle and len(opts) > 1:
                    perm_opts = _shuffle_preserving_locks(opt_indices, locked_opts, rng)
                else:
                    perm_opts = opt_indices

                key_map: dict[str, str] = {}
                correct_letter = ""
                for new_opt_idx, orig_opt_idx in enumerate(perm_opts):
                    old_key = str(opts[orig_opt_idx].get("key") or _MCQ_KEYS[orig_opt_idx])
                    new_key = (
                        _MCQ_KEYS[new_opt_idx]
                        if new_opt_idx < len(_MCQ_KEYS)
                        else str(new_opt_idx + 1)
                    )
                    key_map[old_key] = new_key
                    if opts[orig_opt_idx].get("is_correct"):
                        correct_letter = new_key
                entry["option_order"] = perm_opts
                entry["option_key_map"] = key_map
                sec_ans_map[str(new_num)] = correct_letter
                flat_answers.append(
                    {
                        "part": sec.part_label,
                        "number": new_num,
                        "type": "mcq",
                        "answer": correct_letter,
                    }
                )

            elif q.question_type == "true_false":
                stmts = list(payload.get("statements") or [])
                stmt_indices = list(range(len(stmts)))
                locked_stmts = {
                    idx for idx, st in enumerate(stmts) if bool(st.get("lock_position"))
                }
                can_shuffle_tf = (
                    shuffle_options
                    and not ex_item.lock_inner_shuffle
                    and not q.shuffle_options_locked
                    and len(stmts) > 1
                )
                if can_shuffle_tf:
                    perm_stmts = _shuffle_preserving_locks(stmt_indices, locked_stmts, rng)
                else:
                    perm_stmts = stmt_indices

                tf_key_map: dict[str, str] = {}
                resolved_tf: dict[str, bool | None] = {}
                for new_st_idx, orig_st_idx in enumerate(perm_stmts):
                    old_k = str(stmts[orig_st_idx].get("key") or _TF_KEYS[orig_st_idx])
                    new_k = (
                        _TF_KEYS[new_st_idx] if new_st_idx < len(_TF_KEYS) else str(new_st_idx + 1)
                    )
                    tf_key_map[old_k] = new_k
                    resolved_tf[new_k] = stmts[orig_st_idx].get("is_true")
                entry["statement_order"] = perm_stmts
                entry["statement_key_map"] = tf_key_map
                sec_ans_map[str(new_num)] = resolved_tf
                summary_str = "".join(
                    "Đ"
                    if resolved_tf.get(k) is True
                    else ("S" if resolved_tf.get(k) is False else "?")
                    for k in resolved_tf
                )
                flat_answers.append(
                    {
                        "part": sec.part_label,
                        "number": new_num,
                        "type": "true_false",
                        "answer": summary_str,
                        "statements": resolved_tf,
                    }
                )

            elif q.question_type == "short_answer":
                ans_disp = str(payload.get("answer_display") or "")
                sec_ans_map[str(new_num)] = ans_disp
                flat_answers.append(
                    {
                        "part": sec.part_label,
                        "number": new_num,
                        "type": "short_answer",
                        "answer": ans_disp,
                    }
                )

            else:
                flat_answers.append(
                    {
                        "part": sec.part_label,
                        "number": new_num,
                        "type": "essay",
                        "answer": "",
                    }
                )

            sec_item_entries.append(entry)

        sections_perm.append(
            {
                "section_id": str(sec.id),
                "part_label": sec.part_label,
                "question_type": sec.question_type,
                "items": sec_item_entries,
            }
        )
        answer_key_sections[sec.part_label] = sec_ans_map

    return (
        {
            "seed": seed,
            "shuffle_questions": shuffle_questions,
            "shuffle_options": shuffle_options,
            "sections": sections_perm,
        },
        {
            "by_part": answer_key_sections,
            "flat": flat_answers,
        },
    )


async def generate_exam_variants(
    db: AsyncSession,
    exam_id: uuid.UUID,
    payload: ExamVariantsGenerateRequest,
) -> list[ExamVariant]:
    """Create shuffled ExamVariant records for an exam."""
    exam = await db.get(Exam, exam_id)
    if exam is None:
        raise NotFoundError("Không tìm thấy đề thi.")

    codes = [c.strip() for c in payload.variant_codes if c.strip()]
    if not codes or len(codes) != len(set(codes)):
        raise ConflictError("Danh sách mã đề không được trống hoặc trùng lặp.")

    exam_detail = (await hydrate_exams(db, [exam]))[0]
    q_ids = {it.question_id for sec in exam_detail.sections for it in sec.items}
    if not q_ids:
        raise BadRequestError(
            "Đề thi chưa có câu hỏi nào được lưu. "
            "Hãy thêm câu hỏi và bấm 'Lưu cấu trúc' trước khi trộn mã đề."
        )

    if payload.replace_existing:
        await db.execute(delete(ExamVariant).where(ExamVariant.exam_id == exam_id))
        await db.flush()
    else:
        existing_codes = set(
            (
                await db.execute(
                    select(ExamVariant.variant_code).where(
                        ExamVariant.exam_id == exam_id,
                        ExamVariant.variant_code.in_(codes),
                    )
                )
            )
            .scalars()
            .all()
        )
        if existing_codes:
            raise ConflictError(f"Mã đề {', '.join(sorted(existing_codes))} đã tồn tại.")

    q_map: dict[uuid.UUID, Question] = {}
    q_res = await db.execute(select(Question).where(Question.id.in_(q_ids)))
    q_map = {q.id: q for q in q_res.scalars().all()}

    variants: list[ExamVariant] = []
    for idx, code in enumerate(codes):
        variant_seed = payload.base_seed + idx
        perm_json, ak_json = build_variant_permutation(
            exam_detail,
            q_map,
            seed=variant_seed,
            shuffle_questions=payload.shuffle_questions,
            shuffle_options=payload.shuffle_options,
        )
        v = ExamVariant(
            id=uuid.uuid4(),
            exam_id=exam_id,
            variant_code=code,
            seed=variant_seed,
            shuffle_questions=payload.shuffle_questions,
            shuffle_options=payload.shuffle_options,
            permutation_json=perm_json,
            answer_key_json=ak_json,
        )
        db.add(v)
        variants.append(v)

    await db.commit()
    for v in variants:
        await db.refresh(v)
    return variants


async def list_exam_variants(db: AsyncSession, exam_id: uuid.UUID) -> list[ExamVariant]:
    if await db.get(Exam, exam_id) is None:
        raise NotFoundError("Không tìm thấy đề thi.")
    res = await db.execute(
        select(ExamVariant)
        .where(ExamVariant.exam_id == exam_id)
        .order_by(ExamVariant.variant_code.asc())
    )
    return list(res.scalars().all())


async def get_exam_variant(
    db: AsyncSession,
    exam_id: uuid.UUID,
    variant_id: uuid.UUID,
) -> ExamVariant:
    v = await db.get(ExamVariant, variant_id)
    if v is None or v.exam_id != exam_id:
        raise NotFoundError("Không tìm thấy mã đề.")
    return v


async def delete_exam_variant(
    db: AsyncSession,
    exam_id: uuid.UUID,
    variant_id: uuid.UUID,
) -> None:
    v = await get_exam_variant(db, exam_id, variant_id)
    await db.delete(v)
    await db.commit()

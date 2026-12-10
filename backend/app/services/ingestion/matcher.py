"""3-way matching engine (Exam Stem <-> Answer Key <-> Solution) + SHA-256 asset dedup."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

from app.services.ingestion.docx_reader import ExtractedImage, read_docx_bytes
from app.services.ingestion.qa_validator import (
    DEFAULT_CV_7991_PROFILE,
    validate_exam_section_points,
    validate_question_draft,
)
from app.services.ingestion.segmenter import (
    SegmentedExamQuestion,
    SegmentedSolutionQuestion,
    extract_answer_keys_from_nodes,
    extract_combined_streams,
    extract_exam_stream,
    extract_solution_stream,
)


@dataclass(slots=True)
class ParsedQuestionDraft:
    item_index: int
    exam_index: int
    part_label: str
    question_number: int
    question_type: str
    cognitive_level: str
    stem_blocks: list[dict[str, Any]]
    payload_json: dict[str, Any]
    solution_blocks: list[dict[str, Any]]
    source_label: str
    match_status: str
    warnings_json: list[dict[str, str]]
    has_ole_object: bool = False
    unsupported_omml_tags: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ParsedImportResult:
    items: list[ParsedQuestionDraft]
    images: dict[str, ExtractedImage]
    drawing_count: int
    omath_count: int
    summary: dict[str, Any]


def _normalize_short_answer(val: str) -> str:
    return val.replace(" ", "").strip()


def _parse_numeric_short(val: str) -> float | None:
    try:
        return float(val.replace(",", ".").strip())
    except ValueError:
        return None


def _reconcile_exam(
    exam_index: int,
    exam_qs: list[SegmentedExamQuestion],
    answer_keys: dict[tuple[str, int], Any],
    sol_qs: list[SegmentedSolutionQuestion],
    profile: dict[str, Any],
    start_item_index: int,
) -> list[ParsedQuestionDraft]:
    sol_map: dict[tuple[str, int], SegmentedSolutionQuestion] = {
        (s.part_label, s.question_number): s for s in sol_qs
    }
    used_sols: set[tuple[str, int]] = set()
    drafts: list[ParsedQuestionDraft] = []
    idx = start_item_index

    exam_keys = {(eq.part_label, eq.question_number) for eq in exam_qs}

    for eq in exam_qs:
        key = (eq.part_label, eq.question_number)
        sol_key = key
        sol = sol_map.get(sol_key)
        if sol is None and eq.question_type == "essay":
            fallback_key = ("I", eq.question_number)
            if fallback_key not in exam_keys:
                cand = sol_map.get(fallback_key)
                if cand is not None:
                    sol = cand
                    sol_key = fallback_key
        if sol is not None:
            used_sols.add(sol_key)
        elif eq.inline_solution is not None:
            sol = eq.inline_solution
        ak_val = answer_keys.get(key)

        payload = copy.deepcopy(eq.payload_json)
        solution_blocks = copy.deepcopy(sol.solution_blocks) if sol else []
        has_ole = eq.has_ole_object or (sol.has_ole_object if sol else False)
        unsupported_tags = list(
            dict.fromkeys(eq.unsupported_omml_tags + (sol.unsupported_omml_tags if sol else []))
        )

        match_status = "matched"

        if eq.question_type == "mcq":
            sol_ans = sol.mcq_correct_key if sol else None
            if ak_val and sol_ans and ak_val != sol_ans:
                match_status = "answer_conflict"
            chosen = ak_val or sol_ans
            if chosen:
                for opt in payload.get("options", []):
                    opt["is_correct"] = opt.get("key") == chosen
            elif any(opt.get("is_correct") for opt in payload.get("options", [])):
                chosen = next(
                    opt.get("key") for opt in payload.get("options", []) if opt.get("is_correct")
                )
            elif sol is None:
                match_status = "missing_answer"
            if sol is None or not solution_blocks:
                if match_status == "matched":
                    match_status = "missing_solution"
            if not chosen and match_status == "matched":
                match_status = "missing_answer"

        elif eq.question_type == "true_false":
            sol_tf = sol.tf_answers if sol else {}
            if isinstance(ak_val, dict) and sol_tf:
                for sk, sval in sol_tf.items():
                    if sk in ak_val and ak_val[sk] != sval:
                        match_status = "answer_conflict"
                        break
            merged_tf: dict[str, bool] = {}
            if sol_tf:
                merged_tf.update(sol_tf)
            if isinstance(ak_val, dict):
                merged_tf.update(ak_val)

            for stmt in payload.get("statements", []):
                sk = stmt.get("key", "")
                if sk in merged_tf:
                    stmt["is_true"] = merged_tf[sk]
                if sol and sk in sol.tf_explanations:
                    stmt["explanation_blocks"] = copy.deepcopy(sol.tf_explanations[sk])

            if any(s.get("is_true") is None for s in payload.get("statements", [])):
                if match_status == "matched":
                    match_status = "missing_answer"
            elif sol is None or not solution_blocks:
                if match_status == "matched":
                    match_status = "missing_solution"

        elif eq.question_type == "short_answer":
            sol_sa = sol.short_answer_display if sol else None
            ak_sa = str(ak_val).strip() if ak_val is not None else None
            if (
                ak_sa
                and sol_sa
                and _normalize_short_answer(ak_sa) != _normalize_short_answer(sol_sa)
            ):
                match_status = "answer_conflict"
            final_sa = ak_sa or sol_sa or ""
            payload["answer_display"] = final_sa
            payload["accepted_values"] = [final_sa] if final_sa else []
            payload["numeric_value"] = _parse_numeric_short(final_sa) if final_sa else None
            if not final_sa:
                if match_status == "matched":
                    match_status = "missing_answer"
            elif sol is None or not solution_blocks:
                if match_status == "matched":
                    match_status = "missing_solution"

        elif eq.question_type == "essay":
            if sol is not None and sol.essay_sub_solutions:
                for sub in payload.get("sub_questions", []):
                    sub_key = str(sub.get("key", "")).lower()
                    if sub_key in sol.essay_sub_solutions:
                        sub["solution_blocks"] = copy.deepcopy(sol.essay_sub_solutions[sub_key])
            if sol is None or not solution_blocks:
                match_status = "missing_solution"

        warnings = validate_question_draft(
            question_type=eq.question_type,
            stem_blocks=eq.stem_blocks,
            payload_json=payload,
            solution_blocks=solution_blocks,
            match_status=match_status,
            has_ole_object=has_ole,
            unsupported_omml_tags=unsupported_tags,
            profile=profile,
        )

        drafts.append(
            ParsedQuestionDraft(
                item_index=idx,
                exam_index=exam_index,
                part_label=eq.part_label,
                question_number=eq.question_number,
                question_type=eq.question_type,
                cognitive_level="th",
                stem_blocks=copy.deepcopy(eq.stem_blocks),
                payload_json=payload,
                solution_blocks=solution_blocks,
                source_label=f"Đề {exam_index} - Phần {eq.part_label} - Câu {eq.question_number}",
                match_status=match_status,
                warnings_json=warnings,
                has_ole_object=has_ole,
                unsupported_omml_tags=unsupported_tags,
            )
        )
        idx += 1

    # Flag orphan solutions (present in solution stream without matching exam question)
    for key, sol in sol_map.items():
        if key in used_sols:
            continue
        orphan_warnings = [
            {
                "code": "ORPHAN_SOLUTION",
                "severity": "warning",
                "message": (
                    f"Lời giải Đề {exam_index} Phần {sol.part_label} Câu {sol.question_number} "
                    "không tìm thấy đề bài tương ứng."
                ),
            }
        ]
        drafts.append(
            ParsedQuestionDraft(
                item_index=idx,
                exam_index=exam_index,
                part_label=sol.part_label,
                question_number=sol.question_number,
                question_type=sol.question_type,
                cognitive_level="th",
                stem_blocks=[],
                payload_json={},
                solution_blocks=copy.deepcopy(sol.solution_blocks),
                source_label=f"Đề {exam_index} - Phần {sol.part_label} - Câu {sol.question_number}",
                match_status="orphan_solution",
                warnings_json=orphan_warnings,
                has_ole_object=sol.has_ole_object,
                unsupported_omml_tags=list(sol.unsupported_omml_tags),
            )
        )
        idx += 1

    return drafts


def _build_summary(
    items: list[ParsedQuestionDraft],
    image_count: int,
    drawing_count: int,
    omath_count: int,
    section_warnings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    by_type: dict[str, int] = {}
    clean = 0
    warn = 0
    for it in items:
        by_type[it.question_type] = by_type.get(it.question_type, 0) + 1
        if it.warnings_json:
            warn += 1
        else:
            clean += 1
    return {
        "total_items": len(items),
        "clean_items": clean,
        "warning_items": warn,
        "by_type": by_type,
        "unique_images": image_count,
        "drawing_count": drawing_count,
        "omath_count": omath_count,
        "section_warnings": section_warnings or [],
    }


def parse_docx_combined(
    docx_bytes: bytes,
    validation_profile: dict[str, Any] | None = None,
    scoring_policy: dict[str, Any] | None = None,
) -> ParsedImportResult:
    """Parse a single combined DOCX (Exam + Answer Keys + Detailed Solutions)."""
    prof = {**DEFAULT_CV_7991_PROFILE, **(validation_profile or {})}
    doc = read_docx_bytes(docx_bytes)
    bundles = extract_combined_streams(doc.nodes)

    all_items: list[ParsedQuestionDraft] = []
    for bundle in bundles:
        exam_qs = extract_exam_stream(bundle.exam_nodes, exam_index=bundle.exam_index)
        ak = extract_answer_keys_from_nodes(bundle.answer_key_nodes)
        sol_qs, embedded_ak = extract_solution_stream(
            bundle.solution_nodes, exam_index=bundle.exam_index
        )
        merged_ak = {**embedded_ak, **ak}
        items = _reconcile_exam(
            bundle.exam_index,
            exam_qs,
            merged_ak,
            sol_qs,
            prof,
            start_item_index=len(all_items),
        )
        all_items.extend(items)

    # Propagate archive-wide embeddings flag if any embeddings exist without inline w:object
    if doc.has_embeddings:
        for it in all_items:
            if not any(w["code"] == "LEGACY_OLE_EQUATION" for w in it.warnings_json):
                it.has_ole_object = True
                it.warnings_json.append(
                    {
                        "code": "LEGACY_OLE_EQUATION",
                        "severity": "warning",
                        "message": "Tài liệu chứa đối tượng nhúng word/embeddings/ (OLE/MathType).",
                    }
                )

    section_warnings = validate_exam_section_points(all_items, scoring_policy)
    summary = _build_summary(
        all_items,
        len(doc.images),
        doc.drawing_count,
        doc.omath_count,
        section_warnings=section_warnings,
    )
    return ParsedImportResult(
        items=all_items,
        images=doc.images,
        drawing_count=doc.drawing_count,
        omath_count=doc.omath_count,
        summary=summary,
    )


def parse_docx_split_pair(
    exam_docx_bytes: bytes,
    solution_docx_bytes: bytes,
    validation_profile: dict[str, Any] | None = None,
    scoring_policy: dict[str, Any] | None = None,
) -> ParsedImportResult:
    """Parse two separate DOCX files: File A (Exam) + File B (Answer Key & Solutions)."""
    prof = {**DEFAULT_CV_7991_PROFILE, **(validation_profile or {})}
    exam_doc = read_docx_bytes(exam_docx_bytes)
    sol_doc = read_docx_bytes(solution_docx_bytes)

    # Merge deduplicated images across both documents
    merged_images = dict(exam_doc.images)
    for sha, img in sol_doc.images.items():
        merged_images.setdefault(sha, img)

    exam_bundles = extract_combined_streams(exam_doc.nodes)
    sol_bundles = extract_combined_streams(sol_doc.nodes)

    sol_by_exam: dict[int, tuple[list[SegmentedSolutionQuestion], dict[tuple[str, int], Any]]] = {}
    for sb in sol_bundles:
        # In a pure solution file, nodes before LỜI GIẢI may sit in exam_nodes or answer_key_nodes
        combined_sol_nodes = sb.exam_nodes + sb.answer_key_nodes + sb.solution_nodes
        ak = extract_answer_keys_from_nodes(combined_sol_nodes)
        sol_qs, emb_ak = extract_solution_stream(combined_sol_nodes, exam_index=sb.exam_index)
        sol_by_exam[sb.exam_index] = (sol_qs, {**emb_ak, **ak})

    all_items: list[ParsedQuestionDraft] = []
    for eb in exam_bundles:
        exam_qs = extract_exam_stream(eb.exam_nodes, exam_index=eb.exam_index)
        sol_qs, merged_ak = sol_by_exam.get(eb.exam_index, ([], {}))
        items = _reconcile_exam(
            eb.exam_index,
            exam_qs,
            merged_ak,
            sol_qs,
            prof,
            start_item_index=len(all_items),
        )
        all_items.extend(items)

    if exam_doc.has_embeddings or sol_doc.has_embeddings:
        for it in all_items:
            if not any(w["code"] == "LEGACY_OLE_EQUATION" for w in it.warnings_json):
                it.has_ole_object = True
                it.warnings_json.append(
                    {
                        "code": "LEGACY_OLE_EQUATION",
                        "severity": "warning",
                        "message": "Tài liệu chứa đối tượng nhúng word/embeddings/ (OLE/MathType).",
                    }
                )

    total_drawings = exam_doc.drawing_count + sol_doc.drawing_count
    total_omath = exam_doc.omath_count + sol_doc.omath_count
    section_warnings = validate_exam_section_points(all_items, scoring_policy)
    summary = _build_summary(
        all_items,
        len(merged_images),
        total_drawings,
        total_omath,
        section_warnings=section_warnings,
    )
    return ParsedImportResult(
        items=all_items,
        images=merged_images,
        drawing_count=total_drawings,
        omath_count=total_omath,
        summary=summary,
    )

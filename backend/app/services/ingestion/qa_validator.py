"""QA Validator for imported or edited questions driven by validation_profile JSON."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

DEFAULT_CV_7991_PROFILE: dict[str, Any] = {
    "code": "cv_7991_thpt",
    "mcq_options_count": 4,
    "true_false_statements_count": 4,
    "short_answer_max_cells": 4,
    "short_answer_decimal_separator": ",",
    "require_solution": True,
    "check_essay_points_sum": True,
}

_SUSPECT_BULLET_RE = re.compile(r"-\s*\[\s*(?:•|∙|\$?\\bullet\$?)\s*\]")
_SUSPECT_LIM_EQ_RE = re.compile(r"\\lim_\{(?:[^{}]|\{[^{}]*\})*\}\s*=")


def _iter_rich_texts(
    stem_blocks: list[dict[str, Any]],
    payload_json: dict[str, Any],
    solution_blocks: list[dict[str, Any]],
) -> list[str]:
    texts: list[str] = []

    def collect(blocks: list[dict[str, Any]]) -> None:
        for b in blocks:
            if b.get("type") == "rich_text" and b.get("text"):
                texts.append(str(b["text"]))

    collect(stem_blocks)
    for opt in payload_json.get("options", []):
        collect(opt.get("blocks", []))
    for stmt in payload_json.get("statements", []):
        collect(stmt.get("blocks", []))
        collect(stmt.get("explanation_blocks", []))
    for sub in payload_json.get("sub_questions", []):
        collect(sub.get("prompt_blocks", []))
        collect(sub.get("solution_blocks", []))
    collect(solution_blocks)
    return texts


def _is_escaped(text: str, idx: int) -> bool:
    """Return True if character at idx is preceded by an odd number of backslashes."""
    backslashes = 0
    pos = idx - 1
    while pos >= 0 and text[pos] == "\\":
        backslashes += 1
        pos -= 1
    return (backslashes % 2) == 1


def _has_unbalanced_latex(text: str) -> bool:
    i = 0
    n = len(text)
    math_spans: list[str] = []
    while i < n:
        if text[i] == "$" and not _is_escaped(text, i):
            is_disp = i + 1 < n and text[i + 1] == "$"
            step = 2 if is_disp else 1
            start = i + step
            j = start
            found_end = -1
            while j < n:
                if text[j] == "$" and not _is_escaped(text, j):
                    if is_disp:
                        if j + 1 < n and text[j + 1] == "$":
                            found_end = j
                            break
                    else:
                        found_end = j
                        break
                j += 1
            if found_end == -1:
                return True
            math_spans.append(text[start:found_end])
            i = found_end + step
        else:
            i += 1

    for span in math_spans:
        depth = 0
        for idx, ch in enumerate(span):
            if ch == "{" and not _is_escaped(span, idx):
                depth += 1
            elif ch == "}" and not _is_escaped(span, idx):
                depth -= 1
                if depth < 0:
                    return True
        if depth != 0:
            return True
    return False


def validate_question_draft(
    *,
    question_type: str,
    stem_blocks: list[dict[str, Any]],
    payload_json: dict[str, Any],
    solution_blocks: list[dict[str, Any]],
    match_status: str = "matched",
    default_points: float | None = None,
    has_ole_object: bool = False,
    unsupported_omml_tags: list[str] | None = None,
    profile: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Run profile-driven QA validation checks (zero AI required)."""
    prof = {**DEFAULT_CV_7991_PROFILE, **(profile or {})}
    warnings: list[dict[str, str]] = []

    def add(code: str, severity: str, message: str) -> None:
        warnings.append({"code": code, "severity": severity, "message": message})

    if has_ole_object:
        add(
            "LEGACY_OLE_EQUATION",
            "warning",
            "Phát hiện công thức MathType/OLE cũ (<w:object>), cần kiểm tra hoặc gõ lại LaTeX.",
        )

    if unsupported_omml_tags:
        add(
            "OMML_UNSUPPORTED_TAG",
            "warning",
            f"Gặp thẻ OMML chưa hỗ trợ đầy đủ: {', '.join(unsupported_omml_tags)}.",
        )

    if match_status == "answer_conflict":
        add(
            "ANSWER_MISMATCH",
            "error",
            "Đáp án giữa bảng đáp án nhanh và phần lời giải chi tiết không khớp nhau.",
        )

    # Question-type structural & answer checks
    if question_type == "mcq":
        options = payload_json.get("options", [])
        expected_opts = int(prof.get("mcq_options_count", 4))
        if len(options) < expected_opts or any(not o.get("blocks") for o in options):
            add(
                "MISSING_OPTIONS",
                "error",
                f"Câu trắc nghiệm cần đủ {expected_opts} phương án có nội dung.",
            )
        correct_count = sum(1 for o in options if o.get("is_correct"))
        if correct_count != 1:
            add(
                "MISSING_ANSWER",
                "error",
                "Câu trắc nghiệm phải có đúng 1 phương án được đánh dấu đúng.",
            )

    elif question_type == "true_false":
        stmts = payload_json.get("statements", [])
        expected_stmts = int(prof.get("true_false_statements_count", 4))
        if len(stmts) < expected_stmts or any(not s.get("blocks") for s in stmts):
            add(
                "MISSING_OPTIONS",
                "error",
                f"Câu Đúng/Sai cần đủ {expected_stmts} mệnh đề có nội dung.",
            )
        if any(s.get("is_true") is None for s in stmts):
            add(
                "MISSING_ANSWER",
                "error",
                "Có mệnh đề Đúng/Sai chưa xác định đáp án Đúng/Sai.",
            )

    elif question_type == "short_answer":
        ans = str(payload_json.get("answer_display", "")).strip()
        if not ans:
            add("MISSING_ANSWER", "error", "Câu trả lời ngắn chưa có đáp số.")
        else:
            max_cells = payload_json.get("max_cells_override")
            if max_cells is None:
                max_cells = prof.get("short_answer_max_cells")
            if max_cells is not None and len(ans) > int(max_cells):
                add(
                    "SHORT_ANSWER_TOO_LONG",
                    "warning",
                    f"Đáp số '{ans}' dài {len(ans)} ký tự, vượt {max_cells} ô của profile.",
                )

            expected_sep = payload_json.get("decimal_separator") or prof.get(
                "short_answer_decimal_separator"
            )
            if expected_sep == "," and re.search(r"\d\.\d", ans):
                add(
                    "SHORT_ANSWER_DECIMAL_SEP",
                    "warning",
                    f"Đáp số '{ans}' dùng dấu '.' thay vì dấu ',' theo chuẩn hồ sơ.",
                )
            elif expected_sep == "." and re.search(r"\d,\d", ans):
                add(
                    "SHORT_ANSWER_DECIMAL_SEP",
                    "warning",
                    f"Đáp số '{ans}' dùng dấu ',' thay vì dấu '.' theo chuẩn hồ sơ.",
                )

    elif question_type == "essay":
        subs = payload_json.get("sub_questions", [])
        if prof.get("check_essay_points_sum", True) and subs:
            pts_list = [s.get("points") for s in subs if s.get("points") is not None]
            if pts_list and len(pts_list) != len(subs):
                add(
                    "ESSAY_POINTS_MISMATCH",
                    "warning",
                    "Một số ý tự luận có ghi điểm nhưng ý khác lại thiếu điểm.",
                )
            elif pts_list and default_points is not None:
                total_sub = sum(float(p) for p in pts_list)
                if abs(total_sub - float(default_points)) > 1e-4:
                    add(
                        "ESSAY_POINTS_MISMATCH",
                        "warning",
                        f"Tổng điểm các ý ({total_sub}) không khớp điểm câu ({default_points}).",
                    )

    if prof.get("require_solution", True):
        has_sol = bool(solution_blocks)
        if question_type == "true_false" and not has_sol:
            has_sol = any(
                bool(s.get("explanation_blocks")) for s in payload_json.get("statements", [])
            )
        if not has_sol or match_status == "missing_solution":
            add("MISSING_SOLUTION", "warning", "Câu hỏi chưa có lời giải chi tiết.")

    # LaTeX brace balance & suspect tokens across all rich_text blocks
    all_texts = _iter_rich_texts(stem_blocks, payload_json, solution_blocks)
    if any(_has_unbalanced_latex(t) for t in all_texts):
        add(
            "LATEX_UNBALANCED_BRACES",
            "error",
            "Phát hiện dấu ngoặc nhọn '{ }' hoặc dấu '$' trong công thức LaTeX không cân bằng.",
        )

    suspect_reasons: list[str] = []
    if any(_SUSPECT_BULLET_RE.search(t) for t in all_texts):
        suspect_reasons.append("sót ký tự '- [•]'")
    if any(_SUSPECT_LIM_EQ_RE.search(t) for t in all_texts):
        suspect_reasons.append("dư dấu '=' sau \\lim_{...}")
    if suspect_reasons:
        add(
            "LATEX_SUSPECT_TOKEN",
            "warning",
            f"Phát hiện lỗi trình bày/cú pháp: {'; '.join(suspect_reasons)}.",
        )

    return warnings


def _item_field(item: Any, name: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(name, default)
    return getattr(item, name, default)


def validate_exam_section_points(
    items: Sequence[Any],
    scoring_policy: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Validate per-exam section points against blueprint scoring_policy_json."""
    if not scoring_policy or not items:
        return []

    by_exam: dict[int, list[Any]] = {}
    for it in items:
        if _item_field(it, "match_status") == "orphan_solution":
            continue
        exam_idx = int(_item_field(it, "exam_index", 1) or 1)
        by_exam.setdefault(exam_idx, []).append(it)

    warnings: list[dict[str, Any]] = []
    essay_policy = scoring_policy.get("essay")
    target_essay = (
        float(essay_policy["section_total_points"])
        if isinstance(essay_policy, dict) and essay_policy.get("section_total_points") is not None
        else None
    )

    for exam_idx in sorted(by_exam):
        exam_items = by_exam[exam_idx]
        if target_essay is not None:
            essay_items = [it for it in exam_items if _item_field(it, "question_type") == "essay"]
            if essay_items:
                essay_points: list[float] = []
                missing_some = False
                for it in essay_items:
                    dp = _item_field(it, "default_points")
                    if dp is not None:
                        essay_points.append(float(dp))
                        continue
                    payload = _item_field(it, "payload_json") or {}
                    subs = payload.get("sub_questions", [])
                    sub_pts = [
                        float(s["points"])
                        for s in subs
                        if isinstance(s, dict) and s.get("points") is not None
                    ]
                    if sub_pts:
                        essay_points.append(sum(sub_pts))
                    else:
                        missing_some = True

                if essay_points:
                    total_essay = sum(essay_points)
                    if missing_some:
                        warnings.append(
                            {
                                "code": "ESSAY_SECTION_POINTS_MISMATCH",
                                "severity": "warning",
                                "exam_index": exam_idx,
                                "message": (
                                    f"Đề {exam_idx}: Một số câu tự luận thiếu điểm chi tiết "
                                    f"(tổng hiện có {total_essay:g}/{target_essay:g} điểm)."
                                ),
                            }
                        )
                    elif abs(total_essay - target_essay) > 1e-4:
                        warnings.append(
                            {
                                "code": "ESSAY_SECTION_POINTS_MISMATCH",
                                "severity": "warning",
                                "exam_index": exam_idx,
                                "message": (
                                    f"Đề {exam_idx}: Tổng điểm phần Tự luận ({total_essay:g}) "
                                    f"không khớp mục tiêu ({target_essay:g})."
                                ),
                            }
                        )

        for it in exam_items:
            qtype = _item_field(it, "question_type")
            dp = _item_field(it, "default_points")
            if dp is None or qtype == "essay":
                continue
            policy_entry = scoring_policy.get(qtype)
            if not isinstance(policy_entry, dict):
                continue
            expected = (
                policy_entry.get("max_points")
                if qtype == "true_false"
                else policy_entry.get("points_per_question")
            )
            if expected is not None and abs(float(dp) - float(expected)) > 1e-4:
                warnings.append(
                    {
                        "code": "SECTION_POINTS_POLICY_MISMATCH",
                        "severity": "warning",
                        "exam_index": exam_idx,
                        "message": (
                            f"Đề {exam_idx}: Câu {qtype} có điểm {float(dp):g} "
                            f"khác chính sách {float(expected):g}."
                        ),
                    }
                )

    return warnings

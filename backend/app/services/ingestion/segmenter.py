"""DOCX 2-stream segmenter: parses exam stems and detailed solutions from ordered XML nodes."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.services.ingestion.docx_reader import ParagraphNode, TableNode
from app.services.ingestion.table_classifier import ClassifiedTable, classify_table

_DECOR_PREFIX = r"(?:[»►▶•❖◆▪☞✍✓✔\-–—\*]+\s*)?"
_PART_RE = re.compile(r"^PHẦN\s+(IV|III|II|I|4|3|2|1|A|B|C|D)\b(.*)$", re.IGNORECASE)
_ARABIC_TO_ROMAN = {"1": "I", "2": "II", "3": "III", "4": "IV"}
_ALT_ESSAY_HDR_RE = re.compile(
    r"^(?:(?:(?:PHẦN|MỤC)\s+)?(?:[IVX]+\.?|[A-D]\.?|\d+[\.\)])\s*)?"
    r"(?:TỰ\s*LUẬN|PHẦN\s+TỰ\s*LUẬN|BÀI\s+TẬP\s+TỰ\s*LUẬN)\b",
    re.IGNORECASE,
)
_TOAN_TU_TAM_PART_RE = re.compile(
    rf"^{_DECOR_PREFIX}([A-D])\.\s*(?:Câu\s+hỏi\s*[–\-]\s*)?"
    r"(Trả\s+lời\s+trắc\s+nghiệm|Trả\s+lời\s+đúng\s*/?\s*sai|Trả\s+lời\s+ngắn|Tự\s+luận)\b",
    re.IGNORECASE,
)
_QUESTION_RE = re.compile(
    rf"^{_DECOR_PREFIX}(?:Câu|Bài)\s+(\d+)\s*(?:(?:\(\s*\d+(?:[.,]\d+)?\s*điểm\s*\)\s*[\.:]?)|[\.:])\s*(.*)$",
    re.IGNORECASE,
)
_BAI_PREFIX_RE = re.compile(
    rf"^{_DECOR_PREFIX}Bài\s+\d+\s*(?:[\.:]|\(\s*\d+(?:[.,]\d+)?\s*điểm\s*\))",
    re.IGNORECASE,
)
_SUBQ_RE = re.compile(r"^\s*(?:\(([a-d])\)|([a-d])\))\s*(.*)$")
_ESSAY_SUBQ_RE = re.compile(r"^\s*(?:([a-f])\)\s*|([a-f])\.\s+|(\d+)[\)\.]\s+)(.*)$")
_ESSAY_POINTS_START_RE = re.compile(r"^\(\s*(\d+(?:[.,]\d+)?)\s*điểm\s*\)\s*", re.IGNORECASE)
_ESSAY_POINTS_RE = re.compile(r"\(\s*(\d+(?:[.,]\d+)?)\s*điểm\s*\)\s*\.?\s*$", re.IGNORECASE)


def detect_part_header(plain: str) -> str | None:
    """Return canonical part label ('I'|'II'|'III'|'IV') for Vietnamese section headers."""
    text = plain.strip()
    if not text:
        return None
    m_ttt = _TOAN_TU_TAM_PART_RE.match(text)
    if m_ttt:
        letter = m_ttt.group(1).upper()
        return {"A": "I", "B": "II", "C": "III", "D": "IV"}.get(letter)
    if (
        len(text) <= 90
        and "$" not in text
        and re.search(r"\bTỰ\s*LUẬN\b", text, re.IGNORECASE)
        and (
            _ALT_ESSAY_HDR_RE.match(text)
            or re.match(r"^(?:PHẦN|MỤC|B\.|II\.?|IV\.?|4\.?|TỰ\s*LUẬN)\b", text, re.IGNORECASE)
        )
    ):
        return "IV"
    m_part = _PART_RE.match(text)
    if not m_part:
        return None
    raw = m_part.group(1).upper()
    rest = (m_part.group(2) or "").upper()
    if "TỰ LUẬN" in rest or "TU LUAN" in rest:
        return "IV"
    if raw in _ARABIC_TO_ROMAN:
        return _ARABIC_TO_ROMAN[raw]
    return {"A": "I", "B": "II", "C": "III", "D": "IV"}.get(raw, raw)


def _extract_essay_sub_prompt_and_points(raw: str) -> tuple[str, float | None]:
    """Extract optional leading or trailing '(X điểm)' from an essay prompt line."""
    text = raw.strip()
    pts: float | None = None
    m_start = _ESSAY_POINTS_START_RE.match(text)
    if m_start:
        pts = float(m_start.group(1).replace(",", "."))
        text = text[m_start.end() :].strip()
    else:
        m_end = _ESSAY_POINTS_RE.search(text)
        if m_end:
            pts = float(m_end.group(1).replace(",", "."))
            text = text[: m_end.start()].strip()
    return text, pts


_ANSWER_KEY_HDR_RE = re.compile(
    r"^(?:ĐÁP\s*ÁN(?:\s+ĐỀ\s*SỐ\s*(\d+))?|Đáp\s+án\s+đề\s+số\s*(\d+))\s*$"
)
_SOLUTION_HDR_RE = re.compile(
    r"^(?:LỜI\s*GIẢI(?:\s+CHI\s*TIẾT)?(?:\s+ĐỀ\s*SỐ\s*(\d+))?|"
    r"[Ll]ời\s+giải\s+chi\s+tiết(?:\s+(?:ĐỀ\s*SỐ|đề\s*số)\s*(\d+))?)\s*$"
)
_EXAM_PARA_HDR_RE = re.compile(r"^ĐỀ\s*SỐ\s*(\d+)\b", re.IGNORECASE)
_END_MARKER_RE = re.compile(r"^[\s\-—–]*(?:HẾT|HẾT\s*ĐỀ)[\s\-—–]*$", re.IGNORECASE)
_STUDENT_INFO_RE = re.compile(r"^Họ\s*và\s*tên\s*:", re.IGNORECASE)
_SHORT_ANS_LINE_RE = re.compile(
    rf"^\s*{_DECOR_PREFIX}(?:Đáp\s*số|Trả\s*lời)\s*:\s*(.+)$", re.IGNORECASE
)
_SOLUTION_START_RE = re.compile(rf"^\s*{_DECOR_PREFIX}Lời\s*giải\s*[\.:]?\s*(.*)$", re.IGNORECASE)
_CHOOSE_ANS_RE = re.compile(rf"(?:{_DECOR_PREFIX}Chọn|Đáp\s*án)\s*:?\s*([A-D])\b", re.IGNORECASE)
_TF_CHOOSE_RE = re.compile(rf"^\s*{_DECOR_PREFIX}Chọn\s+(ĐÚNG|SAI)\b", re.IGNORECASE)

_PART_TO_TYPE = {
    "I": "mcq",
    "II": "true_false",
    "III": "short_answer",
    "IV": "essay",
}


@dataclass(slots=True)
class SegmentedExamQuestion:
    exam_index: int
    part_label: str
    question_number: int
    question_type: str
    stem_blocks: list[dict[str, Any]] = field(default_factory=list)
    payload_json: dict[str, Any] = field(default_factory=dict)
    has_ole_object: bool = False
    unsupported_omml_tags: list[str] = field(default_factory=list)
    inline_solution: SegmentedSolutionQuestion | None = None


@dataclass(slots=True)
class SegmentedSolutionQuestion:
    exam_index: int
    part_label: str
    question_number: int
    question_type: str
    mcq_correct_key: str | None = None
    tf_answers: dict[str, bool] = field(default_factory=dict)
    tf_explanations: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    short_answer_display: str | None = None
    essay_sub_solutions: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    solution_blocks: list[dict[str, Any]] = field(default_factory=list)
    has_ole_object: bool = False
    unsupported_omml_tags: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ExamStreamBundle:
    exam_index: int
    exam_nodes: list[ParagraphNode | TableNode] = field(default_factory=list)
    answer_key_nodes: list[ParagraphNode | TableNode] = field(default_factory=list)
    solution_nodes: list[ParagraphNode | TableNode] = field(default_factory=list)


def _figure_ref_block(sha256: str) -> dict[str, Any]:
    return {
        "type": "figure_ref",
        "asset_id": None,
        "asset_sha256": sha256,
        "placement": "center",
        "width_cm": None,
        "width_ratio": None,
        "caption": "",
    }


def _para_to_blocks(p: ParagraphNode, *, text_override: str | None = None) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    txt = (p.text if text_override is None else text_override).strip()
    if txt:
        blocks.append({"type": "rich_text", "text": txt})
    for sha in p.image_sha256s:
        blocks.append(_figure_ref_block(sha))
    return blocks


def _table_to_block(tbl: TableNode) -> tuple[ClassifiedTable, dict[str, Any] | None]:
    classified = classify_table(tbl)
    return classified, classified.block


def _split_mcq_options_from_text(text: str) -> list[tuple[str, str]]:
    """Split 'A. ... B. ... C. ... D. ...' cleanly without breaking inside $...$ math."""
    markers: list[tuple[int, int, str]] = []
    n = len(text)
    in_math = False
    i = 0
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "$":
            if i + 1 < n and text[i + 1] == "$":
                in_math = not in_math
                i += 2
            else:
                in_math = not in_math
                i += 1
            continue

        if not in_math and ch in "ABCD" and i + 1 < n and text[i + 1] == ".":
            prev_ok = i == 0 or text[i - 1] in "\t\n" or (i >= 2 and text[i - 2 : i] == "  ")
            if prev_ok:
                end_marker = i + 2
                while end_marker < n and text[end_marker] == " ":
                    end_marker += 1
                markers.append((i, end_marker, ch))
        i += 1

    if not markers:
        return []

    out: list[tuple[str, str]] = []
    for idx, (_start, content_start, key) in enumerate(markers):
        content_end = markers[idx + 1][0] if idx + 1 < len(markers) else n
        val = text[content_start:content_end].strip()
        out.append((key, val))
    return out


def _detect_highlighted_mcq_key(p: ParagraphNode) -> str | None:
    for seg in p.segments:
        if seg.kind == "text" and seg.is_highlighted:
            m = re.match(r"^\s*([A-D])\.", seg.text)
            if m:
                return m.group(1)
    # Fallback: highlighted text chunk starting with A./B./C./D.
    for ht in p.highlighted_texts:
        m = re.match(r"^([A-D])\.", ht.strip())
        if m:
            return m.group(1)
    return None


def _strip_tf_badge(raw_text: str) -> tuple[str, bool | None]:
    """Strip trailing 'Đúng' / 'Sai' badge from solution statement line."""
    m = re.search(r"(?:\t|\s{2,})(Đúng|Sai)\s*$", raw_text, re.IGNORECASE)
    if not m:
        return raw_text.strip(), None
    label = m.group(1).lower()
    clean = raw_text[: m.start()].strip()
    return clean, (label == "đúng")


def _unwrap_single_cell_tables(
    nodes: list[ParagraphNode | TableNode],
) -> list[ParagraphNode | TableNode]:
    """Unwrap 1x1 layout/banner Word tables (section headers, Chọn D badges) into paragraphs."""
    out: list[ParagraphNode | TableNode] = []
    for node in nodes:
        if isinstance(node, TableNode) and len(node.rows) == 1 and len(node.rows[0]) == 1:
            out.extend(node.rows[0][0].paragraphs)
        else:
            out.append(node)
    return out


def extract_combined_streams(nodes: list[ParagraphNode | TableNode]) -> list[ExamStreamBundle]:
    """Split a combined DOCX node stream into per-exam (exam, answer_key, solution) bundles."""
    nodes = _unwrap_single_cell_tables(nodes)
    bundles: dict[int, ExamStreamBundle] = {}
    current_exam = 1
    current_stream = "exam"
    saw_question_in_exam = False

    def ensure_bundle(idx: int) -> ExamStreamBundle:
        if idx not in bundles:
            bundles[idx] = ExamStreamBundle(exam_index=idx)
        return bundles[idx]

    for node in nodes:
        if isinstance(node, TableNode):
            classified = classify_table(node)
            if classified.kind == "exam_header" and classified.exam_index is not None:
                current_exam = classified.exam_index
                current_stream = "exam"
                saw_question_in_exam = False
                ensure_bundle(current_exam)
                continue
        elif isinstance(node, ParagraphNode):
            plain = node.plain_text.strip()
            m_ex = _EXAM_PARA_HDR_RE.match(plain)
            if m_ex:
                current_exam = int(m_ex.group(1))
                current_stream = "exam"
                saw_question_in_exam = False
                ensure_bundle(current_exam)
                continue
            m_ak = _ANSWER_KEY_HDR_RE.match(plain)
            if m_ak:
                ak_num = m_ak.group(1) or m_ak.group(2)
                if ak_num:
                    current_exam = int(ak_num)
                current_stream = "answer_key"
                ensure_bundle(current_exam)
                continue
            m_sol = _SOLUTION_HDR_RE.match(plain)
            if m_sol:
                # Only switch to separate solution stream if questions already appeared earlier
                # (skip top banners like "PHẦN LỜI GIẢI CHI TIẾT" in inline-solution DOCXs)
                if saw_question_in_exam:
                    sol_num = m_sol.group(1) or m_sol.group(2)
                    if sol_num:
                        current_exam = int(sol_num)
                    current_stream = "solution"
                    ensure_bundle(current_exam)
                continue
            m_q_chk = _QUESTION_RE.match(plain)
            if m_q_chk:
                tail_chk = m_q_chk.group(2).strip()
                if current_stream == "answer_key" and not re.match(
                    r"^(?:[A-D]\s*$|Đáp\s*(?:án|số)\s*:)", tail_chk, re.IGNORECASE
                ):
                    current_stream = "exam"
                saw_question_in_exam = True

        bundle = ensure_bundle(current_exam)
        if current_stream == "exam":
            bundle.exam_nodes.append(node)
        elif current_stream == "answer_key":
            bundle.answer_key_nodes.append(node)
        else:
            bundle.solution_nodes.append(node)

    return [bundles[k] for k in sorted(bundles)]


def extract_answer_keys_from_nodes(
    nodes: list[ParagraphNode | TableNode],
) -> dict[tuple[str, int], Any]:
    """Extract quick answer keys keyed by (part_label, question_number)."""
    keys: dict[tuple[str, int], Any] = {}
    current_part = "I"

    for node in nodes:
        if isinstance(node, ParagraphNode):
            plain = node.plain_text.strip()
            detected_part = detect_part_header(plain)
            if detected_part:
                current_part = detected_part
        elif isinstance(node, TableNode):
            classified = classify_table(node)
            if classified.kind == "answer_key_mcq":
                for q_num, val in classified.answers.items():
                    keys[("I", q_num)] = val
            elif classified.kind == "answer_key_tf":
                for q_num, val in classified.answers.items():
                    keys[("II", q_num)] = val
            elif classified.kind == "answer_key_short":
                for q_num, val in classified.answers.items():
                    keys[("III", q_num)] = val
            elif classified.kind == "generic_table" and current_part in ("I", "II", "III"):
                # Keep graceful fallback ignored if not an answer key
                pass
    return keys


def extract_exam_stream(
    nodes: list[ParagraphNode | TableNode],
    exam_index: int = 1,
) -> list[SegmentedExamQuestion]:
    """Parse exam question stems, tables, figures, options, statements, and essay sub-questions."""
    nodes = _unwrap_single_cell_tables(nodes)
    questions: list[SegmentedExamQuestion] = []
    current_part: str | None = None
    current_q: SegmentedExamQuestion | None = None
    in_options_or_subs = False
    in_inline_solution = False
    inline_tf_stmt_key: str | None = None
    inline_essay_sub_key: str | None = None
    current_sub_idx: int | None = None
    q_started_with_bai = False
    q_had_explicit_part = False
    q_header_has_points = False

    def _ingest_inline_solution_para(sol: SegmentedSolutionQuestion, node: ParagraphNode) -> None:
        nonlocal inline_tf_stmt_key, inline_essay_sub_key
        plain_p = node.plain_text.strip()
        rendered_p = node.text.strip()

        if sol.question_type == "mcq":
            m_choose = _CHOOSE_ANS_RE.search(plain_p)
            if m_choose:
                sol.mcq_correct_key = m_choose.group(1).upper()

        if sol.question_type == "short_answer":
            m_sa = _SHORT_ANS_LINE_RE.match(plain_p)
            if m_sa:
                sol.short_answer_display = re.sub(r"\s+", "", m_sa.group(1))

        blocks_p = _para_to_blocks(node)
        sol.solution_blocks.extend(blocks_p)

        if sol.question_type == "true_false":
            m_sub = _SUBQ_RE.match(rendered_p)
            if m_sub:
                inline_tf_stmt_key = (m_sub.group(1) or m_sub.group(2)).lower()
                sub_text = m_sub.group(3).strip()
                sol.tf_explanations.setdefault(inline_tf_stmt_key, []).extend(
                    _para_to_blocks(node, text_override=sub_text)
                )
                return
            m_tf_ans = _TF_CHOOSE_RE.match(plain_p)
            if m_tf_ans and inline_tf_stmt_key is not None:
                sol.tf_answers[inline_tf_stmt_key] = m_tf_ans.group(1).lower() == "đúng"
            if inline_tf_stmt_key is not None:
                sol.tf_explanations.setdefault(inline_tf_stmt_key, []).extend(blocks_p)
        elif sol.question_type in ("essay", "mcq"):
            m_sub = _ESSAY_SUBQ_RE.match(rendered_p)
            if m_sub:
                inline_essay_sub_key = (m_sub.group(1) or m_sub.group(2) or m_sub.group(3)).lower()
                sub_text = m_sub.group(4).strip()
                sol.essay_sub_solutions.setdefault(inline_essay_sub_key, []).extend(
                    _para_to_blocks(node, text_override=sub_text)
                )
            elif inline_essay_sub_key is not None:
                sol.essay_sub_solutions.setdefault(inline_essay_sub_key, []).extend(blocks_p)

    def _maybe_reclassify_as_essay(q: SegmentedExamQuestion) -> None:
        if q.question_type != "mcq" or q.payload_json.get("options"):
            return
        has_sub_lines = any(
            b.get("type") == "rich_text" and bool(_ESSAY_SUBQ_RE.match(str(b.get("text", ""))))
            for b in q.stem_blocks
        )
        has_points = q_header_has_points or any(
            b.get("type") == "rich_text"
            and bool(
                _ESSAY_POINTS_START_RE.match(str(b.get("text", "")).strip())
                or _ESSAY_POINTS_RE.search(str(b.get("text", "")).strip())
            )
            for b in q.stem_blocks
        )
        if not (q_started_with_bai or (not q_had_explicit_part and (has_sub_lines or has_points))):
            return

        q.question_type = "essay"
        q.part_label = "IV"
        new_stem: list[dict[str, Any]] = []
        sub_questions: list[dict[str, Any]] = []
        for blk in q.stem_blocks:
            if blk.get("type") == "rich_text":
                txt = str(blk.get("text", ""))
                m_sub = _ESSAY_SUBQ_RE.match(txt)
                if m_sub:
                    sub_key = (m_sub.group(1) or m_sub.group(2) or m_sub.group(3)).lower()
                    raw_prompt = m_sub.group(4).strip()
                    clean_prompt, pts = _extract_essay_sub_prompt_and_points(raw_prompt)
                    sub_questions.append(
                        {
                            "key": sub_key,
                            "prompt_blocks": [{"type": "rich_text", "text": clean_prompt}]
                            if clean_prompt
                            else [],
                            "points": pts,
                            "solution_blocks": [],
                            "rubric_notes": "",
                        }
                    )
                    continue
            if sub_questions:
                sub_questions[-1]["prompt_blocks"].append(blk)
            else:
                new_stem.append(blk)
        q.stem_blocks = new_stem
        q.payload_json = {"sub_questions": sub_questions}

    def flush_question() -> None:
        nonlocal \
            current_q, \
            in_options_or_subs, \
            in_inline_solution, \
            inline_tf_stmt_key, \
            inline_essay_sub_key, \
            current_sub_idx
        nonlocal q_started_with_bai, q_had_explicit_part, q_header_has_points
        if current_q is not None:
            _maybe_reclassify_as_essay(current_q)
            questions.append(current_q)
        current_q = None
        in_options_or_subs = False
        in_inline_solution = False
        inline_tf_stmt_key = None
        inline_essay_sub_key = None
        current_sub_idx = None
        q_started_with_bai = False
        q_had_explicit_part = False
        q_header_has_points = False

    for node in nodes:
        if isinstance(node, TableNode):
            classified, block = _table_to_block(node)
            if classified.kind == "exam_header":
                continue
            if current_q is not None:
                if in_inline_solution and current_q.inline_solution is not None:
                    if block is not None:
                        current_q.inline_solution.solution_blocks.append(block)
                    continue
                if (
                    classified.kind == "tf_statements_table"
                    and current_q.question_type == "true_false"
                ):
                    current_q.payload_json["statements"].extend(classified.statements)
                    in_options_or_subs = True
                    continue
                if classified.kind == "mcq_options_table" and current_q.question_type == "mcq":
                    current_q.payload_json["options"].extend(classified.mcq_options)
                    in_options_or_subs = True
                    continue
                if block is not None:
                    if current_q.question_type == "essay" and current_sub_idx is not None:
                        current_q.payload_json["sub_questions"][current_sub_idx][
                            "prompt_blocks"
                        ].append(block)
                    else:
                        current_q.stem_blocks.append(block)
            continue

        plain = node.plain_text.strip()
        if not plain and not node.image_sha256s and not node.has_ole_object:
            continue
        if _END_MARKER_RE.match(plain) or _STUDENT_INFO_RE.match(plain):
            continue
        if _EXAM_PARA_HDR_RE.match(plain):
            continue

        detected_part = detect_part_header(plain)
        if detected_part:
            flush_question()
            current_part = detected_part
            continue

        m_q = _QUESTION_RE.match(plain)
        if m_q:
            flush_question()
            part = current_part or "I"
            q_type = _PART_TO_TYPE.get(part, "mcq")
            q_num = int(m_q.group(1))
            q_started_with_bai = bool(_BAI_PREFIX_RE.match(plain))
            q_had_explicit_part = current_part is not None
            q_prefix = plain[: len(plain) - len(m_q.group(2))]
            q_header_has_points = bool(
                re.search(r"\(\s*\d+(?:[.,]\d+)?\s*điểm\s*\)", q_prefix, re.IGNORECASE)
            )
            # Extract inline stem remainder from rendered text (preserving $...$ math)
            rendered = node.text.strip()
            m_q_rendered = _QUESTION_RE.match(rendered)
            stem_tail = m_q_rendered.group(2).strip() if m_q_rendered else m_q.group(2).strip()

            payload: dict[str, Any]
            if q_type == "mcq":
                payload = {"options": []}
            elif q_type == "true_false":
                payload = {"statements": []}
            elif q_type == "short_answer":
                payload = {"answer_display": "", "accepted_values": []}
            else:
                payload = {"sub_questions": []}

            current_q = SegmentedExamQuestion(
                exam_index=exam_index,
                part_label=part,
                question_number=q_num,
                question_type=q_type,
                stem_blocks=[],
                payload_json=payload,
                has_ole_object=node.has_ole_object,
                unsupported_omml_tags=list(node.unsupported_omml_tags),
            )
            # Check if stem_tail itself already contains options (rare)
            if q_type == "mcq":
                inline_opts = _split_mcq_options_from_text(stem_tail)
                if inline_opts and stem_tail.lstrip().startswith("A."):
                    for k, val in inline_opts:
                        current_q.payload_json["options"].append(
                            {
                                "key": k,
                                "blocks": [{"type": "rich_text", "text": val}] if val else [],
                                "is_correct": False,
                                "lock_position": False,
                            }
                        )
                    in_options_or_subs = True
                else:
                    current_q.stem_blocks.extend(_para_to_blocks(node, text_override=stem_tail))
            else:
                current_q.stem_blocks.extend(_para_to_blocks(node, text_override=stem_tail))
            continue

        if current_q is None:
            continue

        if node.has_ole_object:
            current_q.has_ole_object = True
        for utag in node.unsupported_omml_tags:
            if utag not in current_q.unsupported_omml_tags:
                current_q.unsupported_omml_tags.append(utag)

        rendered = node.text.strip()

        if not in_inline_solution:
            m_sol_start = _SOLUTION_START_RE.match(plain)
            if m_sol_start or (
                current_q.question_type == "short_answer" and _SHORT_ANS_LINE_RE.match(plain)
            ):
                in_inline_solution = True
                inline_sol = SegmentedSolutionQuestion(
                    exam_index=exam_index,
                    part_label=current_q.part_label,
                    question_number=current_q.question_number,
                    question_type=current_q.question_type,
                )
                current_q.inline_solution = inline_sol
                if m_sol_start:
                    m_sol_r = _SOLUTION_START_RE.match(rendered)
                    tail_r = m_sol_r.group(1).strip() if m_sol_r else m_sol_start.group(1).strip()
                    if tail_r or node.image_sha256s:
                        tail_node = ParagraphNode(
                            segments=node.segments,
                            text=tail_r,
                            plain_text=m_sol_start.group(1).strip(),
                            image_sha256s=node.image_sha256s,
                        )
                        _ingest_inline_solution_para(inline_sol, tail_node)
                else:
                    _ingest_inline_solution_para(inline_sol, node)
                continue
        else:
            assert current_q.inline_solution is not None
            _ingest_inline_solution_para(current_q.inline_solution, node)
            continue

        if current_q.question_type == "mcq":
            opts = _split_mcq_options_from_text(rendered)
            if opts:
                in_options_or_subs = True
                for k, val in opts:
                    current_q.payload_json["options"].append(
                        {
                            "key": k,
                            "blocks": [{"type": "rich_text", "text": val}] if val else [],
                            "is_correct": False,
                            "lock_position": False,
                        }
                    )
                continue
            if in_options_or_subs and current_q.payload_json["options"]:
                # Continuation of previous option (e.g. image or wrapped line)
                current_q.payload_json["options"][-1]["blocks"].extend(_para_to_blocks(node))
            else:
                current_q.stem_blocks.extend(_para_to_blocks(node))

        elif current_q.question_type == "true_false":
            m_sub = _SUBQ_RE.match(rendered)
            if m_sub:
                in_options_or_subs = True
                stmt_key = (m_sub.group(1) or m_sub.group(2)).lower()
                stmt_text = m_sub.group(3).strip()
                blocks = _para_to_blocks(node, text_override=stmt_text)
                current_q.payload_json["statements"].append(
                    {
                        "key": stmt_key,
                        "blocks": blocks,
                        "is_true": None,
                        "lock_position": False,
                        "explanation_blocks": [],
                    }
                )
            elif in_options_or_subs and current_q.payload_json["statements"]:
                current_q.payload_json["statements"][-1]["blocks"].extend(_para_to_blocks(node))
            else:
                current_q.stem_blocks.extend(_para_to_blocks(node))

        elif current_q.question_type == "short_answer":
            current_q.stem_blocks.extend(_para_to_blocks(node))

        elif current_q.question_type == "essay":
            m_sub = _ESSAY_SUBQ_RE.match(rendered)
            if m_sub:
                in_options_or_subs = True
                sub_key = (m_sub.group(1) or m_sub.group(2) or m_sub.group(3)).lower()
                raw_prompt = m_sub.group(4).strip()
                clean_prompt, pts = _extract_essay_sub_prompt_and_points(raw_prompt)
                blocks = _para_to_blocks(node, text_override=clean_prompt)
                current_q.payload_json["sub_questions"].append(
                    {
                        "key": sub_key,
                        "prompt_blocks": blocks,
                        "points": pts,
                        "solution_blocks": [],
                        "rubric_notes": "",
                    }
                )
                current_sub_idx = len(current_q.payload_json["sub_questions"]) - 1
            elif in_options_or_subs and current_sub_idx is not None:
                current_q.payload_json["sub_questions"][current_sub_idx]["prompt_blocks"].extend(
                    _para_to_blocks(node)
                )
            else:
                current_q.stem_blocks.extend(_para_to_blocks(node))

    flush_question()
    return questions


def extract_solution_stream(
    nodes: list[ParagraphNode | TableNode],
    exam_index: int = 1,
) -> tuple[list[SegmentedSolutionQuestion], dict[tuple[str, int], Any]]:
    """Parse detailed solution stream and any embedded answer-key tables."""
    nodes = _unwrap_single_cell_tables(nodes)
    solutions: list[SegmentedSolutionQuestion] = []
    embedded_keys: dict[tuple[str, int], Any] = {}

    current_part: str | None = None
    current_sol: SegmentedSolutionQuestion | None = None
    in_solution_body = False
    current_tf_stmt_key: str | None = None
    current_essay_sub_key: str | None = None

    def flush_sol() -> None:
        nonlocal current_sol, in_solution_body, current_tf_stmt_key, current_essay_sub_key
        if current_sol is not None:
            solutions.append(current_sol)
        current_sol = None
        in_solution_body = False
        current_tf_stmt_key = None
        current_essay_sub_key = None

    for node in nodes:
        if isinstance(node, TableNode):
            classified, block = _table_to_block(node)
            if classified.kind == "answer_key_mcq":
                for q_num, val in classified.answers.items():
                    embedded_keys[("I", q_num)] = val
                continue
            if classified.kind == "answer_key_tf":
                for q_num, val in classified.answers.items():
                    embedded_keys[("II", q_num)] = val
                continue
            if classified.kind == "answer_key_short":
                for q_num, val in classified.answers.items():
                    embedded_keys[("III", q_num)] = val
                continue
            if classified.kind == "exam_header":
                continue
            if current_sol is not None and in_solution_body and block is not None:
                current_sol.solution_blocks.append(block)
            continue

        plain = node.plain_text.strip()
        if not plain and not node.image_sha256s and not node.has_ole_object:
            continue
        if _END_MARKER_RE.match(plain):
            continue

        detected_part = detect_part_header(plain)
        if detected_part:
            flush_sol()
            current_part = detected_part
            continue

        m_q = _QUESTION_RE.match(plain)
        if m_q:
            flush_sol()
            part = current_part or "I"
            q_type = _PART_TO_TYPE.get(part, "mcq")
            current_sol = SegmentedSolutionQuestion(
                exam_index=exam_index,
                part_label=part,
                question_number=int(m_q.group(1)),
                question_type=q_type,
                has_ole_object=node.has_ole_object,
                unsupported_omml_tags=list(node.unsupported_omml_tags),
            )
            continue

        if current_sol is None:
            continue

        if node.has_ole_object:
            current_sol.has_ole_object = True
        for utag in node.unsupported_omml_tags:
            if utag not in current_sol.unsupported_omml_tags:
                current_sol.unsupported_omml_tags.append(utag)

        rendered = node.text.strip()

        # Check "Đáp số: ..." line for short answer
        m_sa = _SHORT_ANS_LINE_RE.match(plain)
        if m_sa and current_sol.question_type == "short_answer" and not in_solution_body:
            ans_clean = re.sub(r"\s+", "", m_sa.group(1))
            current_sol.short_answer_display = ans_clean
            continue

        # Check "Lời giải." marker
        m_sol_start = _SOLUTION_START_RE.match(rendered)
        if m_sol_start and not in_solution_body:
            in_solution_body = True
            tail = m_sol_start.group(1).strip()
            if tail:
                current_sol.solution_blocks.extend(_para_to_blocks(node, text_override=tail))
            elif node.image_sha256s:
                current_sol.solution_blocks.extend(_para_to_blocks(node, text_override=""))
            continue

        if not in_solution_body:
            # Before "Lời giải.": capture highlighted MCQ option or TF Đúng/Sai lines
            if current_sol.question_type == "mcq":
                hi_key = _detect_highlighted_mcq_key(node)
                if hi_key:
                    current_sol.mcq_correct_key = hi_key
            elif current_sol.question_type == "true_false":
                m_sub = _SUBQ_RE.match(rendered)
                if m_sub:
                    stmt_key = (m_sub.group(1) or m_sub.group(2)).lower()
                    _, bool_val = _strip_tf_badge(m_sub.group(3))
                    if bool_val is not None:
                        current_sol.tf_answers[stmt_key] = bool_val
            continue

        # Inside detailed solution body
        if current_sol.question_type == "mcq" and current_sol.mcq_correct_key is None:
            m_choose = _CHOOSE_ANS_RE.search(plain)
            if m_choose:
                current_sol.mcq_correct_key = m_choose.group(1).upper()

        if current_sol.question_type == "short_answer" and current_sol.short_answer_display is None:
            m_sa_in = _SHORT_ANS_LINE_RE.match(plain)
            if m_sa_in:
                current_sol.short_answer_display = re.sub(r"\s+", "", m_sa_in.group(1))

        blocks = _para_to_blocks(node)
        current_sol.solution_blocks.extend(blocks)

        if current_sol.question_type == "true_false":
            m_sub = _SUBQ_RE.match(rendered)
            if m_sub:
                current_tf_stmt_key = (m_sub.group(1) or m_sub.group(2)).lower()
                sub_text = m_sub.group(3).strip()
                current_sol.tf_explanations.setdefault(current_tf_stmt_key, []).extend(
                    _para_to_blocks(node, text_override=sub_text)
                )
            else:
                m_tf_ans = _TF_CHOOSE_RE.match(plain)
                if m_tf_ans and current_tf_stmt_key is not None:
                    current_sol.tf_answers[current_tf_stmt_key] = (
                        m_tf_ans.group(1).lower() == "đúng"
                    )
                if current_tf_stmt_key is not None:
                    current_sol.tf_explanations.setdefault(current_tf_stmt_key, []).extend(blocks)
        elif current_sol.question_type in ("essay", "mcq"):
            m_sub = _ESSAY_SUBQ_RE.match(rendered)
            if m_sub:
                current_essay_sub_key = (m_sub.group(1) or m_sub.group(2) or m_sub.group(3)).lower()
                sub_text = m_sub.group(4).strip()
                current_sol.essay_sub_solutions.setdefault(current_essay_sub_key, []).extend(
                    _para_to_blocks(node, text_override=sub_text)
                )
            elif current_essay_sub_key is not None:
                current_sol.essay_sub_solutions.setdefault(current_essay_sub_key, []).extend(blocks)

    flush_sol()
    return solutions, embedded_keys

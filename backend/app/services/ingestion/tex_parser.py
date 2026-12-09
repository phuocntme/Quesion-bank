"""Convert Vietnamese LaTeX (ex_test & standard exam .tex) into unified Markdown + LaTeX."""

from __future__ import annotations

import re
from typing import Any

_ENV_EX_RE = re.compile(r"\\begin\{(?:ex|bt)\}(?:\[[^\]]*\])?(.*?)\\end\{(?:ex|bt)\}", re.DOTALL)
_PART_TEX_RE = re.compile(
    r"\\(?:section|subsection|chapter)\*?\{([^}]*(?:PHẦN|Phần)\s*[I|V|X|1-4][^}]*)\}"
    r"|(?:^|\n)\s*((?:PHẦN|Phần)\s+(?:[IVX]+|\d+)\b[^\n]*)",
    re.IGNORECASE,
)
_TIKZ_RE = re.compile(r"\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}", re.DOTALL)
_COMMENT_LINE_RE = re.compile(r"(?<!\\)%[^\n]*")
_TRUE_MARKER_RE = re.compile(r"\\True\b")
_DOCUMENT_BODY_RE = re.compile(r"\\begin\{document\}(.*?)\\end\{document\}", re.DOTALL)


def _skip_ws(text: str, pos: int) -> int:
    n = len(text)
    while pos < n and text[pos].isspace():
        pos += 1
    return pos


def _extract_braced_arg(text: str, start: int) -> tuple[str, int] | None:
    """Extract balanced `{...}` starting at or after `start`, skipping leading whitespace."""
    n = len(text)
    pos = _skip_ws(text, start)
    if pos >= n or text[pos] != "{":
        return None
    depth = 0
    buf: list[str] = []
    pos += 1
    while pos < n:
        ch = text[pos]
        if ch == "\\" and pos + 1 < n:
            buf.append(ch)
            buf.append(text[pos + 1])
            pos += 2
            continue
        if ch == "{":
            depth += 1
            buf.append(ch)
        elif ch == "}":
            if depth == 0:
                return "".join(buf), pos + 1
            depth -= 1
            buf.append(ch)
        else:
            buf.append(ch)
        pos += 1
    return "".join(buf), n


def _extract_optional_bracket(text: str, start: int) -> tuple[str | None, int]:
    pos = _skip_ws(text, start)
    n = len(text)
    if pos >= n or text[pos] != "[":
        return None, start
    end = text.find("]", pos + 1)
    if end == -1:
        return None, start
    return text[pos + 1 : end], end + 1


def _extract_macro_args(text: str, macro: str, count: int) -> tuple[list[str] | None, str]:
    """Find first occurrence of `\\macro[opt]{arg1}...{argN}` and return (args, remaining_text)."""
    m = re.search(rf"\\{re.escape(macro)}\b", text)
    if not m:
        return None, text
    _, pos = _extract_optional_bracket(text, m.end())
    args: list[str] = []
    cur = pos
    for _ in range(count):
        extracted = _extract_braced_arg(text, cur)
        if extracted is None:
            return None, text
        val, cur = extracted
        args.append(val)
    remaining = f"{text[: m.start()]}\n{text[cur:]}"
    return args, remaining


def _replace_balanced_macro(text: str, macro: str, fmt: str) -> str:
    pattern = re.compile(rf"\\{re.escape(macro)}\b")
    while True:
        m = pattern.search(text)
        if not m:
            break
        extracted = _extract_braced_arg(text, m.end())
        if extracted is None:
            break
        inner, end_pos = extracted
        text = text[: m.start()] + fmt.format(inner) + text[end_pos:]
    return text


def _unwrap_immini(text: str) -> str:
    pattern = re.compile(r"\\immini\b")
    while True:
        m = pattern.search(text)
        if not m:
            break
        _, pos = _extract_optional_bracket(text, m.end())
        first = _extract_braced_arg(text, pos)
        if first is None:
            break
        second = _extract_braced_arg(text, first[1])
        if second is None:
            replacement = first[0]
            end_pos = first[1]
        else:
            replacement = f"{first[0].strip()}\n\n{second[0].strip()}"
            end_pos = second[1]
        text = text[: m.start()] + replacement + text[end_pos:]
    return text


def _clean_latex_fragment(raw: str) -> str:
    text = raw.strip()
    if not text:
        return ""
    text = _unwrap_immini(text)

    # Preserve tikzpicture blocks cleanly in fenced latex blocks
    tikz_placeholders: list[str] = []

    def _stash_tikz(match: re.Match[str]) -> str:
        idx = len(tikz_placeholders)
        tikz_placeholders.append(match.group(0).strip())
        return f"\n__TIKZ_BLOCK_{idx}__\n"

    text = _TIKZ_RE.sub(_stash_tikz, text)
    text = _replace_balanced_macro(text, "textbf", "**{}**")
    text = _replace_balanced_macro(text, "textit", "*{}*")
    text = _replace_balanced_macro(text, "underline", "{}")
    text = re.sub(r"\\begin\{center\}|\\end\{center\}", "\n", text)
    text = re.sub(r"\\begin\{itemchoice\}|\\end\{itemchoice\}", "\n", text)
    text = re.sub(r"\\itemch\b", "\n- ", text)
    text = re.sub(r"\\\\(?:\[[^\]]*\])?", "\n", text)
    text = re.sub(r"\\newline\b", "\n", text)
    text = re.sub(r"\\noindent\b", "", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    for idx, tikz in enumerate(tikz_placeholders):
        text = text.replace(
            f"__TIKZ_BLOCK_{idx}__",
            f"```latex\n{tikz}\n```",
        )
    return text


def _parse_single_ex_block(body: str, q_num: int) -> dict[str, Any]:
    working = body.strip()

    # 1) Extract \loigiai{...}
    sol_text = ""
    sol_args, working = _extract_macro_args(working, "loigiai", 1)
    if sol_args:
        sol_text = _clean_latex_fragment(sol_args[0])

    # 2) Detect MCQ \choice{A}{B}{C}{D}
    q_type = "essay"
    options: list[str] = []
    correct_key: str | None = None
    tf_statements: list[tuple[str, str, bool | None]] = []
    short_ans: str | None = None

    choice_args, after_choice = _extract_macro_args(working, "choice", 4)
    if choice_args is not None:
        q_type = "mcq"
        working = after_choice
        labels = ["A", "B", "C", "D"]
        for label, raw_opt in zip(labels, choice_args, strict=False):
            is_true = bool(_TRUE_MARKER_RE.search(raw_opt))
            if is_true:
                correct_key = label
            cleaned_opt = _clean_latex_fragment(_TRUE_MARKER_RE.sub("", raw_opt))
            options.append(f"{label}. {cleaned_opt}".strip())
    else:
        tf_args, after_tf = _extract_macro_args(working, "choiceTF", 4)
        if tf_args is not None:
            q_type = "true_false"
            working = after_tf
            labels = ["a", "b", "c", "d"]
            for label, raw_stmt in zip(labels, tf_args, strict=False):
                has_true = bool(_TRUE_MARKER_RE.search(raw_stmt))
                cleaned_stmt = _clean_latex_fragment(_TRUE_MARKER_RE.sub("", raw_stmt))
                tf_statements.append((label, cleaned_stmt, True if has_true else False))
        else:
            sa_args, after_sa = _extract_macro_args(working, "shortans", 1)
            if sa_args is not None:
                q_type = "short_answer"
                working = after_sa
                short_ans = _clean_latex_fragment(sa_args[0]).strip("$ ")

    stem = _clean_latex_fragment(working)
    stem_lines = [f"Câu {q_num}. {stem}".strip()]
    if options:
        stem_lines.append("   ".join(options))
    if tf_statements:
        for lbl, stmt, _ in tf_statements:
            stem_lines.append(f"{lbl}) {stmt}")

    if q_type == "short_answer" and short_ans:
        stem_lines.append(f"Đáp số: {short_ans}")
        if not sol_text:
            sol_text = f"Đáp số: {short_ans}"
    elif q_type == "mcq" and correct_key:
        if f"Chọn {correct_key}" not in sol_text:
            sol_text = f"Chọn {correct_key}.\n{sol_text}".strip()

    if sol_text:
        stem_lines.append("Lời giải.")
        stem_lines.append(sol_text)

    return {
        "question_number": q_num,
        "question_type": q_type,
        "markdown": "\n".join(stem_lines).strip(),
        "tf_answers": {lbl: val for lbl, _, val in tf_statements} if tf_statements else None,
        "mcq_answer": correct_key,
        "short_answer": short_ans,
    }


def _strip_tex_wrapper(raw_tex: str) -> str:
    text = raw_tex.replace("\r\n", "\n").replace("\r", "\n")
    m_doc = _DOCUMENT_BODY_RE.search(text)
    if m_doc:
        text = m_doc.group(1)
    text = _COMMENT_LINE_RE.sub("", text)
    return text.strip()


def convert_tex_to_markdown(raw_tex: str) -> tuple[str, dict[str, Any]]:
    """Convert raw .tex content (ex_test or general math LaTeX) into unified Markdown + LaTeX."""
    body = _strip_tex_wrapper(raw_tex)
    ex_matches = list(_ENV_EX_RE.finditer(body))

    if not ex_matches:
        cleaned = _clean_latex_fragment(body)
        q_count = len(re.findall(r"(?m)^\s*(?:Câu|Bài)\s+\d+[\.:]", cleaned))
        return cleaned, {
            "format": "plain_tex",
            "question_count": q_count,
            "tikz_count": len(_TIKZ_RE.findall(raw_tex)),
        }

    chunks: list[str] = []
    answer_key_sections: list[str] = []
    tf_key_rows: list[tuple[int, dict[str, bool | None]]] = []
    part_counters: dict[str, int] = {}
    current_part = "I"
    last_pos = 0
    tikz_total = len(_TIKZ_RE.findall(raw_tex))

    for match in ex_matches:
        prefix = body[last_pos : match.start()]
        for pm in _PART_TEX_RE.finditer(prefix):
            hdr = (pm.group(1) or pm.group(2) or "").strip()
            if hdr:
                m_rom = re.search(r"PHẦN\s+([IVX]+|\d+)", hdr, re.IGNORECASE)
                if m_rom:
                    rom_map = {"1": "I", "2": "II", "3": "III", "4": "IV"}
                    raw_part = m_rom.group(1).upper()
                    current_part = rom_map.get(raw_part, raw_part)
                line_hdr = hdr if hdr.upper().startswith("PHẦN") else f"PHẦN {current_part}. {hdr}"
                chunks.append(line_hdr)
        last_pos = match.end()

        part_counters[current_part] = part_counters.get(current_part, 0) + 1
        q_num = part_counters[current_part]
        parsed = _parse_single_ex_block(match.group(1), q_num)

        # Infer PHẦN header automatically if the .tex file omitted explicit PHẦN markers
        if not chunks:
            inferred_part = {
                "mcq": "PHẦN I. Câu trắc nghiệm nhiều phương án lựa chọn.",
                "true_false": "PHẦN II. Câu trắc nghiệm đúng sai.",
                "short_answer": "PHẦN III. Câu trắc nghiệm trả lời ngắn.",
                "essay": "PHẦN IV. Tự luận.",
            }.get(parsed["question_type"], "PHẦN I.")
            chunks.append(inferred_part)

        chunks.append(parsed["markdown"])
        if parsed["tf_answers"]:
            tf_key_rows.append((q_num, parsed["tf_answers"]))

    if tf_key_rows:
        answer_key_sections.append(
            "ĐÁP ÁN\nPHẦN II.\n| Câu | a) | b) | c) | d) |\n| --- | --- | --- | --- | --- |"
        )
        for q_num, tf_map in tf_key_rows:
            cells = ["Đ" if tf_map.get(k) else "S" for k in ("a", "b", "c", "d")]
            answer_key_sections.append(f"| Câu {q_num} | " + " | ".join(cells) + " |")

    result_md = "\n\n".join(c for c in chunks + answer_key_sections if c.strip()).strip()
    return result_md, {
        "format": "ex_test",
        "question_count": len(ex_matches),
        "tikz_count": tikz_total,
    }

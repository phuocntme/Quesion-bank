"""Math-aware LaTeX text escaper preserving $...$, $$...$$, \\(...\\), and \\[...\\]."""

from __future__ import annotations

_PLAIN_CHAR_MAP: dict[str, str] = {
    "#": r"\#",
    "$": r"\$",
    "%": r"\%",
    "&": r"\&",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    "\\": r"\textbackslash{}",
    "≤": r"$\le$",
    "≥": r"$\ge$",
    "≠": r"$\ne$",
    "±": r"$\pm$",
    "∞": r"$\infty$",
    "→": r"$\to$",
    "⇒": r"$\Rightarrow$",
    "⇔": r"$\Leftrightarrow$",
    "·": r"$\cdot$",
    "×": r"$\times$",
    "÷": r"$\div$",
    "°": r"$^{\circ}$",
    "∈": r"$\in$",
    "∉": r"$\notin$",
    "⊂": r"$\subset$",
    "∪": r"$\cup$",
    "∩": r"$\cap$",
    "∅": r"$\emptyset$",
    "∀": r"$\forall$",
    "∃": r"$\exists$",
    "π": r"$\pi$",
    "α": r"$\alpha$",
    "β": r"$\beta$",
    "γ": r"$\gamma$",
    "Δ": r"$\Delta$",
    "√": r"$\sqrt{}$",
    "−": r"$-$",
    "∙": r"$\bullet$",
    "\u00a0": " ",
    "²": r"$^{2}$",
    "³": r"$^{3}$",
    "•": r"$\bullet$",
}

_MATH_UNICODE_MAP: dict[str, str] = {
    "≤": r"\le ",
    "≥": r"\ge ",
    "≠": r"\ne ",
    "±": r"\pm ",
    "∞": r"\infty ",
    "→": r"\to ",
    "⇒": r"\Rightarrow ",
    "⇔": r"\Leftrightarrow ",
    "·": r"\cdot ",
    "×": r"\times ",
    "÷": r"\div ",
    "°": r"^{\circ}",
    "∈": r"\in ",
    "∉": r"\notin ",
    "⊂": r"\subset ",
    "∪": r"\cup ",
    "∩": r"\cap ",
    "∅": r"\emptyset ",
    "∀": r"\forall ",
    "∃": r"\exists ",
    "π": r"\pi ",
    "α": r"\alpha ",
    "β": r"\beta ",
    "γ": r"\gamma ",
    "Δ": r"\Delta ",
    "−": "-",
    "∙": r"\bullet ",
    "\u00a0": " ",
    "²": r"^{2}",
    "³": r"^{3}",
    "•": r"\bullet ",
}


def normalize_math_unicode(math_body: str) -> str:
    """Replace raw Unicode math symbols inside math spans with standard LaTeX commands."""
    return "".join(_MATH_UNICODE_MAP.get(ch, ch) for ch in math_body)


def _is_escaped(text: str, idx: int) -> bool:
    """Return True if character at idx is preceded by an odd number of backslashes."""
    backslashes = 0
    pos = idx - 1
    while pos >= 0 and text[pos] == "\\":
        backslashes += 1
        pos -= 1
    return (backslashes % 2) == 1


def _find_closing_dollar(text: str, start: int, *, is_display: bool) -> int:
    j = start
    n = len(text)
    while j < n:
        if text[j] == "$" and not _is_escaped(text, j):
            if is_display:
                if j + 1 < n and text[j + 1] == "$":
                    return j
            else:
                return j
        j += 1
    return -1


def _find_closing_bracket(text: str, start: int, closing: str) -> int:
    j = start
    n = len(text)
    while j + 1 < n:
        if text[j : j + 2] == closing and not _is_escaped(text, j):
            return j
        j += 1
    return -1


def _escape_plain_segment(segment: str) -> str:
    out: list[str] = []
    i = 0
    n = len(segment)
    while i < n:
        if segment[i : i + 2] == r"\$" and not _is_escaped(segment, i):
            out.append(r"\$")
            i += 2
            continue
        ch = segment[i]
        out.append(_PLAIN_CHAR_MAP.get(ch, ch))
        i += 1
    return "".join(out)


def escape_latex_text(text: str) -> str:
    """Escape LaTeX special characters only outside math spans."""
    if not text:
        return ""

    out: list[str] = []
    plain_start = 0
    i = 0
    n = len(text)

    while i < n:
        if text[i] == "$" and not _is_escaped(text, i):
            is_display = i + 1 < n and text[i + 1] == "$"
            step = 2 if is_display else 1
            close_idx = _find_closing_dollar(text, i + step, is_display=is_display)
            if close_idx != -1:
                if i > plain_start:
                    out.append(_escape_plain_segment(text[plain_start:i]))
                end = close_idx + step
                out.append(text[i:end])
                i = end
                plain_start = i
                continue
            i += step
            continue

        if text[i : i + 2] in (r"\(", r"\[") and not _is_escaped(text, i):
            closing = r"\)" if text[i + 1] == "(" else r"\]"
            close_idx = _find_closing_bracket(text, i + 2, closing)
            if close_idx != -1:
                if i > plain_start:
                    out.append(_escape_plain_segment(text[plain_start:i]))
                end = close_idx + 2
                out.append(text[i:end])
                i = end
                plain_start = i
                continue
            i += 2
            continue

        i += 1

    if plain_start < n:
        out.append(_escape_plain_segment(text[plain_start:]))
    return "".join(out)

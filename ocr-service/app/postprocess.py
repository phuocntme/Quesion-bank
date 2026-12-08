"""Post-processing, cleanup, 3-stream matching, and CV 7991 question structuring."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

_VIET_DIACRITIC_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
    r"ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬĐÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ]"
)

_TYPO_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bPH[ÀÁẢÃẠA]N\s+(I{1,3}|IV)\b"), r"PHẦN \1"),
    (re.compile(r"\bThi sinh\b"), "Thí sinh"),
    (re.compile(r"\bước tinh\b"), "ước tính"),
    (re.compile(r"\btăng trường\b"), "tăng trưởng"),
    (re.compile(r"\bmê vi khuẩn\b"), "mẻ vi khuẩn"),
    (re.compile(r"\bmè\s+(nuôi cấy|vi khuẩn)\b"), r"mẻ \1"),
    (re.compile(r"\bKhoàng\b"), "Khoảng"),
    (re.compile(r"\bbắng\b"), "bằng"),
    (re.compile(r"\bCăn nặng\b"), "Cân nặng"),
    (re.compile(r"\(\s*Làm(?=\s+tròn\b)"), "(làm"),
    (
        re.compile(r"\bhinh\s+(lăng trụ|hộp|bình hành|chóp|tứ diện|cầu|nón|trụ)\b"),
        r"hình \1",
    ),
    (re.compile(r"\b(?:Oxys|Øxyz|Oxy2|Oryz)\b"), "Oxyz"),
    (re.compile(r"\bOry\b"), "Oxy"),
    (re.compile(r"\btrục\s+Or\b"), "trục Ox"),
    (re.compile(r"\bcon hồ\b"), "con hổ"),
    (re.compile(r"\bSố con hồ\b"), "Số con hổ"),
    (re.compile(r"\bSố bọc sinh\b"), "Số học sinh"),
    (re.compile(r"\bCán nặng\b"), "Cân nặng"),
    (re.compile(r"\bLưọng mưa\b"), "Lượng mưa"),
    (re.compile(r"\btrạm khi tượng\b"), "trạm khí tượng"),
    (re.compile(r"\btinh theo đơn vị\b"), "tính theo đơn vị"),
    (re.compile(r"\(\s*àm(?=\s|$)"), "(làm"),
    (re.compile(r"\b(?:độ lch chuẩn|độ léch chuẩn)\b"), "độ lệch chuẩn"),
    (re.compile(r"\bphương án lựa chn\b"), "phương án lựa chọn"),
    (re.compile(r"\b(?:trả lòi|tra lời)\b"), "trả lời"),
    (re.compile(r"\b(?:thi sinh|thí sinh)\b"), "thí sinh"),
    (re.compile(r"\bchi chọn\b"), "chỉ chọn"),
    (re.compile(r"\b(?:trên băng|trên bing)\b"), "trên bằng"),
    (re.compile(r"\bcó đồ thị\s+\(C\)"), "có đồ thị $(C)$"),
]

_PAGE_MARKER_RE = re.compile(r"^<!--\s*Trang\s+\d+(?:\s*\([^)]*\))?\s*-->$")
_PAGE_FOOTER_RE = re.compile(r"^.*?\bTrang\s+\d+\s*$")
_WATERMARK_ONLY_RE = re.compile(r"^\s*(?:Irisi?\s*Math|Math)\s*$", re.IGNORECASE)
_INLINE_WATERMARK_RE = re.compile(r"\s*\bIrisi?\s*Math\b\.?\s*|\bIris(?=(?:Lời|Câu|Bài)\b)", re.IGNORECASE)

_VERTEX_TOKEN_RE = re.compile(r"^[A-Za-z0-9][']?(?:\([^)]+\)|[0-9']{0,2})$")
_COORD_TOKEN_RE = re.compile(r"^[A-Za-z0-9][']?\(-?\d+(?:[;,]-?\d+){1,2}\)$")
_ALGEBRA_EXPR_RE = re.compile(r"^[0-9a-zA-Z+\-*/^(){}\[\].,;\s'_|]+$")
_VALID_INTERVAL_RE = re.compile(
    r"^[\[(]\s*-?\d+(?:[.,]\d+)?\s*[;:]\s*-?\d+(?:[.,]\d+)?\s*[\])]$"
)
_LOOSE_INTERVAL_RE = re.compile(
    r"[\[(]?\s*(\d+(?:[.,]\d+)?)\s*[;:,]\s*(\d+(?:[.,]\d+)?)\s*[\])]"
)

_EXAM_HEADER_RE = re.compile(r"^\s*ĐỀ\s+SỐ\s+(\d+)\b", re.IGNORECASE)
_ANSWER_HEADER_RE = re.compile(r"^\s*(?:BẢNG\s+)?ĐÁP\s+ÁN\b", re.IGNORECASE)
_SOLUTION_HEADER_RE = re.compile(r"^\s*LỜI\s+GIẢI\s+CHI\s+TIẾT\b", re.IGNORECASE)
_SOLUTION_SPLIT_RE = re.compile(r"(?:^|\n)\s*Lời\s+giải\s*[:.]?\s*(?:\n|$)", re.IGNORECASE)
_PART_HEADER_RE = re.compile(r"^\s*PHẦN\s+(I|II|III|IV)\b(.*)$", re.IGNORECASE)
_QUESTION_START_RE = re.compile(r"^\s*(?:Câu|Bài)\s+(\d+)\s*[\.:]?\s*(.*)$")
_STATEMENT_START_RE = re.compile(r"^\s*([a-d])\)\s*(.*)$")
_FIGURE_MD_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
_ANSWER_MCQ_PAIR_RE = re.compile(r"(?<!\d)(\d{1,2})\s*[.\-:]\s*([A-D])\b")
_ANSWER_TF_ROW_RE = re.compile(
    r"Câu\s+(\d+)\s+([ĐDS])\s+([ĐDS])\s+([ĐDS])\s+([ĐDS])\b",
    re.IGNORECASE,
)
_ANSWER_SHORT_PAIR_RE = re.compile(r"Câu\s+(\d+)\s*[:.]?\s*(-?\d+(?:[.,]\d+)?)")


class PostprocessOptions(BaseModel):
    strip_headers_footers: bool = True
    fix_vietnamese_typos: bool = True
    remove_diagram_noise: bool = True
    merge_split_fractions: bool = True
    fix_grouped_tables: bool = True
    normalize_inline_math: bool = True
    extract_questions: bool = True


@dataclass(slots=True)
class PostprocessResult:
    cleaned_markdown: str
    changes_applied: list[str] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)
    questions: list[dict[str, Any]] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)


def strip_headers_footers_and_watermarks(text: str) -> tuple[str, int]:
    """Remove repeated per-page headers/footers, page numbers, HẾT, and watermarks."""
    lines = text.splitlines()
    removed = 0

    # Split into per-page slices using <!-- Trang N --> markers if present
    page_blocks: list[list[str]] = []
    current_block: list[str] = []
    for line in lines:
        if _PAGE_MARKER_RE.match(line.strip()):
            if current_block:
                page_blocks.append(current_block)
            current_block = [line]
        else:
            current_block.append(line)
    if current_block:
        page_blocks.append(current_block)

    repeated_edge_lines: set[str] = set()
    if len(page_blocks) >= 2:
        first_counts: Counter[str] = Counter()
        last_counts: Counter[str] = Counter()
        for blk in page_blocks:
            content_lines = [
                ln.strip()
                for ln in blk
                if ln.strip() and not _PAGE_MARKER_RE.match(ln.strip())
            ]
            if not content_lines:
                continue
            first = content_lines[0]
            if not re.match(r"^(?:PHẦN|Câu|Bài|ĐỀ|ĐÁP|LỜI|[A-D]\.|[a-d]\))", first):
                first_counts[first] += 1
            for tail in content_lines[-2:]:
                if not re.match(r"^(?:PHẦN|Câu|Bài|ĐỀ|[A-D]\.|[a-d]\))", tail):
                    last_counts[tail] += 1

        repeated_edge_lines.update(k for k, v in first_counts.items() if v >= 2)
        repeated_edge_lines.update(k for k, v in last_counts.items() if v >= 2)

    cleaned_lines: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            cleaned_lines.append("")
            continue
        if _PAGE_MARKER_RE.match(stripped):
            cleaned_lines.append(stripped)
            continue
        if stripped in repeated_edge_lines:
            removed += 1
            continue
        if _PAGE_FOOTER_RE.match(stripped):
            removed += 1
            continue
        if stripped == "HẾT" or _WATERMARK_ONLY_RE.match(stripped):
            removed += 1
            continue
        if re.match(r"^\s*(?:ThS|TS|GV)\.?\s+.*?\b0\d{8,10}\s*$", stripped, re.IGNORECASE):
            removed += 1
            continue
        if "thpt.irismath.com" in stripped.lower():
            removed += 1
            continue

        new_line, n_wm = _INLINE_WATERMARK_RE.subn(" ", line)
        if n_wm:
            removed += n_wm
            new_line = re.sub(r"\s{2,}", " ", new_line).strip()
        cleaned_lines.append(new_line)

    return "\n".join(cleaned_lines), removed


_MATH_SPAN_RE = re.compile(r"\$\$[\s\S]+?\$\$|(?<!\\)\$(?:\\.|[^$\n])+?\$")


def _protect_math_spans(text: str) -> tuple[str, list[str]]:
    """Temporarily replace $$...$$ and $...$ spans so regex cleanup never alters LaTeX."""
    tokens: list[str] = []

    def _repl(match: re.Match[str]) -> str:
        idx = len(tokens)
        tokens.append(match.group(0))
        return f"@@MATH_PROTECT_{idx}@@"

    return _MATH_SPAN_RE.sub(_repl, text), tokens


def _restore_math_spans(text: str, tokens: list[str]) -> str:
    for idx, expr in enumerate(tokens):
        text = text.replace(f"@@MATH_PROTECT_{idx}@@", expr)
    return text


def fix_vietnamese_math_typos(text: str) -> tuple[str, int]:
    """Fix common Vietnamese math exam OCR spelling errors outside math delimiters."""
    fixes = 0
    out, tokens = _protect_math_spans(text)
    for pattern, repl in _TYPO_RULES:
        out, n = pattern.subn(repl, out)
        fixes += n
    return _restore_math_spans(out, tokens), fixes


def _is_diagram_vertex_line(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped) > 48:
        return False
    stripped = re.sub(r"\$([^$\n]+)\$", r"\1", stripped).strip()
    stripped = re.sub(
        r"\(\s*([^)]+?)\s*\)",
        lambda m: "(" + re.sub(r"\s+", "", m.group(1)) + ")",
        stripped,
    )
    if not stripped or len(stripped) > 40:
        return False
    if "|" in stripped or stripped.endswith(".") or stripped.endswith(","):
        return False
    if re.search(r"[=<>+\-*/]", stripped):
        return False
    if re.match(r"^[a-d]\)", stripped) or re.match(r"^[A-D]\.", stripped):
        return False
    if _VIET_DIACRITIC_RE.search(stripped):
        return False

    tokens = stripped.split()
    if not (1 <= len(tokens) <= 4):
        return False
    if all(tok.isdigit() for tok in tokens):
        return False
    return all(
        _COORD_TOKEN_RE.match(tok) or _VERTEX_TOKEN_RE.match(tok)
        for tok in tokens
    )


def remove_diagram_vertex_noise(lines: list[str]) -> tuple[list[str], int]:
    """Collapse runs of >=2 consecutive diagram-vertex/coordinate lines into a crop hint."""
    out: list[str] = []
    removed_groups = 0
    i = 0
    n = len(lines)
    while i < n:
        if _is_diagram_vertex_line(lines[i]):
            j = i + 1
            while j < n and (
                _is_diagram_vertex_line(lines[j]) or re.match(r"^\s*\d\s*$", lines[j])
            ):
                j += 1
            if j - i >= 2:
                removed_groups += 1
                out.append(
                    "<!-- [Vùng hình vẽ — hãy dùng ✂️ Cắt hình (300 DPI) để chèn ảnh] -->"
                )
                i = j
                continue
        out.append(lines[i])
        i += 1
    return out, removed_groups


def _looks_like_math_fragment(line: str) -> bool:
    s = line.strip()
    if not s or len(s) > 42 or "$" in s:
        return False
    if s.startswith("|") or s.startswith("<!--") or s.startswith("!["):
        return False
    if (
        re.match(r"^(?:PHẦN|Câu|Bài|ĐỀ|ĐÁP|LỜI)\b", s)
        or re.match(r"^[A-D]\.", s)
        or re.match(r"^[a-d]\)", s)
    ):
        return False
    if _VIET_DIACRITIC_RE.search(s):
        return False
    if not _ALGEBRA_EXPR_RE.match(s):
        return False
    return bool(re.search(r"[0-9+\-xyt]", s))


def _format_power_expr(expr: str) -> str:
    """Turn '2 025 + x2-x+1' -> '2025 + x^2 - x + 1' inside reconstructed math expressions."""
    s = expr.strip()
    # Merge spaced thousands like '2 025' -> '2025'
    s = re.sub(r"\b(\d)\s+(\d{3})\b", r"\1\2", s)
    # Fix italic r -> x in polynomials (e.g. '-r3 + 3r2')
    s = re.sub(r"(?<![a-zA-Z])r([2-9])(?![0-9])", r"x^\1", s)
    s = re.sub(r"([a-zA-Z])\s*([2-9])(?![0-9])", r"\1^\2", s)
    s = re.sub(r"(?<=[^\s+\-(])([+\-])", r" \1 ", s)
    s = re.sub(r"([+\-])(?=[^\s0-9a-zA-Z])", r"\1 ", s)
    s = re.sub(r"(?<=[0-9a-zA-Z^])([+\-])(?=[0-9a-zA-Z])", r" \1 ", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def merge_split_fractions(lines: list[str]) -> tuple[list[str], int]:
    """Reconstruct fractions and ratios split across 2 or 3 consecutive OCR lines."""
    out: list[str] = []
    merged_count = 0
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]

        # Pattern 1 (3-line fraction):
        #   line[i]   = numerator (e.g., '2024x + 2025')
        #   line[i+1] = '... y =   là'
        #   line[i+2] = denominator (e.g., 'x-5')
        if (
            i + 2 < n
            and _looks_like_math_fragment(line)
            and re.search(r"([a-zA-Z])\s*=\s+(là|có\b.*)$", lines[i + 1].strip())
            and _looks_like_math_fragment(lines[i + 2])
        ):
            m_mid = re.search(r"^(.*?\b([a-zA-Z])\s*=)\s+(là|có\b.*)$", lines[i + 1].strip())
            if m_mid:
                prefix = re.sub(r"\b[a-zA-Z]\s*=\s*$", "", m_mid.group(1)).rstrip()
                lhs_var = m_mid.group(2)
                tail = m_mid.group(3)
                num = _format_power_expr(line)
                den = _format_power_expr(lines[i + 2])
                prefix_part = f"{prefix} " if prefix else ""
                out.append(f"{prefix_part}${lhs_var} = \\frac{{{num}}}{{{den}}}$ {tail}")
                merged_count += 1
                i += 3
                continue

        # Pattern 1B (2-line fraction, numerator above & denominator inline after 'y ='):
        #   line[i]   = '2024x + 2025'
        #   line[i+1] = '... y =   x-5   là'
        if i + 1 < n and _looks_like_math_fragment(line):
            m_1b = re.match(
                r"^(.*?\b([a-zA-Z])\s*=\s+)([0-9a-zA-Z+\-*/^().\s]+?)\s+(là|có\b.*)$",
                lines[i + 1].strip(),
            )
            if m_1b and _looks_like_math_fragment(m_1b.group(3)):
                lead_text = re.sub(r"\b[a-zA-Z]\s*=\s*$", "", m_1b.group(1)).rstrip()
                lhs_var = m_1b.group(2)
                num = _format_power_expr(line)
                den = _format_power_expr(m_1b.group(3))
                tail = m_1b.group(4)
                lead_part = f"{lead_text} " if lead_text else ""
                out.append(f"{lead_part}${lhs_var} = \\frac{{{num}}}{{{den}}}$ {tail}")
                merged_count += 1
                i += 2
                continue

        # Pattern 2 (2-line fraction, numerator inline after 'y =', denominator on next line):
        #   line[i]   = '... y = 2x+2025 là' or '... y = x2-x+1 có đồ thị $(C)$.'
        #   line[i+1] = 'x-1'
        m_two = re.match(
            r"^(.*?\b([a-zA-Z])\s*=\s*)([0-9a-zA-Z+\-*/^().\s]+?)\s+(là|có\b.*)$",
            line.strip(),
        )
        if m_two and i + 1 < n and _looks_like_math_fragment(lines[i + 1]):
            lead_text = re.sub(r"\b[a-zA-Z]\s*=\s*$", "", m_two.group(1)).rstrip()
            lhs_var = m_two.group(2)
            num = _format_power_expr(m_two.group(3))
            den = _format_power_expr(lines[i + 1])
            tail = m_two.group(4)
            lead_part = f"{lead_text} " if lead_text else ""
            out.append(f"{lead_part}${lhs_var} = \\frac{{{num}}}{{{den}}}$ {tail}")
            merged_count += 1
            i += 2
            continue

        # Pattern 3A (Split ratio R / s with inline R):
        #   line[i]   = '... tỉ số R - (làm'
        #   line[i+1] = 's' or '5'
        #   line[i+2] = 'tròn đến...'
        if (
            i + 1 < n
            and "tỉ số" in line
            and re.search(r"tỉ số\s+R\s*[-–]?\s*(\([^)]*)?$", line.strip())
            and lines[i + 1].strip() in {"s", "S", "5"}
        ):
            replaced = re.sub(
                r"tỉ số\s+R\s*[-–]?\s*(\([^)]*)?$",
                lambda m: f"tỉ số $\\frac{{R}}{{s}}$ {m.group(1) or ''}".rstrip(),
                line.strip(),
            )
            if i + 2 < n and re.match(r"^[a-zà-ỹ]", lines[i + 2].strip()):
                replaced = f"{replaced} {lines[i + 2].strip()}"
                out.append(replaced)
                merged_count += 1
                i += 3
            else:
                out.append(replaced)
                merged_count += 1
                i += 2
            continue

        # Pattern 3B (Page 4 wrap: '... Giá trị của tỉ' / 'R' / 'số-- (làm tròn...)' / 'S')
        if (
            i + 3 < n
            and re.search(r"\btỉ\s*$", line.strip())
            and lines[i + 1].strip() == "R"
            and re.match(r"^số\s*[-–]*\s*(.*)$", lines[i + 2].strip())
            and lines[i + 3].strip() in {"s", "S", "5"}
        ):
            m_tail = re.match(r"^số\s*[-–]*\s*(.*)$", lines[i + 2].strip())
            rest = m_tail.group(1).strip() if m_tail else ""
            out.append(f"{line.strip()} số $\\frac{{R}}{{s}}$ {rest}".strip())
            merged_count += 1
            i += 4
            continue

        out.append(line)
        i += 1

    return out, merged_count


def _parse_loose_interval_row(line: str, expected_cols: int) -> list[str] | None:
    """Try splitting an unpiped table header row like 'Tuổi thọ 14; 15) 15; 16)...'."""
    matches = list(_LOOSE_INTERVAL_RE.finditer(line))
    if len(matches) < max(3, expected_cols - 2):
        return None
    label = line[: matches[0].start()].strip(" |-:")
    if not label:
        return None
    cells = [label]
    for m in matches:
        raw_tok = m.group(0).strip()
        close_br = "]" if raw_tok.endswith("]") else ")"
        cells.append(f"[{m.group(1)}; {m.group(2)}{close_br}")
    if len(cells) == expected_cols:
        return cells
    return None


def _is_pipe_row(line: str) -> bool:
    s = line.strip()
    return s.startswith("|") and s.endswith("|") and s.count("|") >= 3


def _is_separator_row(line: str) -> bool:
    s = line.strip()
    return bool(re.match(r"^\|(?:\s*:?-{3,}:?\s*\|)+$", s))


def _split_pipe_cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _parse_vertical_stats_row(line: str) -> list[str] | None:
    """Detect a vertical grouped-stats data row like '[180; 240)   2   2'."""
    s = line.strip()
    if not s or _is_pipe_row(s):
        return None
    parts = [p.strip() for p in re.split(r"\s{2,}|\t", s) if p.strip()]
    if not (2 <= len(parts) <= 5):
        return None
    if not _VALID_INTERVAL_RE.match(parts[0]):
        return None
    if not all(re.match(r"^-?\d+(?:[.,]\d+)?%?$", c) for c in parts[1:]):
        return None
    return parts


def _build_vertical_headers(raw_header_lines: list[str], col_count: int) -> list[str]:
    """Reconstruct aligned Markdown headers from 1-3 wrapped lines above a vertical table."""
    split_rows = [
        [p.strip() for p in re.split(r"\s{2,}|\t", ln.strip()) if p.strip()]
        for ln in raw_header_lines
        if ln.strip()
    ]
    if not split_rows:
        return ["Nhóm"] + [f"Cột {idx}" for idx in range(2, col_count + 1)]

    # Look for the row with the largest number of columns (usually 'Thời gian (phút)   Tần số')
    best_idx = max(range(len(split_rows)), key=lambda idx: len(split_rows[idx]))
    headers = list(split_rows[best_idx])

    if len(headers) == col_count:
        return headers

    if len(headers) < col_count:
        extra_chunks = [
            " ".join(split_rows[idx])
            for idx in range(len(split_rows))
            if idx != best_idx
        ]
        # Combine consecutive non-main header lines (e.g. 'Tần số' + 'tích luỹ' -> 'Tần số tích luỹ')
        if extra_chunks:
            merged_extra = " ".join(extra_chunks).strip()
            headers.append(merged_extra)
        while len(headers) < col_count:
            headers.append(f"Cột {len(headers) + 1}")
        return headers[:col_count]

    return headers[:col_count]


def _fmt_interval_num(val: float, use_comma: bool) -> str:
    if abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    s = f"{val:.6f}".rstrip("0").rstrip(".")
    return s.replace(".", ",") if use_comma else s


def _repair_arithmetic_interval_row(cells: list[str]) -> list[str] | None:
    """Repair noisy grouped-statistics interval headers using arithmetic-progression consistency."""
    non_label = [c.strip() for c in cells[1:]]
    if len(non_label) < 4:
        return None
    if sum(1 for c in non_label if c.endswith((")", "]"))) < (len(non_label) + 1) // 2:
        return None

    use_comma = any("," in c for c in non_label)
    parsed: list[tuple[float | None, float | None]] = []
    pair_re = re.compile(r"^[\[(]?\s*(\d+(?:[.,]\d+)?)\s*[;:,]\s*(\d+(?:[.,]\d+)?)\s*[\])]$")
    left_re = re.compile(r"^[\[(]\s*(\d+(?:[.,]\d+)?)\s*[;:,]")
    right_re = re.compile(r"[;:,]\s*(\d+(?:[.,]\d+)?)\s*[\])]$")

    for c in non_label:
        m_pair = pair_re.match(c)
        if m_pair:
            lv = float(m_pair.group(1).replace(",", "."))
            rv = float(m_pair.group(2).replace(",", "."))
            parsed.append((lv, rv))
            continue
        m_l = left_re.search(c)
        m_r = right_re.search(c)
        lv = float(m_l.group(1).replace(",", ".")) if m_l else None
        rv = float(m_r.group(1).replace(",", ".")) if m_r else None
        parsed.append((lv, rv))

    candidates: set[tuple[float, float]] = set()
    for idx, (lv, rv) in enumerate(parsed):
        if lv is not None and rv is not None:
            step = rv - lv
            if 0 < step <= 500:
                x0 = lv - idx * step
                if x0 >= -1e-6:
                    candidates.add((max(0.0, x0), step))

    if not candidates:
        return None

    best_score = -1
    best_cfg: tuple[float, float] | None = None
    for x0, step in candidates:
        score = 0
        for idx, (lv, rv) in enumerate(parsed):
            exp_l = x0 + idx * step
            exp_r = x0 + (idx + 1) * step
            if lv is not None and abs(lv - exp_l) <= 1e-6:
                score += 1
            if rv is not None and abs(rv - exp_r) <= 1e-6:
                score += 1
        if score > best_score:
            best_score = score
            best_cfg = (x0, step)

    if best_cfg is None or best_score < max(4, len(non_label) + 1):
        return None

    x0, step = best_cfg
    repaired = [cells[0].strip()]
    for idx, c in enumerate(non_label):
        l_str = _fmt_interval_num(x0 + idx * step, use_comma)
        r_str = _fmt_interval_num(x0 + (idx + 1) * step, use_comma)
        close_b = "]" if idx == len(non_label) - 1 and c.endswith("]") else ")"
        repaired.append(f"[{l_str}; {r_str}{close_b}")
    return repaired


def fix_grouped_stats_tables(lines: list[str]) -> tuple[list[str], int, list[dict[str, Any]]]:
    """Repair horizontal & vertical grouped-statistics tables and flag suspect OCR cells."""
    out: list[str] = []
    tables_fixed = 0
    warnings: list[dict[str, Any]] = []
    i = 0
    n = len(lines)

    while i < n:
        # Case A: Horizontal plain-text header above a pipe frequency row + misplaced separator below
        if (
            i + 1 < n
            and not _is_pipe_row(lines[i])
            and _is_pipe_row(lines[i + 1])
            and not _is_separator_row(lines[i + 1])
        ):
            freq_cells = _split_pipe_cells(lines[i + 1])
            parsed_header = _parse_loose_interval_row(lines[i], len(freq_cells))
            if parsed_header is not None:
                tables_fixed += 1
                out.append("| " + " | ".join(parsed_header) + " |")
                out.append("| " + " | ".join(["---"] * len(parsed_header)) + " |")
                out.append("| " + " | ".join(freq_cells) + " |")
                if i + 2 < n and _is_separator_row(lines[i + 2]):
                    i += 3
                else:
                    i += 2
                continue

        # Case B: Vertical grouped-stats table (>= 3 consecutive '[a; b)  num  ...' rows)
        first_v = _parse_vertical_stats_row(lines[i])
        if first_v is not None:
            v_rows = [first_v]
            j = i + 1
            while j < n:
                nxt_v = _parse_vertical_stats_row(lines[j])
                if nxt_v is None or len(nxt_v) != len(first_v):
                    break
                v_rows.append(nxt_v)
                j += 1
            if len(v_rows) >= 3:
                col_count = len(first_v)
                # Pull up to 3 wrapped short header lines already appended into `out`
                header_candidates: list[str] = []
                while out and len(header_candidates) < 3:
                    prev = out[-1].strip()
                    if (
                        not prev
                        or _is_pipe_row(prev)
                        or prev.startswith("<!--")
                        or prev.endswith(".")
                        or prev.endswith(":")
                        or re.search(r"\b(?:sau|dưới đây|như sau)\s*$", prev)
                        or re.match(r"^(?:PHẦN|Câu|Bài|[A-D]\.|[a-d]\))", prev)
                    ):
                        break
                    header_candidates.insert(0, out.pop())

                headers = _build_vertical_headers(header_candidates, col_count)
                out.append("| " + " | ".join(headers) + " |")
                out.append("| " + " | ".join(["---"] * col_count) + " |")
                for rcells in v_rows:
                    out.append("| " + " | ".join(rcells) + " |")
                tables_fixed += 1
                i = j
                continue

        # Case C: Existing Markdown table — normalize intervals and check cell quality
        if _is_pipe_row(lines[i]) and not _is_separator_row(lines[i]):
            cells = _split_pipe_cells(lines[i])
            non_label = cells[1:]
            num_count = sum(1 for c in non_label if re.match(r"^-?\d+(?:[.,]\d+)?$", c))
            if len(non_label) >= 3 and num_count >= len(non_label) - 1:
                repaired_cells = [cells[0]] + [
                    "1" if c in {"I", "l", "|"} else c for c in non_label
                ]
                out.append("| " + " | ".join(repaired_cells) + " |")
                i += 1
                continue
            looks_like_frequency = all(
                re.match(r"^-?\d+(?:[.,]\d+)?$", c) for c in non_label if c
            )
            if not looks_like_frequency and non_label:
                repaired_row = _repair_arithmetic_interval_row(cells)
                if repaired_row is not None:
                    out.append("| " + " | ".join(repaired_row) + " |")
                    if repaired_row != cells:
                        tables_fixed += 1
                    i += 1
                    continue
                bad_cells: list[str] = []
                fixed_cells = [cells[0]]
                for c in non_label:
                    if _VALID_INTERVAL_RE.match(c):
                        m = _LOOSE_INTERVAL_RE.match(c)
                        if m:
                            open_b = "[" if c.startswith("[") else "("
                            close_b = "]" if c.endswith("]") else ")"
                            fixed_cells.append(f"{open_b}{m.group(1)}; {m.group(2)}{close_b}")
                        else:
                            fixed_cells.append(c)
                    else:
                        bad_cells.append(c)
                        fixed_cells.append(c)
                if bad_cells:
                    warnings.append(
                        {
                            "code": "suspect_table_cell",
                            "message": f"Bảng số liệu có ô nghi lỗi OCR: {', '.join(bad_cells)}",
                        }
                    )
                out.append("| " + " | ".join(fixed_cells) + " |")
                i += 1
                continue

        out.append(lines[i])
        i += 1

    return out, tables_fixed, warnings


def normalize_inline_math(text: str) -> tuple[str, int]:
    """Normalize infinity intervals, inequalities, variance, powers, italic r->x, and MCQ spacing."""
    changes = 0
    out, tokens = _protect_math_spans(text)

    def _fix_poly_r_to_x(match: re.Match[str]) -> str:
        lhs = match.group(1)
        expr = match.group(2)
        expr = re.sub(r"([a-zA-Z])\s*([2-9])(?![0-9])", r"\1^\2", expr)
        expr = re.sub(r"(?<![a-zA-Z0-9])([+-]?)\s*r(\^\d|\b)", r"\1x\2", expr)
        expr = re.sub(r"([0-9a-zA-Z])r(\^\d|\b)", r"\1x\2", expr)
        return f"{lhs}{expr}"

    replacements: list[tuple[re.Pattern[str], Any]] = [
        # (-00; 0) -> (-\infty; 0), (4; +00) / (4; t0o) -> (4; +\infty)
        (
            re.compile(r"\(\s*-\s*0[0o]\s*([;,])\s*([^\)]+)\)"),
            lambda m: f"$(-\\infty{m.group(1)} {m.group(2).strip()})$",
        ),
        (
            re.compile(r"\(\s*([^\(;]+?)\s*([;,])\s*(?:\+|t)\s*0[0o]\s*\)"),
            lambda m: f"$({m.group(1).strip()}{m.group(2)} +\\infty)$",
        ),
        (
            re.compile(r"=\s*t0[0o]\b"),
            lambda _m: "$= +\\infty$",
        ),
        # 0 < t S 30 -> $0 \le t \le 30$
        (
            re.compile(r"\b0\s*<\s*([a-zA-Z])\s*[S≤<=]\s*(\d+)\b"),
            lambda m: f"$0 \\le {m.group(1)} \\le {m.group(2)}$",
        ),
        # s2=6, s2=V3 -> $s^2 = 6$, $s^2 = \sqrt{3}$
        (
            re.compile(r"\bs2\s*=\s*V(\d+)\b"),
            lambda m: f"$s^2 = \\sqrt{{{m.group(1)}}}$",
        ),
        (
            re.compile(r"\bs2\s*=\s*(\d+)\b"),
            lambda m: f"$s^2 = {m.group(1)}$",
        ),
        # Speed of light c = 3 . 108 m/s -> $c = 3 \cdot 10^8$ m/s
        (
            re.compile(r"\bc\s*=\s*3\s*[.·]\s*108\s*m/s\b"),
            lambda _m: "$c = 3 \\cdot 10^8$ m/s",
        ),
        # N (t) / N' (t)
        (re.compile(r"\bN('?)\s+\(t\)"), r"N\1(t)"),
        # Polynomials like y = - r3 + 3r2 - 3 or f(x) = ar3 + bx2 + cr + d
        (
            re.compile(
                r"(\b(?:y|f\(x\))\s*=\s*)((?:[+\-\s]*[0-9a-zA-Z^]+\s*[+\-])+\s*[0-9a-zA-Z^]+)"
            ),
            _fix_poly_r_to_x,
        ),
        # Polynomial exponents like '-x3 + 3x2 - 3' or '30t 2'
        (
            re.compile(r"\b(\d*[a-zA-Z])\s*([2-9])\s*([+\-])"),
            r"\1^\2 \3",
        ),
        (
            re.compile(r"([+\-]\s*\d*[a-zA-Z])\s*([2-9])\b(?![0-9])"),
            r"\1^\2",
        ),
        # Recover 10V46 ~ 67,82 -> $10\sqrt{46} \approx$ 67,82 outside math
        (
            re.compile(r"\b(\d+)\s*V(\d+)\s*~\s*(\d+[.,]\d+)\b"),
            r"$\1\\sqrt{\2} \\approx$ \3",
        ),
        (
            re.compile(r"\b(\d+)\s*V(\d+)\b"),
            r"$\1\\sqrt{\2}$",
        ),
        (
            re.compile(r"(?<=[=+\-*/(,\s])v(\d{1,3})\b"),
            r"$\\sqrt{\1}$",
        ),
        # Ensure space after A./B./C./D. option markers
        (re.compile(r"(?<![A-Za-z0-9])([A-D])\.([^\s.])"), r"\1. \2"),
        # Normalize lowercase 'c.' between 'B.' and 'D.' options
        (re.compile(r"(\bB\.\s+[^\n]+?\s+)c\.(\s+)"), r"\1C.\2"),
        # Repair colon instead of semicolon in bounded numeric intervals like (0: 2) or [60: 70)
        (
            re.compile(r"(?<=[\[(])(\s*-?\d+(?:[.,]\d+)?)\s*:\s*(-?\d+(?:[.,]\d+)?\s*)(?=[\])])"),
            r"\1; \2",
        ),
        # Recover degree symbol misread as trailing 0 in explicit degree measurement context
        (
            re.compile(r"(\bgóc\b[^.\n]{0,80}?\bbằng\s+)(\d+,\d)0(\s*\(?\s*làm tròn[^.\n]*?\bđộ\b)"),
            r"\1$\2^\\circ$\3",
        ),
    ]

    for pat, repl in replacements:
        out, n = pat.subn(repl, out)
        changes += n

    restored = _restore_math_spans(out, tokens)
    restored, n_time = re.subn(
        r"([A-D]\.\s*)\$(?:\\imath|\\iota)\s*=\s*(\d+)\$(\s*(?:giờ|phút|giây))",
        r"\1$t = \2$\3",
        restored,
    )
    changes += n_time
    return restored, changes


def _split_mcq_options(body_text: str) -> tuple[str, list[dict[str, str]]]:
    """Extract A/B/C/D options cleanly from question body text."""
    matches = list(re.finditer(r"(?:^|\s)([A-D])\.\s+", body_text))
    if not matches:
        return body_text.strip(), []

    ordered: list[re.Match[str]] = []
    expected_keys = ["A", "B", "C", "D"]
    exp_idx = 0
    for m in matches:
        key = m.group(1)
        if exp_idx < len(expected_keys) and key == expected_keys[exp_idx]:
            ordered.append(m)
            exp_idx += 1

    if len(ordered) < 2:
        return body_text.strip(), []

    stem = body_text[: ordered[0].start()].strip()
    options: list[dict[str, str]] = []
    for idx, m in enumerate(ordered):
        key = m.group(1)
        start = m.end()
        end = ordered[idx + 1].start() if idx + 1 < len(ordered) else len(body_text)
        opt_text = re.sub(r"\s{2,}", " ", body_text[start:end].strip())
        options.append({"key": key, "text": opt_text})
    return stem, options


def _split_statements(body_text: str) -> tuple[str, list[dict[str, str]]]:
    """Extract a)/b)/c)/d) statements for true/false and essay questions."""
    lines = body_text.splitlines()
    stem_lines: list[str] = []
    statements: list[dict[str, str]] = []
    cur_key: str | None = None
    cur_parts: list[str] = []

    for line in lines:
        m = _STATEMENT_START_RE.match(line)
        if m:
            if cur_key is not None:
                statements.append({"key": cur_key, "text": " ".join(cur_parts).strip()})
            cur_key = m.group(1)
            cur_parts = [m.group(2).strip()]
        elif cur_key is not None:
            if line.strip():
                cur_parts.append(line.strip())
        else:
            stem_lines.append(line)

    if cur_key is not None:
        statements.append({"key": cur_key, "text": " ".join(cur_parts).strip()})

    return "\n".join(stem_lines).strip(), statements


def _extract_tables_from_text(text: str) -> list[dict[str, Any]]:
    lines = text.splitlines()
    tables: list[dict[str, Any]] = []
    i = 0
    while i < len(lines):
        if _is_pipe_row(lines[i]) and not _is_separator_row(lines[i]):
            headers = _split_pipe_cells(lines[i])
            rows: list[list[str]] = []
            j = i + 1
            if j < len(lines) and _is_separator_row(lines[j]):
                j += 1
            while j < len(lines) and _is_pipe_row(lines[j]) and not _is_separator_row(lines[j]):
                rows.append(_split_pipe_cells(lines[j]))
                j += 1
            if rows:
                tables.append({"headers": headers, "rows": rows})
                i = j
                continue
        i += 1
    return tables


def _part_to_qtype(part_label: str) -> str:
    return {
        "I": "mcq",
        "II": "true_false",
        "III": "short_answer",
        "IV": "essay",
    }.get(part_label.upper(), "mcq")


def parse_structured_questions(cleaned_markdown: str) -> tuple[list[dict[str, Any]], int]:
    """Parse multi-exam 3-stream Markdown (Exam <-> Answer Key <-> Solution) into CV 7991 objects."""
    lines = cleaned_markdown.splitlines()
    exam_index = 1
    current_part = "I"
    explicit_part_seen = False
    stream_mode = "exam"  # exam | answer_key | solution
    just_saw_answer_header = False

    answer_keys: dict[tuple[int, str, int], Any] = {}
    questions_ordered: list[dict[str, Any]] = []
    questions_by_key: dict[tuple[int, str, int], dict[str, Any]] = {}

    cur_item: dict[str, Any] | None = None
    cur_mode: str = "exam"

    def _build_question_obj(
        ex_idx: int,
        p_label: str,
        qno: int,
        explicit_part: bool,
        body_text: str,
        sol_text: str = "",
    ) -> dict[str, Any]:
        q_warnings: list[dict[str, str]] = []
        if "[Vùng hình vẽ" in body_text:
            q_warnings.append(
                {
                    "code": "needs_figure_crop",
                    "message": "Câu hỏi có vùng hình vẽ — hãy dùng ✂️ Cắt hình (300 DPI) để chèn ảnh.",
                }
            )

        qtype = _part_to_qtype(p_label)
        stem_md = body_text
        options: list[dict[str, str]] = []
        statements: list[dict[str, str]] = []

        if not explicit_part:
            # Infer question type if no PHẦN header preceded this block
            _, cand_opts = _split_mcq_options(body_text)
            _, cand_stmts = _split_statements(body_text)
            if len(cand_opts) >= 2:
                qtype = "mcq"
            elif cand_stmts:
                has_pts = any(re.search(r"\(\s*\d+(?:[.,]\d+)?\s*điểm\s*\)", s["text"]) for s in cand_stmts)
                qtype = "essay" if has_pts else "true_false"

        if qtype == "mcq":
            stem_md, options = _split_mcq_options(body_text)
            if len(options) != 4:
                q_warnings.append(
                    {
                        "code": "incomplete_options",
                        "message": f"Câu trắc nghiệm mới tách được {len(options)}/4 đáp án (cần kiểm tra lại).",
                    }
                )
            for opt in options:
                if re.search(r"[àáảãạăắằẳẵặâấầẩẫậẻẽẹẻổỗộỏõọỉĩịủũụ]", opt["text"]) and (
                    "vectơ" in stem_md.lower() or "+" in opt["text"] or "=" in opt["text"]
                ):
                    q_warnings.append(
                        {
                            "code": "suspect_vector_or_formula",
                            "message": f"Đáp án {opt['key']} nghi bị lỗi ký hiệu vectơ/công thức — nên khoanh bằng ∑ OCR Công thức.",
                        }
                    )
                    break
        elif qtype in ("true_false", "essay"):
            stem_md, statements = _split_statements(body_text)

        tables = _extract_tables_from_text(body_text)
        for tbl in tables:
            bad = [
                c
                for c in tbl["headers"][1:]
                if c
                and not _VALID_INTERVAL_RE.match(c)
                and not re.match(r"^-?\d+(?:[.,]\d+)?$", c)
                and "Tần số" not in c
            ]
            if bad and not any(
                "Tần số" in h for h in tbl["headers"]
            ):
                q_warnings.append(
                    {
                        "code": "suspect_table_cell",
                        "message": f"Bảng số liệu có ô nghi lỗi OCR: {', '.join(bad)}",
                    }
                )

        figures = _FIGURE_MD_RE.findall(body_text)
        return {
            "exam_index": ex_idx,
            "part_label": p_label,
            "question_number": qno,
            "question_type": qtype,
            "stem_markdown": stem_md,
            "options": options,
            "statements": statements,
            "tables": tables,
            "figure_urls": figures,
            "answer_key": None,
            "solution_markdown": sol_text,
            "warnings": q_warnings,
        }

    def _flush_item() -> None:
        nonlocal cur_item
        if cur_item is None:
            return
        full_body = "\n".join(cur_item["lines"]).strip()
        key = (
            cur_item["exam_index"],
            cur_item["part_label"],
            cur_item["question_number"],
        )

        if cur_mode == "solution":
            parts = _SOLUTION_SPLIT_RE.split(full_body, maxsplit=1)
            stem_part = parts[0].strip()
            sol_part = parts[1].strip() if len(parts) > 1 else ""
            existing = questions_by_key.get(key)
            if existing is not None:
                if sol_part:
                    existing["solution_markdown"] = (
                        f"{existing['solution_markdown']}\n\n{sol_part}".strip()
                        if existing["solution_markdown"]
                        else sol_part
                    )
                cur_item = None
                return
            obj = _build_question_obj(
                cur_item["exam_index"],
                cur_item["part_label"],
                cur_item["question_number"],
                cur_item["explicit_part"],
                stem_part or full_body,
                sol_text=sol_part,
            )
            questions_by_key[key] = obj
            questions_ordered.append(obj)
        else:
            obj = _build_question_obj(
                cur_item["exam_index"],
                cur_item["part_label"],
                cur_item["question_number"],
                cur_item["explicit_part"],
                full_body,
            )
            if key not in questions_by_key:
                questions_by_key[key] = obj
                questions_ordered.append(obj)
        cur_item = None

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if cur_item is not None:
                cur_item["lines"].append("")
            continue
        if _PAGE_MARKER_RE.match(stripped):
            continue

        if _ANSWER_HEADER_RE.match(stripped):
            _flush_item()
            stream_mode = "answer_key"
            just_saw_answer_header = True
            current_part = "I"
            continue

        if _SOLUTION_HEADER_RE.match(stripped):
            _flush_item()
            stream_mode = "solution"
            just_saw_answer_header = False
            current_part = "I"
            continue

        m_exam = _EXAM_HEADER_RE.match(stripped)
        if m_exam:
            _flush_item()
            exam_index = int(m_exam.group(1))
            if not just_saw_answer_header and stream_mode != "answer_key":
                stream_mode = "exam"
            elif not just_saw_answer_header:
                stream_mode = "exam"
            just_saw_answer_header = False
            current_part = "I"
            explicit_part_seen = False
            continue

        just_saw_answer_header = False

        m_part = _PART_HEADER_RE.match(stripped)
        if m_part:
            _flush_item()
            current_part = m_part.group(1).upper()
            explicit_part_seen = True
            continue

        if stream_mode == "answer_key":
            if current_part == "I":
                for qno_str, ans_letter in _ANSWER_MCQ_PAIR_RE.findall(stripped):
                    answer_keys[(exam_index, "I", int(qno_str))] = ans_letter.upper()
            elif current_part == "II":
                m_tf = _ANSWER_TF_ROW_RE.search(stripped)
                if m_tf:
                    qno = int(m_tf.group(1))
                    vals = [m_tf.group(idx).upper() for idx in range(2, 6)]
                    answer_keys[(exam_index, "II", qno)] = {
                        k: (v in ("Đ", "D"))
                        for k, v in zip(["a", "b", "c", "d"], vals, strict=False)
                    }
            elif current_part == "III":
                for qno_str, val_str in _ANSWER_SHORT_PAIR_RE.findall(stripped):
                    answer_keys[(exam_index, "III", int(qno_str))] = val_str
            continue

        m_q = _QUESTION_START_RE.match(stripped)
        if m_q:
            _flush_item()
            cur_mode = stream_mode
            cur_item = {
                "exam_index": exam_index,
                "part_label": current_part,
                "question_number": int(m_q.group(1)),
                "explicit_part": explicit_part_seen,
                "lines": [m_q.group(2).strip()] if m_q.group(2).strip() else [],
            }
            continue

        if cur_item is not None:
            cur_item["lines"].append(line)

    _flush_item()

    # Attach matched answer keys onto parsed questions
    for q in questions_ordered:
        key = (q["exam_index"], q["part_label"], q["question_number"])
        if key in answer_keys:
            q["answer_key"] = answer_keys[key]

    return questions_ordered, len(answer_keys)


def postprocess_ocr_markdown(
    raw_markdown: str,
    options: PostprocessOptions | None = None,
) -> PostprocessResult:
    """Run the full OCR data cleanup & CV 7991 3-stream question structuring pipeline."""
    opts = options or PostprocessOptions()
    text = (raw_markdown or "").replace("\r\n", "\n").strip()
    changes_applied: list[str] = []
    global_warnings: list[dict[str, Any]] = []

    stripped_hf = 0
    typo_fixes = 0
    removed_diagrams = 0
    merged_fractions = 0
    fixed_tables = 0
    math_normalizations = 0

    if opts.strip_headers_footers and text:
        text, stripped_hf = strip_headers_footers_and_watermarks(text)
        if stripped_hf:
            changes_applied.append(f"Lọc {stripped_hf} dòng header/footer lặp trang & watermark")

    if opts.fix_vietnamese_typos and text:
        text, typo_fixes = fix_vietnamese_math_typos(text)
        if typo_fixes:
            changes_applied.append(f"Sửa {typo_fixes} lỗi chính tả/từ khóa Toán tiếng Việt")

    lines = text.splitlines() if text else []

    if opts.remove_diagram_noise and lines:
        lines, removed_diagrams = remove_diagram_vertex_noise(lines)
        if removed_diagrams:
            changes_applied.append(
                f"Thay {removed_diagrams} cụm nhiễu nhãn đỉnh hình vẽ bằng gợi ý cắt hình"
            )
            global_warnings.append(
                {
                    "code": "needs_figure_crop",
                    "message": f"Phát hiện {removed_diagrams} vùng hình vẽ cần cắt ảnh bằng ✂️ Cắt hình (300 DPI).",
                }
            )

    if opts.merge_split_fractions and lines:
        lines, merged_fractions = merge_split_fractions(lines)
        if merged_fractions:
            changes_applied.append(
                f"Ghép {merged_fractions} phân thức/tỉ số bị tách nhiều dòng sang LaTeX"
            )

    if opts.fix_grouped_tables and lines:
        lines, fixed_tables, table_warnings = fix_grouped_stats_tables(lines)
        if fixed_tables:
            changes_applied.append(f"Sửa {fixed_tables} bảng số liệu ghép nhóm sang Markdown chuẩn")
        global_warnings.extend(table_warnings)

    cleaned = "\n".join(lines).strip()

    if opts.normalize_inline_math and cleaned:
        cleaned, math_normalizations = normalize_inline_math(cleaned)
        if math_normalizations:
            changes_applied.append(
                f"Chuẩn hóa {math_normalizations} biểu thức khoảng/bất đẳng thức/đáp án"
            )

    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()

    questions: list[dict[str, Any]] = []
    answer_keys_found = 0
    if opts.extract_questions and cleaned:
        questions, answer_keys_found = parse_structured_questions(cleaned)
        if questions:
            summary_msg = f"Tách cấu trúc {len(questions)} câu hỏi theo CV 7991"
            if answer_keys_found:
                summary_msg += f" & khớp {answer_keys_found} đáp án"
            changes_applied.append(summary_msg)

    return PostprocessResult(
        cleaned_markdown=cleaned,
        changes_applied=changes_applied,
        warnings=global_warnings,
        questions=questions,
        stats={
            "stripped_headers_footers": stripped_hf,
            "typo_fixes": typo_fixes,
            "removed_diagrams": removed_diagrams,
            "merged_fractions": merged_fractions,
            "fixed_tables": fixed_tables,
            "math_normalizations": math_normalizations,
            "question_count": len(questions),
            "answer_keys_found": answer_keys_found,
        },
    )

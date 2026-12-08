"""Lightweight CPU OCR engines (VieSVTR v7 ONNX, Tesseract Best, RapidOCR, Pix2Text MFR-1.5 ONNX)."""

from __future__ import annotations

import importlib.util
import logging
import math
import os
import re
import shutil
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import onnxruntime as ort
import pytesseract
from PIL import Image, ImageDraw, ImageOps

from app.config import OcrSettings
from app.figure_detector import (
    detect_figure_and_table_regions,
    is_figure_halo_label,
    strip_table_border_lines,
)
from app.pdf_utils import composite_white_bg, normalize_image_for_ocr
from app.schemas import BlockOut

logger = logging.getLogger(__name__)

VIESVTR_URL = (
    "https://huggingface.co/ngocthua830/viesvtr/resolve/main/weights/viesvtr_v7.onnx"
)
P2T_MFD_URL = (
    "https://huggingface.co/breezedeus/pix2text-mfd-1.5/resolve/main/pix2text-mfd-1.5.onnx"
)
P2T_MFR_FILES = {
    "encoder_model.onnx": (
        "https://huggingface.co/breezedeus/pix2text-mfr-1.5/resolve/main/encoder_model.onnx"
    ),
    "decoder_model.onnx": (
        "https://huggingface.co/breezedeus/pix2text-mfr-1.5/resolve/main/decoder_model.onnx"
    ),
    "tokenizer.json": (
        "https://huggingface.co/breezedeus/pix2text-mfr-1.5/resolve/main/tokenizer.json"
    ),
}

VIETOCR_VOCAB = (
    "aAàÀảẢãÃáÁạẠăĂằẰẳẲẵẴắẮặẶâÂầẦẩẨẫẪấẤậẬbBcCdDđĐeEèÈẻẺẽẼéÉẹẸêÊềỀểỂễỄếẾệỆ"
    "fFgGhHiIìÌỉỈĩĨíÍịỊjJkKlLmMnNoOòÒỏỎõÕóÓọỌôÔồỒổỔỗỖốỐộỘơƠờỜởỞỡỠớỚợỢpPqQrR"
    "sStTuUùÙủỦũŨúÚụỤưƯừỪửỬữỮứỨựỰvVwWxXyYỳỲỷỶỹỸýÝỵỴzZ0123456789"
    "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~ "
)
_VIESVTR_I2C: dict[int, str] = {idx + 1: ch for idx, ch in enumerate(VIETOCR_VOCAB)}

_INTERVAL_RE = re.compile(r"^[\[(]\s*-?\d+(?:[.,]\d+)?\s*[;:]\s*-?\d+(?:[.,]\d+)?\s*[\])]$")
_NUM_RE = re.compile(r"^-?\d+(?:[.,]\d+)?$")


def _ensure_model_file(url: str, dest_path: Path) -> Path:
    """Download an ONNX/tokenizer artifact atomically into the persistent model cache."""
    if dest_path.is_file() and dest_path.stat().st_size > 0:
        return dest_path
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest_path.with_suffix(dest_path.suffix + ".tmp")
    logger.info("Đang tải model OCR %s -> %s", url, dest_path)
    try:
        urllib.request.urlretrieve(url, tmp_path)
        tmp_path.replace(dest_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return dest_path


def _unwrap_cmd_braces(text: str) -> str:
    """Unwrap redundant '{...}' wrapping a single brace-balanced '\\cmd{...}{...}' block."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "{" and i + 1 < n and text[i + 1] == "\\":
            depth = 0
            j = i
            while j < n:
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if depth == 0 and j < n:
                inner = text[i + 1 : j]
                # Ensure inner is a single command expression without top-level operators
                # (only unwrap if the closing '}' of the command arguments reaches j)
                cmd_match = re.match(r"^\\[a-zA-Z]+", inner)
                if cmd_match:
                    k = cmd_match.end()
                    inner_depth = 0
                    reaches_end = True
                    while k < len(inner):
                        if inner[k] == "{":
                            inner_depth += 1
                        elif inner[k] == "}":
                            inner_depth -= 1
                        elif inner_depth == 0 and inner[k] not in " \t":
                            reaches_end = False
                            break
                        k += 1
                    if reaches_end and inner_depth == 0:
                        prev_s = "".join(out).rstrip()
                        is_macro_arg = prev_s.endswith(("}", "]", "^", "_")) or bool(
                            re.search(r"\\[a-zA-Z]+$", prev_s)
                        )
                        if not is_macro_arg:
                            out.append(inner)
                            i = j + 1
                            continue
        out.append(text[i])
        i += 1
    return "".join(out)


def _balance_katex_delimiters(text: str) -> str:
    """Repair unmatched braces, \\left/\\right pairs, and truncated environments for KaTeX."""
    if not text:
        return ""
    # Strip spurious escaped closing braces emitted by MFR inside font groups (e.g. {\bf{C a u \}})
    text = re.sub(
        r"(\\(?:bf|rm|mathrm|mathbf|mathit|textit|text)\s*\{[^{}]*?)\\\}(\s*(?:\d+\s*)?\})",
        r"\1\2",
        text,
    )
    out_chars: list[str] = []
    env_brace_stack: list[tuple[str, int]] = []
    depth = 0
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("\\begin{", i):
            m_env = re.match(r"\\begin\{([a-zA-Z*]+)\}", text[i:])
            if m_env:
                env_brace_stack.append((m_env.group(1), depth))
                out_chars.append(m_env.group(0))
                i += len(m_env.group(0))
                continue
        if text.startswith("\\end{", i):
            m_env = re.match(r"\\end\{([a-zA-Z*]+)\}", text[i:])
            if m_env and env_brace_stack and env_brace_stack[-1][0] == m_env.group(1):
                _, base_d = env_brace_stack.pop()
                while depth > base_d:
                    out_chars.append("}")
                    depth -= 1
                out_chars.append(m_env.group(0))
                i += len(m_env.group(0))
                continue
        ch = text[i]
        if ch == "&" and env_brace_stack:
            base_d = env_brace_stack[-1][1]
            while depth > base_d:
                out_chars.append("}")
                depth -= 1
            out_chars.append(ch)
            i += 1
            continue
        if ch == "\\" and i + 1 < n and text[i + 1] == "\\" and env_brace_stack:
            base_d = env_brace_stack[-1][1]
            while depth > base_d:
                out_chars.append("}")
                depth -= 1
            out_chars.append("\\\\")
            i += 2
            continue
        if ch == "\\" and i + 1 < n and text[i + 1] in "{}\\":
            out_chars.append(text[i : i + 2])
            i += 2
            continue
        if ch == "{":
            depth += 1
            out_chars.append(ch)
        elif ch == "}":
            min_d = env_brace_stack[-1][1] if env_brace_stack else 0
            if depth > min_d:
                depth -= 1
                out_chars.append(ch)
        else:
            out_chars.append(ch)
        i += 1

    out = "".join(out_chars).strip()

    # Balance \left vs \right before closing remaining open environments
    n_left = len(re.findall(r"\\left(?:\s*\\?[(\[{\\|.]|\s+)", out))
    n_right = len(re.findall(r"\\right(?:\s*\\?[)\]}\\|.]|\s+)", out))
    top_base = env_brace_stack[-1][1] if env_brace_stack else 0
    if n_left > n_right:
        if depth > top_base:
            out += "}" * (depth - top_base)
            depth = top_base
        out += r" \right." * (n_left - n_right)

    while env_brace_stack:
        env_name, base_d = env_brace_stack.pop()
        if depth > base_d:
            out += "}" * (depth - base_d)
            depth = base_d
        out += f" \\end{{{env_name}}}"

    if depth > 0:
        out += "}" * depth

    out = re.sub(r"(?<!\\)\\+\s*$", "", out).strip()
    out = re.sub(r"^\s*\\\}\s*", "", out).strip()
    return re.sub(r"\s{2,}", " ", out).strip()


def clean_latex_output(raw: str) -> str:
    """Clean spacing and border noise artifacts produced by Pix2Text MFR-1.5 into crisp KaTeX/LaTeX."""
    text = (raw or "").strip()
    if not text:
        return ""

    # Drop spacing/style macros commonly injected by Pix2Text MFR
    text = re.sub(
        r"\\(?:textstyle|scriptstyle|scriptscriptstyle|small|normalsize|large|Large|LARGE|huge|Huge|tiny|footnotesize)\b\s*",
        "",
        text,
    )
    text = re.sub(r"\\space\b\s*", " ", text)
    text = text.replace(r"\cfrac", r"\frac")
    text = text.replace(r"\underrightarrow", r"\overrightarrow")
    text = text.replace(r"\underleftarrow", r"\overleftarrow")
    text = text.replace(r"\omicron", "o")
    text = text.replace(r"\colon", ":")
    text = re.sub(r"\\boldsymbol\s*\{\s*([^}]+)\s*\}", r"\1", text)
    text = re.sub(r"\\boldsymbol\s+([a-zA-Z0-9])", r"\1", text)
    text = re.sub(r"\\frac\{\}\s*", "", text)
    text = re.sub(r"\\frac\s*\{\s*\\i\s*\}", r"\\frac{1}", text)
    text = re.sub(r"\\frac\s+([0-9a-zA-Z])\s*([0-9a-zA-Z])(?![0-9a-zA-Z])", r"\\frac{\1}{\2}", text)
    text = re.sub(r"\\frac\{([^{}]+?[0-9a-zA-Z)])\s+\{([^{}]+)\}\}(?!\s*\{)", r"\\frac{\1}{\2}", text)
    text = re.sub(r"\\underset\s*\\prec\s*\{([^}]+)\}", r"\1", text)
    text = re.sub(r"\\d\s*\{\s*([^}]*)\s*\}", r"\1", text)
    text = re.sub(r"\\d(?![a-zA-Z])\s*", "", text)
    text = re.sub(r"\\sp(?![a-zA-Z])\s*", "", text)
    text = text.replace(r"\underbar", r"\underline")
    text = re.sub(r"\\begin\{([a-zA-Z*]+)\}\s*\\end\{\1\}", "", text)
    text = re.sub(r"\\dot\s*\\vec", r"\\vec", text)
    text = re.sub(r"\\overrightarrow\s*\\underline\s*\{", r"\\overrightarrow{", text)
    text = re.sub(r"\\underline\s*\{\s*([^}]+)\s*\}", r"\1", text)
    text = re.sub(r"\\overline\s*\{\{\s*(\[[0-9.,;\s]+\))\s*\}\}", r"\1", text)
    text = re.sub(r"\\overline\s*\{\s*(\[[0-9.,;\s]+\))\s*\}", r"\1", text)
    text = re.sub(r"\\frac\s*\\(?:bar|tilde|hat|check|dot)\s*\{", r"\\frac{", text)
    text = re.sub(r"\\widetilde\s*\\overrightarrow", r"\\overrightarrow", text)
    text = re.sub(r"\\widetilde\s*\{\s*\\overrightarrow", r"{\\overrightarrow", text)
    text = re.sub(
        r"\\overset\s*(?:\\[a-zA-Z]+\s*\{\}|\{\\[a-zA-Z]+\{\}\})\s*\\overrightarrow",
        r"\\overrightarrow",
        text,
    )
    text = re.sub(r"\\overrightarrow\s*\{\s*(\\overrightarrow\{[^{}]+\})\s*\}", r"\1", text)
    text = re.sub(r"(?:\\overrightarrow\s*){2,}", r"\\overrightarrow", text)
    text = re.sub(
        r"\\(?:dot|check|acute|grave|breve|mathring)\s*\{\s*(\\overrightarrow\{[^{}]+\})\s*\}",
        r"\1",
        text,
    )
    text = re.sub(
        r"\\(?:dot|check|acute|grave|breve|mathring)\s*(?=\\(?:overrightarrow|vec)\b)",
        "",
        text,
    )
    text = re.sub(r"\\overset\s*\{\s*\\symbol\{[^}]*\}\s*\}\s*\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\overset\s*\\symbol\{[^}]*\}", "", text)
    text = re.sub(
        r"\\overset\s*\{\s*\\(?:check|circ|sim|bar|dot|tilde|hat|acute|grave|breve)\s*\}\s*\{([^}]*)\}",
        r"\1",
        text,
    )
    text = re.sub(
        r"\\overset\s*\\(?:check|circ|sim|bar|dot|tilde|hat|acute|grave|breve)\s*\{([^}]*)\}",
        r"\1",
        text,
    )
    text = re.sub(r"\\(?:Bigg|bigg|Big|big)[lr]?\b\s*", "", text)
    text = re.sub(r"\\widetilde\s*\{(\d+)\}", r"\1", text)
    text = re.sub(r"\\(['`\"])\s*", "", text)
    text = re.sub(r"\\root\b\s*", "", text)
    text = re.sub(r"\\sb(?![a-zA-Z])\s*(\{[^{}]*\}|\\[a-zA-Z]+|[A-Za-z0-9])", r"_{\1}", text)
    text = re.sub(r"\\sb(?![a-zA-Z])\s*", "", text)
    text = re.sub(r"\\o(?![a-zA-Z])\s*\{([^}]*)\}", r"o(\1)", text)
    text = re.sub(r"\\o(?![a-zA-Z])\s*", "o", text)
    text = re.sub(r"\\overset\s*(?:\\Gamma|\\sim)\s*\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\underset\s*(?:\{\s*\\circ\s*\}|\\circ|\.)\s*\{([^}]+)\}", r"\1", text)
    text = re.sub(r"\\underset\s*(?:\{\s*\\circ\s*\}|\\circ|\.)\s*", "", text)
    text = re.sub(r"\\underset\s*\{\s*\.\s*\.\s*\}\s*\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\phantom\s*\{[^}]*\}\s*", "", text)
    text = re.sub(
        r"\\stackrel\s*(?:\{\s*\\(?:smile|frown|breve|check|bar|dot|tilde)\s*\}|\\(?:smile|frown|breve|check|bar|dot|tilde))\s*\{?([^{}\s]+)\}?",
        r"\1",
        text,
    )
    text = re.sub(
        r"\\underset\s*\{([^}]*)\}\s*(?:\\overset\s*\{\\sim\}\s*)?\{\\operatorname\*\s*\{\s*l\s*i\s*m\s*\}\}",
        r"\\lim_{\1}",
        text,
    )
    text = re.sub(r"\\underset\s*\{([^}]*)\}\s*(?:\\overset\s*\{\\sim\}\s*)?\\operatorname\*\s*\{\s*l\s*i\s*m\s*\}", r"\\lim_{\1}", text)
    text = re.sub(r"\\ref\s*\{([^}]*)\}", r"\\mathrm{\1}", text)
    text = re.sub(r"\\protect\b\s*", "", text)
    text = re.sub(r"\\mathsf\s*\{\s*([^}]*)\s*\}", r"\1", text)
    text = re.sub(r"\\mathsf\b\s*", "", text)
    text = re.sub(r"\\b(?![a-zA-Z])\s*", "", text)
    text = re.sub(r"=\s*0\u0338", r"\\ne 0", text)
    text = text.replace("\u0338", "")
    # Strip stacked accent macros invalid in KaTeX (e.g. \grave\hat{0}) & MFR ink-dot/acute smudges on capitals
    text = re.sub(
        r"\\(?:grave|acute|breve|check|mathring)\s*\\(?:hat|bar|tilde|vec|mathrm|mathit|mathbf)\s*\{([^}]*)\}",
        r"\1",
        text,
    )
    text = re.sub(r"\\(?:acute|grave|dot|check|breve)\s*\{\s*([A-Za-z0-9_^{}]+)\s*\}", r"\1", text)
    text = re.sub(r"(\\overrightarrow\{[^{}]*?)\\(?:acute|grave|dot)\s*([A-Za-z])", r"\1\2", text)
    text = re.sub(r"\\(?:acute|grave|dot|check|breve)\s+([A-Za-z0-9])\b", r"\1", text)
    # Remove spurious border dots/characters occasionally read from punctuation outside cropped box
    text = re.sub(r"^\s*\\(?:cdot|therefore|because)\s+", "", text)
    text = re.sub(r"^\s*\\delta\s*(?:\\[,;!]\s*)?(?=(?:[a-zA-Z]\s*=|\\overrightarrow))", "", text)
    text = re.sub(r"(?<=\d)\s*\\[,;!]\s*(?=\d)", "", text)
    text = re.sub(r"\s*\\[,;!]\s*", " ", text)

    # Merge isolated spaced digits such as '2 0 2 4 x + 2 0 2 5' -> '2024x + 2025'
    text = re.sub(r"(?<=\d)\s+(?=\d)", "", text)
    text = re.sub(r"(?<=\d)\s+(?=[a-zA-Z]\b)", "", text)

    # Tighten spaces inside braces, command arguments, sub/superscripts, and parens
    # without eating spaces before '{' that follow operators like '=' or '+'
    text = re.sub(r"(\\[a-zA-Z]+)\s+\{", r"\1{", text)
    text = re.sub(r"\}\s+\{", "}{", text)
    text = re.sub(r"\{\s+", "{", text)
    text = re.sub(r"\s+\}", "}", text)
    text = re.sub(r"\s*([_^])\s*", r"\1", text)
    text = re.sub(r"\(\s+", "(", text)
    text = re.sub(r"\s+\)", ")", text)
    text = re.sub(r"\s{2,}", " ", text).strip()

    text = _unwrap_cmd_braces(text)
    for _fn in ("sin", "cos", "tan", "cot", "log", "ln", "lim", "max", "min"):
        _spaced = r"\s*".join(_fn)
        text = re.sub(rf"\\operatorname\*?\s*\{{\s*{_spaced}\s*\}}", rf"\\{_fn}", text)
    text = re.sub(r"\\frac\{\}\s*", "", text)
    text = re.sub(r"\\frac\{([^{}]+?[0-9a-zA-Z)])\s+\{([^{}]+)\}\}(?!\s*\{)", r"\\frac{\1}{\2}", text)
    text = re.sub(r"\\overrightarrow\s*\{\s*(\\overrightarrow\{[^{}]+\})\s*\}", r"\1", text)
    text = re.sub(r"(?:\\overrightarrow\s*){2,}", r"\\overrightarrow", text)
    text = re.sub(
        r"\\(?:dot|check|acute|grave|breve|mathring)\s*\{\s*(\\overrightarrow\{[^{}]+\})\s*\}",
        r"\1",
        text,
    )
    text = re.sub(
        r"\\(?:dot|check|acute|grave|breve|mathring)\s*(?=\\(?:overrightarrow|vec)\b)",
        "",
        text,
    )
    text = re.sub(
        r"\\overset\s*\{\s*\\(?:check|circ|sim|bar|dot|tilde|hat|acute|grave|breve)\s*\}\s*\{([^}]*)\}",
        r"\1",
        text,
    )
    text = re.sub(
        r"\\overset\s*\\(?:check|circ|sim|bar|dot|tilde|hat|acute|grave|breve)\s*\{([^}]*)\}",
        r"\1",
        text,
    )
    text = re.sub(r"\\(?:acute|grave|dot|check|breve)\s*\{\s*([A-Za-z0-9_^{}]+)\s*\}", r"\1", text)
    text = re.sub(r"\\(?:acute|grave|dot|check|breve)\s+([A-Za-z0-9])\b", r"\1", text)
    text = re.sub(r"\\d\s*\{\s*([^}]*)\s*\}", r"\1", text)
    text = re.sub(r"\\d(?![a-zA-Z])\s*", "", text)
    text = re.sub(r"\\sp(?![a-zA-Z])\s*", "", text)
    text = text.replace(r"\colon", ":")

    for _ in range(4):
        new_t = re.sub(r"\\textsc\s*\{([^{}]*)\}", r"\\mathrm{\1}", text)
        new_t = re.sub(r"\\mathrm\s*\{\s*\}", "", new_t)
        if new_t == text:
            break
        text = new_t
    text = re.sub(r"\\root\b\s*", "", text)
    text = re.sub(r"\\sb(?![a-zA-Z])\s*(\{[^{}]*\}|\\[a-zA-Z]+|[A-Za-z0-9])", r"_{\1}", text)
    text = re.sub(r"\\sb(?![a-zA-Z])\s*", "", text)
    text = re.sub(r"\\o(?![a-zA-Z])\s*\{([^}]*)\}", r"o(\1)", text)
    text = re.sub(r"\\o(?![a-zA-Z])\s*", "o", text)
    text = re.sub(
        r"(\\overrightarrow\{)([^{}]+)(\})",
        lambda m: (
            m.group(1)
            + re.sub(r"(\\prime)(?=[A-Za-z])", r"\1 ", re.sub(r"\s+", "", m.group(2)))
            + m.group(3)
        ),
        text,
    )
    text = re.sub(r"(\\prime)(?=[A-Za-z])", r"\1 ", text)
    text = re.sub(r"\\operatorname\*\s*\{\s*l\s*i\s*m\s*\}", r"\\lim", text)
    text = re.sub(
        r"\\underset\s*\{([^}]*)\}\s*(?:\\overset\s*(?:\{\\sim\}|\\sim)\s*)?(?:\{\\lim\}|\\lim)",
        r"\\lim_{\1}",
        text,
    )
    text = re.sub(
        r"\\underset\s*\.\s*(?:\\overset\s*(?:\{\\sim\}|\\sim)\s*)?(?:\{\\lim\}|\\lim)",
        r"\\lim",
        text,
    )
    text = re.sub(r"\\begin\{([a-zA-Z*]+)\}\s*\\end\{\1\}", "", text)
    text = re.sub(r"=\s*0?\u0338", r"\\ne 0", text)
    text = text.replace("\u0338", "")
    # Second-pass KaTeX safety after unwrapping braces
    text = re.sub(r"\\boldsymbol\s*\{\s*([^}]+)\s*\}", r"\1", text)
    text = re.sub(r"\\boldsymbol\s+([a-zA-Z0-9])", r"\1", text)
    text = re.sub(r"\\underset\s*(?:\{\s*\\circ\s*\}|\\circ|\.)\s*\{([^}]+)\}", r"\1", text)
    text = re.sub(r"\\underset\s*(?:\{\s*\\circ\s*\}|\\circ|\.)\s*", "", text)
    text = re.sub(r"\\underset\s*\{\s*\.\s*\.\s*\}\s*\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\phantom\s*\{[^}]*\}\s*", "", text)
    text = re.sub(
        r"\\stackrel\s*(?:\{\s*\\(?:smile|frown|breve|check|bar|dot|tilde)\s*\}|\\(?:smile|frown|breve|check|bar|dot|tilde))\s*\{?([^{}\s]+)\}?",
        r"\1",
        text,
    )
    text = re.sub(r"\\frac\s+([0-9a-zA-Z])\s*([0-9a-zA-Z])(?![0-9a-zA-Z])", r"\\frac{\1}{\2}", text)
    text = re.sub(r"\\frac\s*\\(?:bar|tilde|hat|check|dot)\s*\{", r"\\frac{", text)
    text = re.sub(r"\\frac\s*\\sqrt\s*(\{[^{}]+\})", r"\\frac{\\sqrt\1}", text)
    text = re.sub(
        r"\\overset\s*(?:\\[a-zA-Z]+\s*\{\}|\{\\[a-zA-Z]+\{\}\})\s*(?=\\(?:vec|overrightarrow))",
        "",
        text,
    )
    text = re.sub(r"\\overset\s*\{\s*\\symbol\{[^}]*\}\s*\}\s*\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\overset\s*\\symbol\{[^}]*\}", "", text)

    # Strip spurious border noise (e.g. leading '\}', trailing '{\mathfrak{c}}', '\triangleleft', ';', '\$', '._\rho')
    text = re.sub(r"^\s*\\\}\s*", "", text)
    text = re.sub(r"\s*\\\$\s*$", "", text)
    text = re.sub(r"\s*\._\\[a-zA-Z]+\s*$", "", text)
    text = re.sub(
        r"\s*(?:\\mathfrak\{[a-zA-Z]\}|\\(?:triangleleft|triangleright)|[;,])\s*$",
        "",
        text,
    ).strip()
    text = re.sub(r"(?<=\d)\s*(?:\{\s*,\s*\}|,)\s*(?=\d)", ",", text)
    text = re.sub(r"^\s*\^\s*\{?\(([^()]+)\)\}?\s*$", r"(\1)", text)

    # Unwrap a redundant outer {...} pair if the entire formula is wrapped inside one
    while text.startswith("{") and text.endswith("}"):
        depth = 0
        wraps_all = True
        for i, ch in enumerate(text):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0 and i < len(text) - 1:
                    wraps_all = False
                    break
        if wraps_all and depth == 0:
            text = text[1:-1].strip()
        else:
            break

    # Tighten spaced uppercase geometry vertex names like 'A M', 'B M', 'A B C', 'P Q G F'
    for _ in range(4):
        new_t = re.sub(r"(?<![\\a-zA-Z])([A-Z])\s+(?=[A-Z](?![a-z]))", r"\1", text)
        if new_t == text:
            break
        text = new_t

    # Normalize MFR visual spacing noise, '%' misreads, and \bot -> \perp
    text = re.sub(r"(?<=\d)\s*\\mathcal\s*\{\s*[YV]\s*\}\s*_\s*\{?\s*0\s*\}?", r"\\%", text)
    text = re.sub(r"\\bot\b", r"\\perp", text)
    text = text.replace(r"\dotsb", r"\cdots")
    text = re.sub(r"\\bigstar\b\s*", "", text)
    text = re.sub(r"\\tt\b\s*", "", text)
    text = re.sub(r"(?<!\\)~", " ", text)
    text = re.sub(r"(?<!\\)\\[ \t]+", " ", text)

    # Tighten spaced short unit/paren tokens inside \mathrm{...} like '\mathrm{~ (k m)}' -> '\mathrm{(km)}' or '\mathrm{k m / h}' -> '\mathrm{km/h}'
    text = re.sub(
        r"\\mathrm\{\s*~?\s*(\(?\s*[a-zA-Z0-9](?:(?:\s+|\s*/\s*)[a-zA-Z0-9]){1,5}\s*\)?)\s*\}",
        lambda m: r"\mathrm{" + re.sub(r"\s+", "", m.group(1)) + "}",
        text,
    )
    text = re.sub(r"([A-Za-z])_\{([0-9A-Za-z])\s+([+\-=,])", r"\1_{\2} \3", text)

    balanced = _balance_katex_delimiters(text)
    return re.sub(
        r"\\fbox\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}",
        lambda m: rf"\boxed{{{m.group(1)}}}" if re.search(r"[\\^_=+\-]", m.group(1)) else m.group(0),
        balanced,
    )


def _is_table_row_cells(cells: list[str]) -> bool:
    if len(cells) < 4:
        return False
    interval_hits = sum(1 for c in cells if _INTERVAL_RE.match(c.strip()))
    num_hits = sum(1 for c in cells[1:] if _NUM_RE.match(c.strip()))
    if interval_hits >= 2:
        return True
    if num_hits >= max(3, len(cells) - 2):
        return True
    return False


def format_blocks_to_markdown(blocks: list[BlockOut]) -> str:
    """Group bounding boxes into natural reading-order lines and Markdown table rows."""
    positioned: list[tuple[int, int, int, int, str, str]] = []
    unpositioned: list[str] = []

    for b in blocks:
        txt = (b.content or "").strip()
        if not txt:
            continue
        if b.bbox and len(b.bbox) == 4:
            x1, y1, x2, y2 = b.bbox
            positioned.append((y1, y2, x1, x2, txt, b.label))
        else:
            unpositioned.append(txt)

    if not positioned:
        return "\n".join(unpositioned)

    text_pos = [p for p in positioned if p[5] != "formula"]
    formula_pos = [p for p in positioned if p[5] == "formula"]

    # Pass 1: Cluster non-formula text blocks into reading rows (never glue vertically stacked boxes)
    text_pos.sort(key=lambda t: ((t[0] + t[1]) / 2.0, t[2]))
    rows: list[dict[str, Any]] = []
    for y1, y2, x1, x2, txt, lbl in text_pos:
        cy = (y1 + y2) / 2.0
        h = max(1, y2 - y1)
        w = max(1, x2 - x1)
        placed = False
        for row in rows:
            ry1, ry2 = row["y1"], row["y2"]
            rcy = (ry1 + ry2) / 2.0
            rh = max(1, ry2 - ry1)
            if abs(cy - rcy) < 0.55 * min(h, rh):
                # Do not merge vertically stacked boxes overlapping horizontally
                h_stacked = any(
                    max(0, min(cx2, x2) - max(cx1, x1)) >= 0.30 * min(w, max(1, cx2 - cx1))
                    and abs(((cy1 + cy2) / 2.0) - cy) >= 0.55 * min(h, max(1, cy2 - cy1))
                    for cx1, cx2, _, _, cy1, cy2 in row["cells"]
                )
                if h_stacked:
                    continue
                row["cells"].append((x1, x2, txt, lbl, y1, y2))
                row["y1"] = min(ry1, y1)
                row["y2"] = max(ry2, y2)
                placed = True
                break
        if not placed:
            rows.append({"y1": y1, "y2": y2, "cells": [(x1, x2, txt, lbl, y1, y2)]})

    # Pass 2: Attach each formula block to the single best matching text row (without expanding row bounds)
    formula_pos.sort(key=lambda t: ((t[0] + t[1]) / 2.0, t[2]))
    for y1, y2, x1, x2, txt, lbl in formula_pos:
        cy = (y1 + y2) / 2.0
        h = max(1, y2 - y1)
        best_row: dict[str, Any] | None = None
        best_score = -1.0
        for row in rows:
            ry1, ry2 = row["y1"], row["y2"]
            rcy = (ry1 + ry2) / 2.0
            rh = max(1, ry2 - ry1)
            overlap_y = max(0, min(ry2, y2) - max(ry1, y1))
            if overlap_y >= 0.40 * min(h, rh):
                score = (overlap_y / float(max(1, min(h, rh)))) - (abs(cy - rcy) / 1000.0)
                if score > best_score:
                    best_score = score
                    best_row = row
        if best_row is not None:
            best_row["cells"].append((x1, x2, txt, lbl, y1, y2))
        else:
            rows.append({"y1": y1, "y2": y2, "cells": [(x1, x2, txt, lbl, y1, y2)]})

    rows.sort(key=lambda r: (r["y1"] + r["y2"]) / 2.0)

    lines_out: list[str] = []
    active_table_cols: int | None = None

    for row in rows:
        cells_sorted = sorted(row["cells"], key=lambda c: c[0])
        texts = [c[2] for c in cells_sorted]

        if _is_table_row_cells(texts):
            escaped = [t.replace("|", "\\|") for t in texts]
            md_row = "| " + " | ".join(escaped) + " |"
            if active_table_cols is None:
                lines_out.append(md_row)
                lines_out.append("| " + " | ".join(["---"] * len(escaped)) + " |")
                active_table_cols = len(escaped)
            elif active_table_cols == len(escaped):
                lines_out.append(md_row)
            else:
                lines_out.append("")
                lines_out.append(md_row)
                lines_out.append("| " + " | ".join(["---"] * len(escaped)) + " |")
                active_table_cols = len(escaped)
            continue

        active_table_cols = None
        if len(texts) == 1:
            line = texts[0]
        else:
            joined_parts: list[str] = [texts[0]]
            for prev, curr in zip(cells_sorted, cells_sorted[1:], strict=False):
                gap = curr[0] - prev[1]
                prev_is_opt = bool(re.match(r"^(?:[A-D]\.|[a-d]\))$", prev[2].strip()))
                if prev_is_opt and curr[3] == "formula" and gap <= 36:
                    sep = " "
                elif gap > 26:
                    sep = "   "
                else:
                    sep = " "
                joined_parts.append(sep + curr[2])
            line = "".join(joined_parts)
        line = re.sub(r"\s*\.\$\s*\.+", "$.", line)
        line = re.sub(r"\$\s+\.", "$.", line)
        lines_out.append(line)

    lines_out.extend(unpositioned)
    return "\n".join(lines_out)


def _coerce_box_coords(box: Any, width: int, height: int) -> list[int] | None:
    if box is None:
        return None
    try:
        pts = np.asarray(box, dtype=float)
        if pts.ndim == 2 and pts.shape[0] >= 4 and pts.shape[1] >= 2:
            x1 = max(0, min(width, int(round(float(pts[:, 0].min())))))
            y1 = max(0, min(height, int(round(float(pts[:, 1].min())))))
            x2 = max(0, min(width, int(round(float(pts[:, 0].max())))))
            y2 = max(0, min(height, int(round(float(pts[:, 1].max())))))
            if x2 > x1 and y2 > y1:
                return [x1, y1, x2, y2]
        elif pts.ndim == 1 and pts.shape[0] == 4:
            x1, y1, x2, y2 = (int(round(float(v))) for v in pts.tolist())
            x1 = max(0, min(width, x1))
            y1 = max(0, min(height, y1))
            x2 = max(0, min(width, x2))
            y2 = max(0, min(height, y2))
            if x2 > x1 and y2 > y1:
                return [x1, y1, x2, y2]
    except Exception:
        return None
    return None


def _rescale_bbox(
    bbox: list[int] | None, src_size: tuple[int, int], dst_size: tuple[int, int]
) -> list[int] | None:
    if bbox is None or src_size == dst_size:
        return bbox
    sx = dst_size[0] / float(max(1, src_size[0]))
    sy = dst_size[1] / float(max(1, src_size[1]))
    x1 = max(0, min(dst_size[0], int(round(bbox[0] * sx))))
    y1 = max(0, min(dst_size[1], int(round(bbox[1] * sy))))
    x2 = max(x1 + 1, min(dst_size[0], int(round(bbox[2] * sx))))
    y2 = max(y1 + 1, min(dst_size[1], int(round(bbox[3] * sy))))
    return [x1, y1, x2, y2]


def _dedupe_nested_formula_boxes(
    boxes: list[dict[str, Any]], norm_width: int
) -> list[dict[str, Any]]:
    """Remove duplicate/nested MFD detections while keeping detailed sub-formulas."""
    filtered: list[dict[str, Any]] = []
    for item in boxes:
        x1, y1, x2, y2 = item["bbox"]
        bw, bh = x2 - x1, y2 - y1
        # Ignore noisy tiny single-glyph detections unless tall enough for fractions/powers
        if bw < 20 or (bw < 28 and bh < 34):
            continue
        filtered.append(item)

    n = len(filtered)
    drop: set[int] = set()
    wide_thresh = max(340, int(round(norm_width * 0.24)))

    for i in range(n):
        if i in drop:
            continue
        bx1, by1, bx2, by2 = filtered[i]["bbox"]
        area_i = max(1, (bx2 - bx1) * (by2 - by1))
        children: list[int] = []
        for j in range(n):
            if i == j or j in drop:
                continue
            cx1, cy1, cx2, cy2 = filtered[j]["bbox"]
            area_j = max(1, (cx2 - cx1) * (cy2 - cy1))
            ix1, iy1 = max(bx1, cx1), max(by1, cy1)
            ix2, iy2 = min(bx2, cx2), min(by2, cy2)
            if ix2 > ix1 and iy2 > iy1:
                inter = (ix2 - ix1) * (iy2 - iy1)
                if inter / float(min(area_i, area_j)) >= 0.65:
                    if area_i > area_j * 1.4:
                        children.append(j)
        if (bx2 - bx1) > wide_thresh and len(children) >= 2:
            drop.add(i)

    kept_step1 = [filtered[idx] for idx in range(n) if idx not in drop]
    kept_step1.sort(key=lambda b: b["conf"], reverse=True)
    final: list[dict[str, Any]] = []
    for cand in kept_step1:
        cx1, cy1, cx2, cy2 = cand["bbox"]
        c_area = max(1, (cx2 - cx1) * (cy2 - cy1))
        overlaps_existing = False
        for prev in final:
            px1, py1, px2, py2 = prev["bbox"]
            p_area = max(1, (px2 - px1) * (py2 - py1))
            ix1, iy1 = max(cx1, px1), max(cy1, py1)
            ix2, iy2 = min(cx2, px2), min(cy2, py2)
            if ix2 > ix1 and iy2 > iy1:
                inter = (ix2 - ix1) * (iy2 - iy1)
                if inter / float(min(c_area, p_area)) >= 0.65:
                    overlaps_existing = True
                    break
        if not overlaps_existing:
            final.append(cand)
    return final


class LightweightOcrEngines:
    """Lazy-initialized, thread-safe wrapper around optimized CPU OCR ONNX & Tesseract engines."""

    def __init__(self, settings: OcrSettings) -> None:
        self._settings = settings
        self._lock = threading.Lock()
        self._det_only: Any = None
        self._rapidocr_full: Any = None
        self._viesvtr_sess: Any = None
        self._viesvtr_inp: str = ""
        self._p2t_mfd: Any = None
        self._p2t_enc: Any = None
        self._p2t_dec: Any = None
        self._p2t_tok: Any = None

    def check_availability(self) -> dict[str, bool]:
        has_onnx = importlib.util.find_spec("onnxruntime") is not None
        has_rapid = importlib.util.find_spec("rapidocr") is not None
        has_tok = importlib.util.find_spec("tokenizers") is not None
        return {
            "pix2text_mfd_onnx": has_onnx,
            "viesvtr_onnx": has_onnx and has_rapid,
            "tesseract_best": shutil.which("tesseract") is not None,
            "rapidocr_onnx": has_onnx and has_rapid,
            "pix2text_mfr_onnx": has_onnx and has_tok,
        }

    def _ort_options(self) -> ort.SessionOptions:
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = max(1, int(self._settings.cpu_threads))
        opts.inter_op_num_threads = 1
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        return opts

    def _get_det_only(self) -> Any:
        if self._det_only is None:
            os.environ.setdefault("OMP_NUM_THREADS", str(self._settings.cpu_threads))
            os.environ.setdefault("ORT_INTRA_OP_NUM_THREADS", str(self._settings.cpu_threads))
            from rapidocr import RapidOCR

            logger.info("Khởi tạo RapidOCR DET-only (ONNX CPU)...")
            self._det_only = RapidOCR(
                params={
                    "Global.use_cls": False,
                    "Global.use_rec": False,
                    "EngineConfig.onnxruntime.intra_op_num_threads": max(
                        1, int(self._settings.cpu_threads)
                    ),
                }
            )
        return self._det_only

    def _get_rapidocr_full(self) -> Any:
        if self._rapidocr_full is None:
            os.environ.setdefault("OMP_NUM_THREADS", str(self._settings.cpu_threads))
            os.environ.setdefault("ORT_INTRA_OP_NUM_THREADS", str(self._settings.cpu_threads))
            from rapidocr import RapidOCR

            logger.info("Khởi tạo RapidOCR full (ONNX CPU)...")
            self._rapidocr_full = RapidOCR()
        return self._rapidocr_full

    def _get_viesvtr(self) -> tuple[Any, str]:
        if self._viesvtr_sess is None:
            model_path = Path(self._settings.models_dir) / "viesvtr_v7.onnx"
            _ensure_model_file(VIESVTR_URL, model_path)
            self._viesvtr_sess = ort.InferenceSession(
                str(model_path),
                self._ort_options(),
                providers=["CPUExecutionProvider"],
            )
            self._viesvtr_inp = self._viesvtr_sess.get_inputs()[0].name
        return self._viesvtr_sess, self._viesvtr_inp

    def _get_p2t_mfd(self) -> Any:
        if self._p2t_mfd is None:
            model_path = Path(self._settings.models_dir) / "pix2text-mfd-1.5.onnx"
            _ensure_model_file(P2T_MFD_URL, model_path)
            logger.info("Khởi tạo Pix2Text MFD-1.5 (ONNX CPU)...")
            self._p2t_mfd = ort.InferenceSession(
                str(model_path),
                self._ort_options(),
                providers=["CPUExecutionProvider"],
            )
        return self._p2t_mfd

    def _get_p2t_mfr(self) -> tuple[Any, Any, Any]:
        if self._p2t_enc is None or self._p2t_dec is None or self._p2t_tok is None:
            from tokenizers import Tokenizer

            base_dir = Path(self._settings.models_dir) / "pix2text-mfr-1.5"
            paths = {
                name: _ensure_model_file(url, base_dir / name)
                for name, url in P2T_MFR_FILES.items()
            }
            opts = self._ort_options()
            self._p2t_enc = ort.InferenceSession(
                str(paths["encoder_model.onnx"]),
                opts,
                providers=["CPUExecutionProvider"],
            )
            self._p2t_dec = ort.InferenceSession(
                str(paths["decoder_model.onnx"]),
                opts,
                providers=["CPUExecutionProvider"],
            )
            self._p2t_tok = Tokenizer.from_file(str(paths["tokenizer.json"]))
        return self._p2t_enc, self._p2t_dec, self._p2t_tok

    def _detect_formula_boxes(
        self,
        norm_img: Image.Image,
        *,
        conf_thresh: float = 0.38,
        iou_thresh: float = 0.45,
    ) -> list[dict[str, Any]]:
        """Detect mathematical formula regions (inline/isolated) via Pix2Text MFD-1.5 ONNX."""
        import cv2

        sess = self._get_p2t_mfd()
        arr = np.asarray(composite_white_bg(norm_img))
        h0, w0 = arr.shape[:2]
        img_sz = 1024
        scale = min(img_sz / float(w0), img_sz / float(h0))
        nw, nh = max(1, int(round(w0 * scale))), max(1, int(round(h0 * scale)))
        resized = cv2.resize(arr, (nw, nh), interpolation=cv2.INTER_LINEAR)

        canvas = np.full((img_sz, img_sz, 3), 114, dtype=np.uint8)
        pad_x = (img_sz - nw) // 2
        pad_y = (img_sz - nh) // 2
        canvas[pad_y : pad_y + nh, pad_x : pad_x + nw] = resized
        x = (canvas.astype(np.float32) / 255.0).transpose(2, 0, 1)[None]

        out = sess.run(None, {sess.get_inputs()[0].name: x})[0]
        preds = out[0].T if out.shape[1] < out.shape[2] else out[0]

        boxes_xyxy: list[list[int]] = []
        boxes_xywh: list[list[int]] = []
        scores: list[float] = []
        cls_ids: list[int] = []

        for row in preds:
            cx, cy, bw, bh = row[:4]
            cls_scores = row[4:]
            cls_id = int(np.argmax(cls_scores))
            conf = float(cls_scores[cls_id])
            if conf < conf_thresh:
                continue
            x1 = max(0, min(w0, int(round((cx - bw / 2.0 - pad_x) / scale))))
            y1 = max(0, min(h0, int(round((cy - bh / 2.0 - pad_y) / scale))))
            x2 = max(0, min(w0, int(round((cx + bw / 2.0 - pad_x) / scale))))
            y2 = max(0, min(h0, int(round((cy + bh / 2.0 - pad_y) / scale))))
            if x2 <= x1 or y2 <= y1:
                continue
            boxes_xyxy.append([x1, y1, x2, y2])
            boxes_xywh.append([x1, y1, x2 - x1, y2 - y1])
            scores.append(conf)
            cls_ids.append(cls_id)

        if not boxes_xywh:
            return []

        idxs = cv2.dnn.NMSBoxes(boxes_xywh, scores, conf_thresh, iou_thresh)
        kept = [int(i) for i in (idxs.flatten() if len(idxs) else [])]
        raw_items = [
            {"bbox": boxes_xyxy[k], "cls": cls_ids[k], "conf": scores[k]}
            for k in kept
        ]
        deduped = _dedupe_nested_formula_boxes(raw_items, w0)
        deduped.sort(key=lambda b: (b["bbox"][1], b["bbox"][0]))
        return deduped

    def _run_p2t_mfr_crop(
        self,
        crop: Image.Image,
        enc_sess: Any,
        dec_sess: Any,
        tokenizer: Any,
        *,
        max_tokens: int = 256,
    ) -> str:
        """Run Pix2Text MFR-1.5 ONNX inference on a single cropped formula image."""
        norm = normalize_image_for_ocr(crop, min_width=320, max_scale=3.0, sharpen=True)
        padded = ImageOps.expand(norm, border=6, fill=(255, 255, 255))
        resized = padded.resize((384, 384), Image.Resampling.BICUBIC)
        px = (np.asarray(resized, dtype=np.float32) / 255.0 - 0.5) / 0.5
        px = px.transpose(2, 0, 1)[None]

        enc_inp_name = enc_sess.get_inputs()[0].name
        enc_out = enc_sess.run(None, {enc_inp_name: px})[0]

        ids: list[int] = [1]  # BOS
        repeat_run = 0
        last_tok = -1
        for _ in range(max_tokens):
            logits = dec_sess.run(
                None,
                {
                    "input_ids": np.array([ids], dtype=np.int64),
                    "encoder_hidden_states": enc_out,
                },
            )[0]
            nxt = int(np.argmax(logits[0, -1, :]))
            if nxt == 2:  # EOS
                break
            if nxt == last_tok:
                repeat_run += 1
                if repeat_run >= 12:
                    break
            else:
                last_tok = nxt
                repeat_run = 1
            ids.append(nxt)

        raw_latex = tokenizer.decode(ids, skip_special_tokens=True)
        cleaned = clean_latex_output(raw_latex)
        if not cleaned:
            return ""
        # Reject repetitive MFR hallucination loops across all call sites (e.g. blank Đáp số boxes)
        if len(re.findall(r"\\theta\b", cleaned)) >= 4 or re.search(
            r"((?:\\[a-zA-Z]+|[A-Za-z0-9])(?:\^\{?[A-Za-z0-9]+\}?)?)\s*(?:[=+\-]|\\times|\\cdot)?\s*(?:\1\s*(?:[=+\-]|\\times|\\cdot)?\s*){4,}",
            cleaned,
        ):
            return ""
        return cleaned

    def _run_viesvtr_line(self, crop_pil: Image.Image, sess: Any, inp_name: str) -> str:
        rgb = composite_white_bg(crop_pil)
        w, h = rgb.size
        if w < 2 or h < 2:
            return ""
        target_h = 64
        nw = int(math.ceil(target_h * float(w) / float(h)))
        nw = max(32, min(int(math.ceil(nw / 4) * 4), 1600))
        resized = rgb.resize((nw, target_h), Image.Resampling.BILINEAR)
        arr = np.asarray(resized, dtype=np.float32).transpose(2, 0, 1)[None] / 255.0
        arr = (arr - 0.5) / 0.5
        logits = sess.run(None, {inp_name: arr})[0][0]
        ids = logits.argmax(-1).tolist()
        chars: list[str] = []
        prev = 0
        for idx in ids:
            if idx != 0 and idx != prev:
                chars.append(_VIESVTR_I2C.get(idx, ""))
            prev = idx
        return "".join(chars).strip()

    def ocr_text_viesvtr(self, img: Image.Image) -> tuple[str, list[BlockOut], int]:
        """Run RapidOCR DET-only + VieSVTR v7 ONNX with natural row/table Markdown grouping."""
        started = time.perf_counter()
        orig = composite_white_bg(img)
        norm = normalize_image_for_ocr(orig, min_width=1200, max_scale=2.5, sharpen=True)
        bgr_arr = np.asarray(norm)[:, :, ::-1]

        with self._lock:
            det = self._get_det_only()
            sess, inp_name = self._get_viesvtr()
            raw = det(bgr_arr)
            boxes = getattr(raw, "boxes", None)
            if boxes is None and isinstance(raw, tuple):
                boxes = raw[0]

            if boxes is None:
                boxes = []

            blocks: list[BlockOut] = []
            for idx, box in enumerate(boxes, start=1):
                norm_bbox = _coerce_box_coords(box, norm.width, norm.height)
                if not norm_bbox:
                    continue
                x1, y1, x2, y2 = norm_bbox
                crop_box = (
                    max(0, x1 - 2),
                    max(0, y1 - 2),
                    min(norm.width, x2 + 2),
                    min(norm.height, y2 + 2),
                )
                txt = self._run_viesvtr_line(norm.crop(crop_box), sess, inp_name)
                if not txt:
                    continue
                orig_bbox = _rescale_bbox(norm_bbox, norm.size, orig.size)
                blocks.append(
                    BlockOut(
                        index=idx,
                        label="text",
                        bbox=orig_bbox,
                        content=txt,
                    )
                )

        # Re-index cleanly after filtering empty lines and format into Markdown rows/tables
        for new_idx, blk in enumerate(blocks, start=1):
            blk.index = new_idx
        formatted = format_blocks_to_markdown(blocks)
        elapsed_ms = int(round((time.perf_counter() - started) * 1000))
        return formatted, blocks, elapsed_ms

    def ocr_text_tesseract(self, img: Image.Image) -> tuple[str, list[BlockOut], int]:
        """Run Tesseract (tessdata_best vie+eng) on auto-upscaled image and rescale bboxes."""
        started = time.perf_counter()
        orig = composite_white_bg(img)
        norm = normalize_image_for_ocr(orig, min_width=1500, max_scale=3.0, sharpen=True)

        with self._lock:
            data = pytesseract.image_to_data(
                norm,
                lang="vie+eng",
                output_type=pytesseract.Output.DICT,
                config="--psm 6",
            )

        grouped: dict[tuple[int, int, int], dict[str, Any]] = {}
        count = len(data.get("text", []))
        for idx in range(count):
            word = (data["text"][idx] or "").strip()
            if not word:
                continue
            key = (
                int(data["block_num"][idx]),
                int(data["par_num"][idx]),
                int(data["line_num"][idx]),
            )
            left = int(data["left"][idx])
            top = int(data["top"][idx])
            right = left + int(data["width"][idx])
            bottom = top + int(data["height"][idx])
            entry = grouped.get(key)
            if entry is None:
                grouped[key] = {"words": [word], "bbox": [left, top, right, bottom]}
            else:
                entry["words"].append(word)
                bbox = entry["bbox"]
                bbox[0] = min(bbox[0], left)
                bbox[1] = min(bbox[1], top)
                bbox[2] = max(bbox[2], right)
                bbox[3] = max(bbox[3], bottom)

        blocks: list[BlockOut] = []
        paragraphs: list[str] = []
        current_para_lines: list[str] = []
        last_para_key: tuple[int, int] | None = None

        for b_idx, (line_key, entry) in enumerate(grouped.items(), start=1):
            line_text = " ".join(entry["words"]).strip()
            if not line_text:
                continue
            para_key = (line_key[0], line_key[1])
            if last_para_key is not None and para_key != last_para_key and current_para_lines:
                paragraphs.append("\n".join(current_para_lines))
                current_para_lines = []
            current_para_lines.append(line_text)
            last_para_key = para_key
            blocks.append(
                BlockOut(
                    index=b_idx,
                    label="line",
                    bbox=_rescale_bbox(entry["bbox"], norm.size, orig.size),
                    content=line_text,
                )
            )

        if current_para_lines:
            paragraphs.append("\n".join(current_para_lines))

        elapsed_ms = int(round((time.perf_counter() - started) * 1000))
        return "\n\n".join(paragraphs), blocks, elapsed_ms

    def ocr_text_rapidocr(self, img: Image.Image) -> tuple[str, list[BlockOut], int]:
        """Run RapidOCR full pipeline (ONNX CPU) with auto-upscale and row grouping."""
        started = time.perf_counter()
        orig = composite_white_bg(img)
        norm = normalize_image_for_ocr(orig, min_width=1200, max_scale=2.5, sharpen=True)
        bgr_arr = np.asarray(norm)[:, :, ::-1]

        with self._lock:
            engine = self._get_rapidocr_full()
            raw = engine(bgr_arr)

        blocks: list[BlockOut] = []
        if hasattr(raw, "boxes") and hasattr(raw, "txts"):
            boxes = raw.boxes if raw.boxes is not None else []
            txts = raw.txts if raw.txts is not None else []
            for idx, (box, txt) in enumerate(zip(boxes, txts, strict=False), start=1):
                clean = str(txt or "").strip()
                if not clean:
                    continue
                norm_bbox = _coerce_box_coords(box, norm.width, norm.height)
                blocks.append(
                    BlockOut(
                        index=idx,
                        label="text",
                        bbox=_rescale_bbox(norm_bbox, norm.size, orig.size),
                        content=clean,
                    )
                )
        else:
            items = raw[0] if isinstance(raw, tuple) else raw
            if isinstance(items, list):
                for idx, item in enumerate(items, start=1):
                    if not isinstance(item, (list, tuple)) or len(item) < 2:
                        continue
                    box, txt = item[0], item[1]
                    clean = str(txt or "").strip()
                    if not clean:
                        continue
                    norm_bbox = _coerce_box_coords(box, norm.width, norm.height)
                    blocks.append(
                        BlockOut(
                            index=idx,
                            label="text",
                            bbox=_rescale_bbox(norm_bbox, norm.size, orig.size),
                            content=clean,
                        )
                    )

        formatted = format_blocks_to_markdown(blocks)
        elapsed_ms = int(round((time.perf_counter() - started) * 1000))
        return formatted, blocks, elapsed_ms

    @staticmethod
    def _subtract_intervals(span: tuple[int, int], cuts: list[tuple[int, int]]) -> list[tuple[int, int]]:
        segments = [span]
        for cx1, cx2 in cuts:
            next_segs: list[tuple[int, int]] = []
            for sx1, sx2 in segments:
                if cx2 <= sx1 or cx1 >= sx2:
                    next_segs.append((sx1, sx2))
                else:
                    if cx1 > sx1:
                        next_segs.append((sx1, cx1))
                    if cx2 < sx2:
                        next_segs.append((cx2, sx2))
            segments = next_segs
        return [(a, b) for a, b in segments if (b - a) >= 12]

    @staticmethod
    def _split_inline_option_markers(wrapped_formula: str) -> str:
        # Split e.g. '$\overrightarrow{AG} = ... \ {\bf B} , \overrightarrow{AG}...$' into separate options
        out = re.sub(
            r"\s*\{\\bf\s*([A-D])\}\s*[.,]?\s*",
            r"$   \1. $",
            wrapped_formula,
        )
        out = re.sub(r"\s*\\\s+([A-D])\s*\.\s*", r"$   \1. $", out)
        # Pull out leading option markers accidentally absorbed inside the formula box
        out = re.sub(
            r"^\$\s*(?:\\mathrm\{\s*|\\mathbf\{\s*|\{\\bf\s*)([A-D])\s*\.\s*~?\s*\}?\s*",
            r"\1. $",
            out,
        )
        out = re.sub(r"^\$\s*([A-D])\s*\.\s+(?=.+)", r"\1. $", out)
        # Pull out trailing Vietnamese word 'là' or score notes like '(0,5 điểm)' absorbed at end of formula
        out = re.sub(
            r"\s*(?:\\mathrm\{\s*~?\s*l\s*[aà]\s*\}|1\s*\\hat(?:\{\s*[aà]\s*\}|\s+[aà]))\s*\$$",
            "$ là",
            out,
        )
        out = re.sub(
            r"\s*\.?\s*~?\s*\(\s*(\d+[.,]\d+)\s*~?\s*d\s*i\s*(?:\\(?:hat|mathring|breve|acute|grave))?\s*\{?\s*e\s*m\s*\}?\s*\)\s*\$$",
            r"$ (\1 điểm)",
            out,
        )
        out = re.sub(r"\$\s*\$", "", out)
        # Re-balance each resulting $ ... $ span after splitting out leading option labels
        out = re.sub(
            r"(?<!\\)\$([^$\n]+?)\$",
            lambda m: f"${_balance_katex_delimiters(m.group(1))}$" if _balance_katex_delimiters(m.group(1)) else "",
            out,
        )
        return out.strip()

    _VIET_LATEX_ARTIFACT_RE = re.compile(
        r"\\(?:grave|acute|breve|check|mathring|omicron)\b|\\hat\s*\{?\s*(?:[0oOeEaA]|\\varrho\b)|\\dot\s*\{?\s*(?:\\(?:mathbf|mathrm|mathit)\s*\{\s*[yYoO]\s*\}|\\circ|\\omicron|o|\{\})\s*\}?|^\s*\^\s*\{?\s*\\(?:textit|mathbf|mathrm)"
    )
    _REAL_MATH_SIGNAL_RE = re.compile(
        r"[=+\-<>_]|(?<!^)\^|\\(?:frac|vec|overrightarrow|sqrt|le|ge|leq|geq|ne|neq|approx|"
        r"infty|in|notin|cup|cap|lim|int|sum|log|ln|sin|cos|tan|cot|cdot|times|pm|"
        r"Rightarrow|Leftrightarrow|begin)|\^\s*\{?\\circ\}?|\d\s*\\circ|\([^)]*;[^)]*\)|\[[^\]]*;[^\]]*[\])]"
    )

    def ocr_text_math_hybrid(self, img: Image.Image) -> tuple[str, list[BlockOut], int]:
        """Run OpenCV figure masking + MFD 1024px + unmasked VieSVTR + MFR-1.5 LaTeX."""
        started = time.perf_counter()
        orig = composite_white_bg(img)
        norm = normalize_image_for_ocr(orig, min_width=1550, max_scale=3.0, sharpen=True)

        with self._lock:
            figure_boxes, table_boxes = detect_figure_and_table_regions(norm)
            detect_img = norm
            if figure_boxes:
                arr = np.asarray(norm).copy()
                for fx1, fy1, fx2, fy2 in figure_boxes:
                    arr[
                        max(0, fy1 - 2) : min(norm.height, fy2 + 2),
                        max(0, fx1 - 2) : min(norm.width, fx2 + 2),
                    ] = 255
                detect_img = Image.fromarray(arr)

            formula_regions = self._detect_formula_boxes(detect_img, conf_thresh=0.28)

            det = self._get_det_only()
            vie_sess, vie_inp = self._get_viesvtr()
            # Run DET on figure-masked norm so option prefixes ('A.', 'B.') stay intact without 3D clutter
            raw_det = det(np.asarray(detect_img)[:, :, ::-1])
            det_boxes = getattr(raw_det, "boxes", None)
            if det_boxes is None and isinstance(raw_det, tuple):
                det_boxes = raw_det[0]
            if det_boxes is None:
                det_boxes = []

            det_norm_boxes: list[list[int]] = []
            for box in det_boxes:
                nb = _coerce_box_coords(box, norm.width, norm.height)
                if nb:
                    det_norm_boxes.append(nb)

            raw_heights = sorted(max(1, b[3] - b[1]) for b in det_norm_boxes) if det_norm_boxes else [34]
            est_med_h = raw_heights[len(raw_heights) // 2]
            tall_thresh = max(55, int(round(1.65 * est_med_h)))

            # Keep shallow single-line cells and wide ruled table rows for VieSVTR instead of MFR \begin{array}
            filtered_formula_regions: list[dict[str, Any]] = []
            for reg in formula_regions:
                fx1, fy1, fx2, fy2 = reg["bbox"]
                if fy1 > int(norm.height * 0.925) or fy2 < int(norm.height * 0.055):
                    continue
                in_shallow_table = any(
                    fx2 >= tb[0] and fx1 <= tb[2] and fy2 >= tb[1] and fy1 <= tb[3]
                    for tb in table_boxes
                ) and (fy2 - fy1) < int(round(1.65 * est_med_h))
                swallows_table_row = any(
                    fx2 >= tb[0]
                    and fx1 <= tb[2]
                    and fy2 >= tb[1]
                    and fy1 <= tb[3]
                    and (min(fx2, tb[2]) - max(fx1, tb[0])) >= 0.45 * max(1, tb[2] - tb[0])
                    for tb in table_boxes
                )
                if in_shallow_table or swallows_table_row:
                    continue
                filtered_formula_regions.append(reg)
            formula_regions = filtered_formula_regions

            # Exclude DET boxes wholly inside TALL MFD boxes so numerators/denoms don't create fake rows
            # while single-line option prefixes ('A.', 'B.') remain intact
            prose_det_boxes: list[list[int]] = []
            for nb in det_norm_boxes:
                tx1, ty1, tx2, ty2 = nb
                inside_tall_formula = False
                for reg in formula_regions:
                    fx1, fy1, fx2, fy2 = reg["bbox"]
                    if (fy2 - fy1) < tall_thresh:
                        continue
                    if tx1 >= fx1 - 6 and tx2 <= fx2 + 6 and ty1 >= fy1 - 6 and ty2 <= fy2 + 6:
                        inside_tall_formula = True
                        break
                if not inside_tall_formula:
                    prose_det_boxes.append(nb)

            # Build norm-coordinate text rows first so tall MFD boxes spanning stacked lines split cleanly
            norm_rows: list[dict[str, Any]] = []
            for ntb in sorted(prose_det_boxes, key=lambda b: (b[1] + b[3]) / 2.0):
                cy = (ntb[1] + ntb[3]) / 2.0
                h = max(1, ntb[3] - ntb[1])
                matched_r = next(
                    (
                        r
                        for r in norm_rows
                        if abs(cy - r["cy"]) < 0.55 * min(h, max(1, r["y2"] - r["y1"]))
                    ),
                    None,
                )
                if matched_r:
                    matched_r["y1"] = min(matched_r["y1"], ntb[1])
                    matched_r["y2"] = max(matched_r["y2"], ntb[3])
                    matched_r["cy"] = (matched_r["y1"] + matched_r["y2"]) / 2.0
                else:
                    norm_rows.append({"y1": ntb[1], "y2": ntb[3], "cy": cy})

            heights = sorted(r["y2"] - r["y1"] for r in norm_rows) if norm_rows else [28]
            med_h = heights[len(heights) // 2]

            gray: np.ndarray | None = None
            expanded_regions: list[dict[str, Any]] = []
            for reg in formula_regions:
                fx1, fy1, fx2, fy2 = reg["bbox"]
                fh = fy2 - fy1
                hit_rows = [
                    r
                    for r in norm_rows
                    if max(0, min(fy2, r["y2"]) - max(fy1, r["y1"]))
                    >= 0.35 * min(fh, max(1, r["y2"] - r["y1"]))
                ]
                hit_rows.sort(key=lambda r: r["cy"])
                if (
                    reg["cls"] == 0
                    and len(hit_rows) >= 2
                    and fh >= 1.75 * med_h
                    and (hit_rows[-1]["cy"] - hit_rows[0]["cy"]) >= 0.85 * med_h
                ):
                    row0_ext = any(
                        max(0, min(b[3], hit_rows[0]["y2"]) - max(b[1], hit_rows[0]["y1"])) >= 0.35 * max(1, b[3] - b[1])
                        and (b[0] < fx1 - 22 or b[2] > fx2 + 22)
                        for b in prose_det_boxes
                    )
                    row1_ext = any(
                        max(0, min(b[3], hit_rows[-1]["y2"]) - max(b[1], hit_rows[-1]["y1"])) >= 0.35 * max(1, b[3] - b[1])
                        and (b[0] < fx1 - 22 or b[2] > fx2 + 22)
                        for b in prose_det_boxes
                    )
                    if not (row0_ext and row1_ext):
                        expanded_regions.append(reg)
                        continue
                    if gray is None:
                        gray = np.asarray(norm.convert("L"))
                    y_lo = max(fy1 + 12, int(hit_rows[0]["y2"]) - 2)
                    y_hi = min(fy2 - 12, int(hit_rows[-1]["y1"]) + 6)
                    if y_lo < y_hi:
                        row_counts = (gray[y_lo:y_hi, fx1:fx2] < 210).sum(axis=1)
                        min_cnt = int(row_counts.min())
                        best_rel = np.where(row_counts == min_cnt)[0]
                        splits = np.where(np.diff(best_rel) > 1)[0] + 1
                        runs = np.split(best_rel, splits)
                        widest = max(runs, key=len)
                        split_y = y_lo + int(round((float(widest[0]) + float(widest[-1])) / 2.0))
                    else:
                        split_y = int(round((hit_rows[0]["y2"] + hit_rows[-1]["y1"]) / 2.0))

                    if fy1 + 12 < split_y < fy2 - 12:
                        if gray is None:
                            gray = np.asarray(norm.convert("L"))
                        for y_a, y_b in ((fy1, split_y), (split_y, fy2)):
                            sub_mask = (gray[y_a:y_b, fx1:fx2] < 210).any(axis=0)
                            xs = np.where(sub_mask)[0]
                            if xs.size:
                                nx1 = max(fx1, fx1 + int(xs[0]) - 2)
                                nx2 = min(fx2, fx1 + int(xs[-1]) + 3)
                            else:
                                nx1, nx2 = fx1, fx2
                            if nx2 > nx1 and y_b > y_a:
                                expanded_regions.append(
                                    {
                                        "bbox": [nx1, y_a, nx2, y_b],
                                        "cls": reg["cls"],
                                        "conf": reg["conf"],
                                        "from_split": True,
                                    }
                                )
                        continue
                expanded_regions.append(reg)

            # Split wide MFD boxes horizontally around interior or edge Vietnamese prose DET boxes
            viet_char_re = re.compile(
                r"[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
                r"ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬĐÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ]"
            )
            score_note_re = re.compile(r"\(\s*\d+[.,]\d+\s*điểm\s*\)", re.IGNORECASE)
            horiz_expanded_regions: list[dict[str, Any]] = []
            for reg in expanded_regions:
                fx1, fy1, fx2, fy2 = reg["bbox"]
                if (fx2 - fx1) < 150:
                    horiz_expanded_regions.append(reg)
                    continue
                fh = max(1, fy2 - fy1)
                prose_cuts: list[tuple[int, int]] = []
                for nb in sorted(det_norm_boxes, key=lambda b: b[0]):
                    nx1, ny1, nx2, ny2 = nb
                    nw = nx2 - nx1
                    nh = max(1, ny2 - ny1)
                    if not (nx2 > fx1 + 12 and nx1 < fx2 - 12 and nw >= 30):
                        continue
                    # Skip if DET box virtually wraps the entire formula (not a distinct inline prose neighbor)
                    if nx1 <= fx1 + 12 and nx2 >= fx2 - 12:
                        continue
                    ov_y = max(0, min(fy2, ny2) - max(fy1, ny1))
                    if ov_y < 0.45 * min(fh, nh):
                        continue
                    # Do not horizontally slice through multi-line aligned blocks that have other boxes above/below nb
                    nb_cy = (ny1 + ny2) / 2.0
                    has_stacked_col = any(
                        ob is not nb
                        and max(0, min(nx2, ob[2]) - max(nx1, ob[0])) >= 12
                        and ob[1] >= fy1 - 4
                        and ob[3] <= fy2 + 4
                        and abs(((ob[1] + ob[3]) / 2.0) - nb_cy) >= 0.85 * nh
                        for ob in det_norm_boxes
                    )
                    if has_stacked_col:
                        continue
                    p_crop = detect_img.crop(
                        (
                            max(0, nx1 - 2),
                            max(0, ny1 - 2),
                            min(norm.width, nx2 + 2),
                            min(norm.height, ny2 + 2),
                        )
                    )
                    ptxt = self._run_viesvtr_line(p_crop, vie_sess, vie_inp)
                    is_edge = nx1 <= fx1 + 18 or nx2 >= fx2 - 18
                    has_op = bool(re.search(r"[=+*/<>\\|]", ptxt))
                    real_viet_words = [
                        w
                        for w in re.findall(r"[A-Za-zÀ-ỹ]{2,}", ptxt)
                        if viet_char_re.search(w)
                    ]
                    if (
                        not has_op
                        and (
                            len(real_viet_words) >= 2
                            or score_note_re.search(ptxt)
                            or (is_edge and len(real_viet_words) >= 1 and nw >= 30)
                        )
                    ) or (
                        nx1 <= fx1 + 18
                        and ptxt.rstrip().endswith("=")
                        and not re.search(r"[+*/<>\\|]", ptxt)
                        and len(real_viet_words) >= 2
                    ):
                        prose_cuts.append((nx1 - 2, nx2 + 2))

                if not prose_cuts:
                    horiz_expanded_regions.append(reg)
                    continue

                rem_spans = [
                    (sx1, sx2)
                    for sx1, sx2 in self._subtract_intervals((fx1, fx2), prose_cuts)
                    if (sx2 - sx1) >= 24
                ]
                for sx1, sx2 in rem_spans:
                    horiz_expanded_regions.append(
                        {
                            "bbox": [sx1, fy1, sx2, fy2],
                            "cls": reg["cls"],
                            "conf": reg["conf"],
                            "from_split": True,
                        }
                    )
            expanded_regions = horiz_expanded_regions

            # Run MFR on expanded_regions BEFORE cutting DET boxes so false-positive Vietnamese
            # words ('ở', 'đồ', 'có') are simply dropped and read cleanly in full sentence context
            kept_formulas: list[dict[str, Any]] = []
            enc_sess = dec_sess = tokenizer = None
            if expanded_regions:
                enc_sess, dec_sess, tokenizer = self._get_p2t_mfr()
                for reg in expanded_regions:
                    fx1, fy1, fx2, fy2 = reg["bbox"]
                    pad_x, pad_y = (2, 1) if reg.get("from_split") else (3, 3)
                    crop_box = (
                        max(0, fx1 - pad_x),
                        max(0, fy1 - pad_y),
                        min(norm.width, fx2 + pad_x),
                        min(norm.height, fy2 + pad_y),
                    )
                    crop_pil = detect_img.crop(crop_box)
                    if any(
                        fx2 >= tb[0] and fx1 <= tb[2] and fy2 >= tb[1] and fy1 <= tb[3]
                        for tb in table_boxes
                    ):
                        crop_pil = strip_table_border_lines(crop_pil)
                    max_tok = 256 if (reg["cls"] == 1 or (fx2 - fx1) > 420) else 128
                    latex = self._run_p2t_mfr_crop(
                        crop_pil,
                        enc_sess,
                        dec_sess,
                        tokenizer,
                        max_tokens=max_tok,
                    )
                    if not latex:
                        continue
                    # Drop repetitive MFR hallucination loops (e.g. empty answer boxes -> \theta^2 = \theta^2 ...)
                    if len(re.findall(r"\\theta\b", latex)) >= 4 or re.search(
                        r"((?:\\[a-zA-Z]+|[A-Za-z0-9])(?:\^\{?[A-Za-z0-9]+\}?)?)\s*(?:[=+\-]|\\times|\\cdot)?\s*(?:\1\s*(?:[=+\-]|\\times|\\cdot)?\s*){4,}",
                        latex,
                    ):
                        continue
                    covered_by_det = any(
                        max(0, min(fx2, nb[2]) - max(fx1, nb[0]))
                        * max(0, min(fy2, nb[3]) - max(fy1, nb[1]))
                        >= 0.30 * max(1, (fx2 - fx1) * (fy2 - fy1))
                        for nb in det_norm_boxes
                    )
                    if (
                        r"\begin{array}" in latex
                        and covered_by_det
                        and re.search(r"\\hline|\|\s*c\s*\|", latex)
                        and re.search(r"C\s*a\s*u|Câu|Đáp", latex, re.IGNORECASE)
                    ):
                        continue
                    has_real_math = bool(self._REAL_MATH_SIGNAL_RE.search(latex))
                    looks_like_viet_artifact = bool(self._VIET_LATEX_ARTIFACT_RE.search(latex)) or bool(
                        re.fullmatch(
                            r"(?:\\(?:mathrm|mathit|mathbf|text)\{[^}]*\}|\\overline\{\s*[a-z\s]{3,}\}|[a-zA-Z\s~.,\\])+",
                            latex,
                        )
                    )
                    if reg["cls"] == 0 and looks_like_viet_artifact and not has_real_math:
                        if covered_by_det:
                            continue
                        wide_box = (
                            max(0, fx1 - 8),
                            max(0, fy1 - 3),
                            min(norm.width, fx2 + 8),
                            min(norm.height, fy2 + 3),
                        )
                        fallback_txt = self._run_viesvtr_line(detect_img.crop(wide_box), vie_sess, vie_inp)
                        if fallback_txt:
                            kept_formulas.append(
                                {
                                    "bbox": reg["bbox"],
                                    "cls": reg["cls"],
                                    "wrapped": fallback_txt,
                                    "raw_latex": fallback_txt,
                                    "is_text": True,
                                }
                            )
                        continue
                    wrapped = f"$$\n{latex}\n$$" if reg["cls"] == 1 else f"${latex}$"
                    if reg["cls"] == 0:
                        wrapped = self._split_inline_option_markers(wrapped)
                    kept_formulas.append(
                        {
                            "bbox": reg["bbox"],
                            "cls": reg["cls"],
                            "wrapped": wrapped,
                            "raw_latex": latex,
                            "is_text": False,
                        }
                    )

            raw_text_candidates: list[tuple[list[int], str]] = []
            protected_ys_norm: list[float] = []
            for nb in det_norm_boxes:
                tx1, ty1, tx2, ty2 = nb
                th = max(1, ty2 - ty1)

                cuts: list[tuple[int, int]] = []
                for kf in kept_formulas:
                    fx1, fy1, fx2, fy2 = kf["bbox"]
                    fh = max(1, fy2 - fy1)
                    overlap_y = max(0, min(ty2, fy2) - max(ty1, fy1))
                    if overlap_y >= 0.38 * min(th, fh):
                        cuts.append((fx1 + 2, fx2 - 2))

                sub_spans = self._subtract_intervals((tx1, tx2), cuts)
                for sx1, sx2 in sub_spans:
                    crop_box = (
                        max(0, sx1 - 2),
                        max(0, ty1 - 2),
                        min(norm.width, sx2 + 2),
                        min(norm.height, ty2 + 2),
                    )
                    crop_pil = detect_img.crop(crop_box)
                    txt = self._run_viesvtr_line(crop_pil, vie_sess, vie_inp)
                    if not txt:
                        continue
                    if cuts and (sx2 - sx1) <= 26 and txt in {"2", "i", "j", "l", "I", "'", "1"}:
                        gray_sliver = np.asarray(crop_pil.convert("L"))
                        ys_ink = np.where(gray_sliver < 190)[0]
                        if ys_ink.size:
                            ch_sliver = max(1, gray_sliver.shape[0])
                            iy1, iy2 = int(ys_ink.min()), int(ys_ink.max())
                            ink_h = iy2 - iy1 + 1
                            if iy1 >= 0.42 * ch_sliver and ink_h <= 0.48 * ch_sliver:
                                txt = "," if ink_h > 0.18 * ch_sliver else "."
                    if re.search(r"\bIris\s*Math\b", txt, re.IGNORECASE):
                        continue
                    if ty1 < int(norm.height * 0.065) and re.search(
                        r"(?:ThS|TS|GV)\.?\s|Trương Trần Thu Thủy|thpt\.irismath\.com|\b0\d{8,10}\b",
                        txt,
                        re.IGNORECASE,
                    ):
                        continue
                    if ty1 > int(norm.height * 0.925) and re.search(
                        r"\bTrang\s+\d+\b|thpt\.irismath\.com|Bộ đề ôn tập",
                        txt,
                        re.IGNORECASE,
                    ):
                        continue
                    sub_nb = [sx1, ty1, sx2, ty2]
                    in_table_sub = any(
                        sx2 >= tb[0] and sx1 <= tb[2] and ty2 >= tb[1] and ty1 <= tb[3]
                        for tb in table_boxes
                    )
                    real_viet_sub = [
                        w
                        for w in re.findall(r"[A-Za-zÀ-ỹ]{2,}", txt)
                        if viet_char_re.search(w)
                    ]
                    looks_missed_math = (
                        not in_table_sub
                        and (sx2 - sx1) >= 40
                        and not real_viet_sub
                        and not re.match(
                            r"^\s*(?:[A-D]\.|[a-d]\)|Câu\s+\d+|Bài\s+\d+|PHẦN|Lời\s+giải|ĐỀ\s+SỐ)",
                            txt,
                        )
                        and bool(
                            re.search(r"<>|\+>", txt)
                            or (re.search(r"[=<>]", txt) and re.search(r"[A-Za-z0-9]", txt))
                            or re.search(r"(?<![A-Za-z])[Vv]\d+\b", txt)
                        )
                    )
                    if looks_missed_math:
                        if enc_sess is None or dec_sess is None or tokenizer is None:
                            enc_sess, dec_sess, tokenizer = self._get_p2t_mfr()
                        math_crop = detect_img.crop(
                            (
                                max(0, sx1 - 4),
                                max(0, ty1 - 8),
                                min(norm.width, sx2 + 4),
                                min(norm.height, ty2 + 6),
                            )
                        )
                        rlatex = self._run_p2t_mfr_crop(
                            math_crop,
                            enc_sess,
                            dec_sess,
                            tokenizer,
                            max_tokens=256 if (sx2 - sx1) > 420 else 128,
                        )
                        if rlatex:
                            has_math = bool(self._REAL_MATH_SIGNAL_RE.search(rlatex))
                            viet_art = bool(self._VIET_LATEX_ARTIFACT_RE.search(rlatex)) or bool(
                                re.fullmatch(
                                    r"(?:\\(?:mathrm|mathit|mathbf|text)\{[^}]*\}|\\overline\{\s*[a-z\s]{3,}\}|[a-zA-Z\s~.,\\])+",
                                    rlatex,
                                )
                            )
                            if has_math and not viet_art:
                                kept_formulas.append(
                                    {
                                        "bbox": sub_nb,
                                        "cls": 0,
                                        "wrapped": self._split_inline_option_markers(f"${rlatex}$"),
                                        "raw_latex": rlatex,
                                        "is_text": False,
                                    }
                                )
                                continue
                    if re.match(r"^\s*(?:[A-D]\.|[a-d]\)|Câu\s+\d+|Bài\s+\d+)", txt):
                        protected_ys_norm.append((ty1 + ty2) / 2.0)
                    raw_text_candidates.append((sub_nb, txt))

            # Residual-Ink Line Recovery: catch jet-black ink lines (watermark >=230 gray is ignored)
            # missed silently by DET/MFD on sparse pages such as Page 64
            gray = np.asarray(detect_img.convert("L"))
            dark = (gray < 185).astype(np.uint8)
            dark[: int(round(norm.height * 0.065)), :] = 0
            dark[int(round(norm.height * 0.925)) :, :] = 0
            for bx1, by1, bx2, by2 in figure_boxes + table_boxes:
                dark[
                    max(0, by1 - 6) : min(norm.height, by2 + 6),
                    max(0, bx1 - 6) : min(norm.width, bx2 + 6),
                ] = 0
            for bx1, by1, bx2, by2 in det_norm_boxes:
                dark[
                    max(0, by1 - 4) : min(norm.height, by2 + 4),
                    max(0, bx1 - 4) : min(norm.width, bx2 + 4),
                ] = 0
            for kf in kept_formulas:
                fx1, fy1, fx2, fy2 = kf["bbox"]
                dark[
                    max(0, fy1 - 4) : min(norm.height, fy2 + 4),
                    max(0, fx1 - 4) : min(norm.width, fx2 + 4),
                ] = 0

            if int(dark.sum()) >= 140:
                kx = max(28, int(round(norm.width * 0.018)))
                dil = cv2.dilate(dark, cv2.getStructuringElement(cv2.MORPH_RECT, (kx, 5)))
                contours_res = cv2.findContours(dil, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                contours = contours_res[0] if len(contours_res) == 2 else contours_res[1]
                for cnt in contours:
                    rx, ry, rw, rh = cv2.boundingRect(cnt)
                    rx2, ry2 = rx + rw, ry + rh
                    if rw < 65 or rh < 14 or rh > 165 or (rw / max(1, rh)) > 35:
                        continue
                    if int(dark[ry:ry2, rx:rx2].sum()) < 140:
                        continue
                    rcrop = detect_img.crop(
                        (
                            max(0, rx - 4),
                            max(0, ry - 4),
                            min(norm.width, rx2 + 4),
                            min(norm.height, ry2 + 4),
                        )
                    )
                    if rh >= int(round(1.25 * est_med_h)):
                        if enc_sess is None or dec_sess is None or tokenizer is None:
                            enc_sess, dec_sess, tokenizer = self._get_p2t_mfr()
                        rlatex = self._run_p2t_mfr_crop(
                            rcrop,
                            enc_sess,
                            dec_sess,
                            tokenizer,
                            max_tokens=256 if rw > 420 else 128,
                        )
                        if rlatex:
                            has_math = bool(self._REAL_MATH_SIGNAL_RE.search(rlatex))
                            viet_art = bool(self._VIET_LATEX_ARTIFACT_RE.search(rlatex)) or bool(
                                re.fullmatch(
                                    r"(?:\\(?:mathrm|mathit|mathbf|text)\{[^}]*\}|\\overline\{\s*[a-z\s]{3,}\}|[a-zA-Z\s~.,\\])+",
                                    rlatex,
                                )
                            )
                            if has_math or not viet_art:
                                kept_formulas.append(
                                    {
                                        "bbox": [rx, ry, rx2, ry2],
                                        "cls": 0,
                                        "wrapped": self._split_inline_option_markers(f"${rlatex}$"),
                                        "raw_latex": rlatex,
                                        "is_text": False,
                                    }
                                )
                                continue
                    rtxt = self._run_viesvtr_line(rcrop, vie_sess, vie_inp)
                    if not rtxt or re.search(r"\bIris\s*Math\b", rtxt, re.IGNORECASE):
                        continue
                    real_viet_res = [
                        w
                        for w in re.findall(r"[A-Za-zÀ-ỹ]{2,}", rtxt)
                        if viet_char_re.search(w)
                    ]
                    if not real_viet_res and (
                        re.search(r"<>|\+>", rtxt)
                        or (re.search(r"[=<>]", rtxt) and re.search(r"[A-Za-z0-9]", rtxt))
                    ):
                        if enc_sess is None or dec_sess is None or tokenizer is None:
                            enc_sess, dec_sess, tokenizer = self._get_p2t_mfr()
                        rlatex = self._run_p2t_mfr_crop(
                            rcrop,
                            enc_sess,
                            dec_sess,
                            tokenizer,
                            max_tokens=256 if rw > 420 else 128,
                        )
                        if rlatex and self._REAL_MATH_SIGNAL_RE.search(rlatex):
                            kept_formulas.append(
                                {
                                    "bbox": [rx, ry, rx2, ry2],
                                    "cls": 0,
                                    "wrapped": self._split_inline_option_markers(f"${rlatex}$"),
                                    "raw_latex": rlatex,
                                    "is_text": False,
                                }
                            )
                            continue
                    if re.match(r"^\s*(?:[A-D]\.|[a-d]\)|Câu\s+\d+|Bài\s+\d+)", rtxt):
                        protected_ys_norm.append((ry + ry2) / 2.0)
                    raw_text_candidates.append(([rx, ry, rx2, ry2], rtxt))

            text_blocks: list[BlockOut] = []
            for sub_nb, txt in raw_text_candidates:
                if is_figure_halo_label(sub_nb, txt, figure_boxes, norm.width, protected_ys_norm):
                    continue
                text_blocks.append(
                    BlockOut(
                        index=1,
                        label="text",
                        bbox=_rescale_bbox(sub_nb, norm.size, orig.size),
                        content=txt,
                    )
                )

            formula_blocks: list[BlockOut] = []
            for kf in kept_formulas:
                if is_figure_halo_label(
                    kf["bbox"], kf["raw_latex"], figure_boxes, norm.width, protected_ys_norm
                ):
                    continue
                target_list = text_blocks if kf["is_text"] else formula_blocks
                target_list.append(
                    BlockOut(
                        index=1,
                        label="text" if kf["is_text"] else "formula",
                        bbox=_rescale_bbox(kf["bbox"], norm.size, orig.size),
                        content=kf["wrapped"],
                    )
                )

        figure_blocks = [
            BlockOut(
                index=1,
                label="figure",
                bbox=_rescale_bbox(fb, norm.size, orig.size),
                content="<!-- [Vùng hình vẽ — hãy dùng ✂️ Cắt hình (300 DPI) để chèn ảnh] -->",
            )
            for fb in figure_boxes
        ]

        all_blocks = text_blocks + formula_blocks + figure_blocks
        all_blocks.sort(
            key=lambda b: (
                ((b.bbox[1] + b.bbox[3]) / 2.0, b.bbox[0]) if b.bbox else (0.0, 0)
            )
        )
        for new_idx, blk in enumerate(all_blocks, start=1):
            blk.index = new_idx

        formatted = format_blocks_to_markdown(all_blocks)
        elapsed_ms = int(round((time.perf_counter() - started) * 1000))
        return formatted, all_blocks, elapsed_ms

    def ocr_formula_latex(self, img: Image.Image) -> tuple[str, int]:
        """Run Pix2Text MFR-1.5 (pure ONNX Runtime CPU) on a cropped formula region."""
        started = time.perf_counter()
        with self._lock:
            enc_sess, dec_sess, tokenizer = self._get_p2t_mfr()
            cleaned = self._run_p2t_mfr_crop(
                img, enc_sess, dec_sess, tokenizer, max_tokens=256
            )
        elapsed_ms = int(round((time.perf_counter() - started) * 1000))
        return cleaned, elapsed_ms

    def draw_layout_overlay(
        self,
        img: Image.Image,
        blocks: list[BlockOut],
        *,
        scale_from_size: tuple[int, int] | None = None,
    ) -> Image.Image:
        """Draw OCR bounding boxes onto the target image (purple=formula, blue=text)."""
        canvas = composite_white_bg(img)
        draw = ImageDraw.Draw(canvas)
        sx = 1.0
        sy = 1.0
        if scale_from_size and scale_from_size[0] > 0 and scale_from_size[1] > 0:
            sx = canvas.width / float(scale_from_size[0])
            sy = canvas.height / float(scale_from_size[1])

        for block in blocks:
            if not block.bbox:
                continue
            x1 = max(0, min(canvas.width, int(round(block.bbox[0] * sx))))
            y1 = max(0, min(canvas.height, int(round(block.bbox[1] * sy))))
            x2 = max(0, min(canvas.width, int(round(block.bbox[2] * sx))))
            y2 = max(0, min(canvas.height, int(round(block.bbox[3] * sy))))
            if x2 <= x1 or y2 <= y1:
                continue
            if block.label == "formula":
                color = (147, 51, 234)
            elif block.label == "figure":
                color = (16, 185, 129)
            else:
                color = (37, 99, 235)
            draw.rectangle([x1, y1, x2, y2], outline=color, width=2)
        return canvas

"""LaTeX -> Word OMML (<m:oMath>) converter with Pandoc batching and pure-Python fallback."""

from __future__ import annotations

import copy
import io
import re
import zipfile
from collections.abc import Iterable

import latex2mathml.converter
from lxml import etree

from app.services.export.toolchain import ToolchainRunner, isolated_job_dir

OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"

M = f"{{{OMML_NS}}}"
W = f"{{{W_NS}}}"
NSMAP = {"m": OMML_NS, "w": W_NS}

PANDOC_BATCH_SIZE = 400
_SENTINEL_RE = re.compile(r"QBANKMATHSTART(\d+)END")

_INVISIBLE_CHARS = frozenset({"\u2061", "\u2062", "\u2063", "\u2064", "\ufeff"})

_NARY_CHARS = frozenset({"∫", "∬", "∭", "∮", "∑", "∏", "∐", "⋃", "⋂"})
_INTEGRAL_CHARS = frozenset({"∫", "∬", "∭", "∮"})

_KNOWN_PLAIN_FUNCS = frozenset(
    {
        "sin",
        "cos",
        "tan",
        "cot",
        "sec",
        "csc",
        "arcsin",
        "arccos",
        "arctan",
        "sinh",
        "cosh",
        "tanh",
        "coth",
        "log",
        "ln",
        "lg",
        "exp",
        "lim",
        "limsup",
        "liminf",
        "max",
        "min",
        "sup",
        "inf",
        "det",
        "gcd",
        "dim",
        "arg",
        "deg",
        "mod",
        "Pr",
    }
)

_LIM_FUNCS = frozenset({"lim", "limsup", "liminf", "max", "min", "sup", "inf", "det", "gcd"})

_OPEN_DELIMS = frozenset({"(", "[", "{", "|", "‖", "⟨", "⌊", "⌈", "⌜"})
_CLOSE_DELIMS = frozenset({")", "]", "}", "|", "‖", "⟩", "⌋", "⌉", "⌝"})
_MATCHING_PAIRS: dict[str, str] = {
    "(": ")",
    "[": "]",
    "{": "}",
    "⟨": "⟩",
    "⌊": "⌋",
    "⌈": "⌉",
    "⌜": "⌝",
}
_RELATIONAL_STOP_CHARS = frozenset(
    {"=", "≠", "<", ">", "≤", "≥", "≈", "≡", ",", ";", "⇒", "⇔", "→"}
)

_MATHVARIANT_SCR: dict[str, str] = {
    "double-struck": "double-struck",
    "script": "script",
    "fraktur": "fraktur",
    "sans-serif": "sans-serif",
    "monospace": "monospace",
}

_MATHVARIANT_STY: dict[str, str] = {
    "normal": "p",
    "bold": "b",
    "italic": "i",
    "bold-italic": "bi",
}


def _is_escaped(text: str, idx: int) -> bool:
    """Return True if character at idx is preceded by an odd number of backslashes."""
    backslashes = 0
    pos = idx - 1
    while pos >= 0 and text[pos] == "\\":
        backslashes += 1
        pos -= 1
    return (backslashes % 2) == 1


def _find_closing_delimiter(text: str, delim: str, from_idx: int) -> int:
    pos = from_idx
    n = len(text)
    while pos < n:
        idx = text.find(delim, pos)
        if idx == -1:
            return -1
        if not _is_escaped(text, idx):
            return idx
        pos = idx + 1
    return -1


def split_math_segments(text: str) -> list[tuple[str, str]]:
    """Split text into ('text'|'inline'|'display', value) segments.

    Supports $...$, $$...$$, \\(...\\), \\[...\\], and odd-backslash \\$ vs \\\\$.
    """
    if not text:
        return []

    segments: list[tuple[str, str]] = []
    buf: list[str] = []
    i = 0
    n = len(text)

    def flush_text() -> None:
        if buf:
            segments.append(("text", "".join(buf)))
            buf.clear()

    while i < n:
        if text[i] == "\\" and i + 1 < n and not _is_escaped(text, i):
            nxt = text[i + 1]
            if nxt == "$":
                buf.append("$")
                i += 2
                continue
            if nxt in ("(", "["):
                close_delim = r"\)" if nxt == "(" else r"\]"
                close_idx = _find_closing_delimiter(text, close_delim, i + 2)
                if close_idx != -1:
                    flush_text()
                    kind = "display" if nxt == "[" else "inline"
                    segments.append((kind, text[i + 2 : close_idx]))
                    i = close_idx + 2
                    continue

        if text[i] == "$" and not _is_escaped(text, i):
            is_display = i + 1 < n and text[i + 1] == "$"
            delim = "$$" if is_display else "$"
            step = 2 if is_display else 1
            close_idx = _find_closing_delimiter(text, delim, i + step)
            if close_idx != -1:
                flush_text()
                kind = "display" if is_display else "inline"
                segments.append((kind, text[i + step : close_idx]))
                i = close_idx + step
                continue
            buf.append(delim)
            i += step
            continue

        buf.append(text[i])
        i += 1

    flush_text()
    return segments


def _local_name(tag: object) -> str:
    if not isinstance(tag, str):
        return ""
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _elem_children(elem: etree._Element) -> list[etree._Element]:
    return [c for c in elem if isinstance(c.tag, str)]


def _plain_text(elem: etree._Element) -> str:
    return "".join(t for t in elem.itertext()).strip()


def _make_m(tag: str, parent: etree._Element | None = None, **attrs: str) -> etree._Element:
    full = f"{M}{tag}"
    el = etree.SubElement(parent, full) if parent is not None else etree.Element(full, nsmap=NSMAP)
    for k, v in attrs.items():
        el.set(f"{M}{k}", v)
    return el


def _make_run(
    text: str,
    *,
    normal_text: bool = False,
    sty: str | None = None,
    scr: str | None = None,
) -> etree._Element:
    r = _make_m("r")
    if normal_text or sty or scr:
        rpr = _make_m("rPr", r)
        if normal_text:
            _make_m("nor", rpr)
        if scr:
            _make_m("scr", rpr, val=scr)
        if sty and not normal_text:
            _make_m("sty", rpr, val=sty)
    t = _make_m("t", r)
    t.text = text
    if text and (text[0].isspace() or text[-1].isspace()):
        t.set(f"{{{XML_NS}}}space", "preserve")
    return r


def _wrap_container(tag: str, nodes: Iterable[etree._Element]) -> etree._Element:
    container = _make_m(tag)
    for node in nodes:
        container.append(node)
    return container


def _normalize_tex_for_mathml(tex: str) -> str:
    """Fallback normalization for TeX macros that latex2mathml may reject."""
    out = tex.strip()
    out = out.replace(r"\dfrac", r"\frac").replace(r"\tfrac", r"\frac")
    out = out.replace(r"\widehat", r"\hat").replace(r"\widetilde", r"\tilde")
    out = out.replace(r"\overrightarrow", r"\vec")
    out = out.replace(r"\limits", "").replace(r"\nolimits", "")
    out = out.replace(r"\displaystyle", "").replace(r"\textstyle", "")
    out = re.sub(r"\\begin\{(?:aligned|alignedat|gathered|align\*?)\}", r"\\begin{matrix}", out)
    out = re.sub(r"\\end\{(?:aligned|alignedat|gathered|align\*?)\}", r"\\end{matrix}", out)
    out = re.sub(r"\\(?:Big|big|Bigg|bigg)[lr]?", "", out)
    out = out.replace(r"\hdots", r"\dots")
    return out


def _contains_tall_or_matrix(elem: etree._Element) -> bool:
    tall_tags = (
        "mtable",
        "mfrac",
        "msqrt",
        "mroot",
        "munder",
        "munderover",
        "mmultiscripts",
    )
    return any(_local_name(node.tag) in tall_tags for node in elem.iter())


def _is_relational_stop(elem: etree._Element) -> bool:
    return _local_name(elem.tag) == "mo" and _plain_text(elem) in _RELATIONAL_STOP_CHARS


def _rpr_key(run: etree._Element) -> bytes:
    rpr = run.find(f"{M}rPr")
    if rpr is None:
        return b""
    return etree.tostring(rpr)


def _is_nor_run(run: etree._Element) -> bool:
    return run.find(f"{M}rPr/{M}nor") is not None


def _coalesce_runs(nodes: list[etree._Element]) -> list[etree._Element]:
    """Merge adjacent <m:r> elements sharing identical <m:rPr> (and spaces between nor runs)."""
    if len(nodes) < 2:
        return nodes

    merged: list[etree._Element] = []
    for idx, node in enumerate(nodes):
        if merged and node.tag == f"{M}r" and merged[-1].tag == f"{M}r":
            prev = merged[-1]
            same_rpr = _rpr_key(prev) == _rpr_key(node)
            space_between_nor = (
                _is_nor_run(prev)
                and _rpr_key(node) == b""
                and not "".join(node.itertext()).strip()
                and idx + 1 < len(nodes)
                and nodes[idx + 1].tag == f"{M}r"
                and _is_nor_run(nodes[idx + 1])
            )
            if same_rpr or space_between_nor:
                prev_t = prev.find(f"{M}t")
                curr_t = node.find(f"{M}t")
                if prev_t is not None and curr_t is not None:
                    combined = (prev_t.text or "") + (curr_t.text or "")
                    prev_t.text = combined
                    if combined and (combined[0].isspace() or combined[-1].isspace()):
                        prev_t.set(f"{{{XML_NS}}}space", "preserve")
                    continue
        merged.append(node)
    return merged


def _is_nary_node(elem: etree._Element) -> tuple[bool, str]:
    lname = _local_name(elem.tag)
    if lname == "mo":
        txt = _plain_text(elem)
        return (txt in _NARY_CHARS, txt)
    if lname in ("msub", "msup", "msubsup", "munder", "mover", "munderover"):
        children = _elem_children(elem)
        if children and _local_name(children[0].tag) == "mo":
            txt = _plain_text(children[0])
            return (txt in _NARY_CHARS, txt)
    return False, ""


class _MathMLToOmmlConverter:
    """Recursive MathML -> Word OMML converter using pure Python + lxml."""

    def convert_root(self, math_elem: etree._Element) -> etree._Element:
        omath = _make_m("oMath")
        for node in self._convert_sequence(_elem_children(math_elem)):
            omath.append(node)
        return omath

    def convert_to_nodes(self, elem: etree._Element) -> list[etree._Element]:
        lname = _local_name(elem.tag)
        if lname in ("math", "mrow", "mstyle", "mpadded"):
            return self._handle_sequence_container(elem)
        if lname == "mphantom":
            phant = _make_m("phant")
            ppr = _make_m("phantPr", phant)
            _make_m("show", ppr, val="off")
            e = _make_m("e", phant)
            for child_node in self._convert_sequence(_elem_children(elem)):
                e.append(child_node)
            return [phant]
        if lname == "mi":
            return self._handle_mi(elem)
        if lname == "mn":
            txt = elem.text or ""
            return [_make_run(txt)] if txt else []
        if lname == "mo":
            return self._handle_mo(elem)
        if lname == "mtext":
            txt = "".join(elem.itertext())
            return [_make_run(txt, normal_text=True)] if txt else []
        if lname == "mspace":
            width = elem.get("width", "")
            space_char = " "
            if "1em" in width or "thick" in width:
                space_char = "\u2003"
            elif "0.5em" in width or "med" in width:
                space_char = "\u2002"
            elif "thin" in width or "0.16" in width:
                space_char = "\u2009"
            return [_make_run(space_char)]
        if lname == "mfrac":
            return [self._handle_mfrac(elem)]
        if lname == "msqrt":
            return [self._handle_msqrt(elem)]
        if lname == "mroot":
            return [self._handle_mroot(elem)]
        if lname == "msup":
            return [self._handle_msup(elem)]
        if lname == "msub":
            return [self._handle_msub(elem)]
        if lname == "msubsup":
            return [self._handle_msubsup(elem)]
        if lname == "munder":
            return [self._handle_munder(elem)]
        if lname == "mover":
            return [self._handle_mover(elem)]
        if lname == "munderover":
            return [self._handle_munderover(elem)]
        if lname == "mfenced":
            return [self._handle_mfenced(elem)]
        if lname == "mtable":
            return [self._handle_mtable(elem)]
        if lname == "menclose":
            return self._handle_menclose(elem)
        if lname == "mmultiscripts":
            return [self._handle_mmultiscripts(elem)]
        return self._convert_sequence(_elem_children(elem))

    def _convert_into(self, tag: str, elem: etree._Element | None) -> etree._Element:
        if elem is None:
            return _make_m(tag)
        return _wrap_container(tag, self.convert_to_nodes(elem))

    def _handle_mi(self, elem: etree._Element) -> list[etree._Element]:
        txt = "".join(elem.itertext())
        if not txt:
            return []
        mv = elem.get("mathvariant", "")
        scr = _MATHVARIANT_SCR.get(mv)
        sty = _MATHVARIANT_STY.get(mv)
        if sty is None and txt in _KNOWN_PLAIN_FUNCS:
            sty = "p"
        return [_make_run(txt, sty=sty, scr=scr)]

    def _handle_mo(self, elem: etree._Element) -> list[etree._Element]:
        txt = "".join(elem.itertext())
        cleaned = "".join(ch for ch in txt if ch not in _INVISIBLE_CHARS)
        if not cleaned:
            return []
        mv = elem.get("mathvariant", "")
        sty = _MATHVARIANT_STY.get(mv)
        return [_make_run(cleaned, sty=sty)]

    def _handle_sequence_container(self, elem: etree._Element) -> list[etree._Element]:
        children = _elem_children(elem)
        if not children:
            return []

        if self._should_wrap_mrow_as_delim(children):
            first_txt = _plain_text(children[0])
            if len(children) == 2 and _local_name(children[1].tag) == "mtable":
                d_el = _make_m("d")
                dpr = _make_m("dPr", d_el)
                _make_m("begChr", dpr, val=first_txt)
                _make_m("endChr", dpr, val="")
                e_el = _make_m("e", d_el)
                for node in self.convert_to_nodes(children[1]):
                    e_el.append(node)
                return [d_el]

            last_txt = _plain_text(children[-1])
            d_el = _make_m("d")
            dpr = _make_m("dPr", d_el)
            _make_m("begChr", dpr, val=first_txt)
            _make_m("endChr", dpr, val=last_txt)
            e_el = _make_m("e", d_el)
            for node in self._convert_sequence(children[1:-1]):
                e_el.append(node)
            return [d_el]

        return self._convert_sequence(children)

    def _should_wrap_mrow_as_delim(self, children: list[etree._Element]) -> bool:
        if len(children) < 2 or _local_name(children[0].tag) != "mo":
            return False
        first_txt = _plain_text(children[0])
        if first_txt not in _OPEN_DELIMS:
            return False

        # Special case: \begin{cases} -> <mrow><mo>{</mo><mtable>...</mtable></mrow>
        if (
            len(children) == 2
            and first_txt in ("{", "[")
            and _local_name(children[1].tag) == "mtable"
        ):
            return True

        last = children[-1]
        if _local_name(last.tag) != "mo":
            return False
        last_txt = _plain_text(last)
        last_stretchy = last.get("stretchy") == "true"
        first_stretchy = children[0].get("stretchy") == "true"

        if last_txt == "" and (
            last_stretchy or (len(children) == 3 and _local_name(children[1].tag) == "mtable")
        ):
            pass
        elif last_txt not in _CLOSE_DELIMS:
            return False

        # Ensure opening delimiter doesn't close prematurely before children[-1]
        expected_close = _MATCHING_PAIRS.get(first_txt)
        if expected_close and last_txt == expected_close:
            depth = 1
            for mid in children[1:-1]:
                if _local_name(mid.tag) == "mo":
                    mtxt = _plain_text(mid)
                    if mtxt == first_txt:
                        depth += 1
                    elif mtxt == expected_close:
                        depth -= 1
                        if depth <= 0:
                            return False
        elif first_txt == "|" and last_txt == "|":
            has_inner_bar = any(
                _local_name(m.tag) == "mo" and _plain_text(m) == "|" for m in children[1:-1]
            )
            if has_inner_bar:
                return False

        return (
            first_stretchy
            or last_stretchy
            or any(_contains_tall_or_matrix(c) for c in children[1:-1])
        )

    def _convert_sequence(self, children: list[etree._Element]) -> list[etree._Element]:
        out: list[etree._Element] = []
        i = 0
        n = len(children)
        while i < n:
            child = children[i]
            is_nary, _ = _is_nary_node(child)
            if is_nary:
                # Consume integrand/summand siblings until top-level relational stop or next n-ary
                body_children: list[etree._Element] = []
                j = i + 1
                while j < n:
                    nxt = children[j]
                    nxt_is_nary, _ = _is_nary_node(nxt)
                    if nxt_is_nary:
                        break
                    if _is_relational_stop(nxt):
                        break
                    body_children.append(nxt)
                    j += 1
                nary_el = self._build_nary(child, body_children)
                out.append(nary_el)
                i = j
                continue

            out.extend(self.convert_to_nodes(child))
            i += 1
        return _coalesce_runs(out)

    def _build_nary(
        self,
        nary_elem: etree._Element,
        body_children: list[etree._Element],
    ) -> etree._Element:
        lname = _local_name(nary_elem.tag)
        op_chr = "∫"
        sub_el: etree._Element | None = None
        sup_el: etree._Element | None = None

        if lname == "mo":
            op_chr = _plain_text(nary_elem) or "∫"
        else:
            children = _elem_children(nary_elem)
            if children:
                op_chr = _plain_text(children[0]) or "∫"
            if lname in ("msub", "munder") and len(children) >= 2:
                sub_el = children[1]
            elif lname in ("msup", "mover") and len(children) >= 2:
                sup_el = children[1]
            elif lname in ("msubsup", "munderover") and len(children) >= 3:
                sub_el = children[1]
                sup_el = children[2]

        nary = _make_m("nary")
        npr = _make_m("naryPr", nary)
        _make_m("chr", npr, val=op_chr)
        lim_loc = "subSup" if op_chr in _INTEGRAL_CHARS else "undOvr"
        _make_m("limLoc", npr, val=lim_loc)
        _make_m("subHide", npr, val="off" if sub_el is not None else "on")
        _make_m("supHide", npr, val="off" if sup_el is not None else "on")

        nary.append(self._convert_into("sub", sub_el))
        nary.append(self._convert_into("sup", sup_el))

        e_el = _make_m("e", nary)
        if body_children:
            for node in self._convert_sequence(body_children):
                e_el.append(node)
        else:
            e_el.append(_make_run(" "))
        return nary

    def _handle_mfrac(self, elem: etree._Element) -> etree._Element:
        children = _elem_children(elem)
        num_el = children[0] if len(children) > 0 else None
        den_el = children[1] if len(children) > 1 else None

        linethickness = (elem.get("linethickness") or "").strip().lower()
        bevelled = (elem.get("bevelled") or "").strip().lower() == "true"

        if linethickness in ("0", "0pt", "0px", "0em"):
            ftype = "noBar"
        elif bevelled:
            ftype = "skw"
        else:
            ftype = "bar"

        f_el = _make_m("f")
        fpr = _make_m("fPr", f_el)
        _make_m("type", fpr, val=ftype)
        f_el.append(self._convert_into("num", num_el))
        f_el.append(self._convert_into("den", den_el))
        return f_el

    def _handle_msqrt(self, elem: etree._Element) -> etree._Element:
        rad = _make_m("rad")
        rpr = _make_m("radPr", rad)
        _make_m("degHide", rpr, val="on")
        _make_m("deg", rad)
        e_el = _make_m("e", rad)
        for node in self._convert_sequence(_elem_children(elem)):
            e_el.append(node)
        return rad

    def _handle_mroot(self, elem: etree._Element) -> etree._Element:
        children = _elem_children(elem)
        base_el = children[0] if len(children) > 0 else None
        deg_el = children[1] if len(children) > 1 else None

        rad = _make_m("rad")
        rpr = _make_m("radPr", rad)
        _make_m("degHide", rpr, val="off" if deg_el is not None else "on")
        rad.append(self._convert_into("deg", deg_el))
        rad.append(self._convert_into("e", base_el))
        return rad

    def _handle_msup(self, elem: etree._Element) -> etree._Element:
        children = _elem_children(elem)
        base_el = children[0] if len(children) > 0 else None
        sup_el = children[1] if len(children) > 1 else None
        ssup = _make_m("sSup")
        ssup.append(self._convert_into("e", base_el))
        ssup.append(self._convert_into("sup", sup_el))
        return ssup

    def _handle_msub(self, elem: etree._Element) -> etree._Element:
        children = _elem_children(elem)
        base_el = children[0] if len(children) > 0 else None
        sub_el = children[1] if len(children) > 1 else None

        if base_el is not None and _plain_text(base_el) in _LIM_FUNCS:
            return self._build_lim_low(base_el, sub_el)

        ssub = _make_m("sSub")
        ssub.append(self._convert_into("e", base_el))
        ssub.append(self._convert_into("sub", sub_el))
        return ssub

    def _handle_msubsup(self, elem: etree._Element) -> etree._Element:
        children = _elem_children(elem)
        base_el = children[0] if len(children) > 0 else None
        sub_el = children[1] if len(children) > 1 else None
        sup_el = children[2] if len(children) > 2 else None
        ss = _make_m("sSubSup")
        ss.append(self._convert_into("e", base_el))
        ss.append(self._convert_into("sub", sub_el))
        ss.append(self._convert_into("sup", sup_el))
        return ss

    def _build_lim_low(
        self,
        base_el: etree._Element | None,
        lim_el: etree._Element | None,
    ) -> etree._Element:
        lim_low = _make_m("limLow")
        if base_el is not None and _plain_text(base_el) in _LIM_FUNCS:
            e_el = _make_m("e", lim_low)
            e_el.append(_make_run(_plain_text(base_el), sty="p"))
        else:
            lim_low.append(self._convert_into("e", base_el))
        lim_low.append(self._convert_into("lim", lim_el))
        return lim_low

    def _handle_munder(self, elem: etree._Element) -> etree._Element:
        children = _elem_children(elem)
        base_el = children[0] if len(children) > 0 else None
        under_el = children[1] if len(children) > 1 else None
        under_txt = _plain_text(under_el) if under_el is not None else ""

        if under_txt in ("_", "¯", "\u00af", "\u203e", "\u0332", "\u0305"):
            bar = _make_m("bar")
            bpr = _make_m("barPr", bar)
            _make_m("pos", bpr, val="bot")
            bar.append(self._convert_into("e", base_el))
            return bar

        if under_txt in ("⏟", "\u23df", "︸"):
            gc = _make_m("groupChr")
            gpr = _make_m("groupChrPr", gc)
            _make_m("chr", gpr, val="⏟")
            _make_m("pos", gpr, val="bot")
            gc.append(self._convert_into("e", base_el))
            return gc

        return self._build_lim_low(base_el, under_el)

    def _handle_mover(self, elem: etree._Element) -> etree._Element:
        children = _elem_children(elem)
        base_el = children[0] if len(children) > 0 else None
        over_el = children[1] if len(children) > 1 else None
        over_txt = _plain_text(over_el) if over_el is not None else ""

        if over_txt in ("→", "\u20d7", "⃗", "\u2192"):
            acc = _make_m("acc")
            apr = _make_m("accPr", acc)
            _make_m("chr", apr, val="\u20d7")
            acc.append(self._convert_into("e", base_el))
            return acc

        if over_txt in ("^", "\u0302", "̂", "\u02c6"):
            acc = _make_m("acc")
            apr = _make_m("accPr", acc)
            _make_m("chr", apr, val="\u0302")
            acc.append(self._convert_into("e", base_el))
            return acc

        if over_txt in ("~", "\u0303", "̃", "\u02dc"):
            acc = _make_m("acc")
            apr = _make_m("accPr", acc)
            _make_m("chr", apr, val="\u0303")
            acc.append(self._convert_into("e", base_el))
            return acc

        if over_txt in ("¯", "\u00af", "\u203e", "\u0304", "\u0305", "_"):
            bar = _make_m("bar")
            bpr = _make_m("barPr", bar)
            _make_m("pos", bpr, val="top")
            bar.append(self._convert_into("e", base_el))
            return bar

        if over_txt in ("˙", "\u02d9", "\u0307", ".", "¨", "\u00a8", "\u0308"):
            chr_val = "\u0308" if over_txt in ("¨", "\u00a8", "\u0308") else "\u0307"
            acc = _make_m("acc")
            apr = _make_m("accPr", acc)
            _make_m("chr", apr, val=chr_val)
            acc.append(self._convert_into("e", base_el))
            return acc

        if over_txt in ("⏞", "\u23de", "︷"):
            gc = _make_m("groupChr")
            gpr = _make_m("groupChrPr", gc)
            _make_m("chr", gpr, val="⏞")
            _make_m("pos", gpr, val="top")
            gc.append(self._convert_into("e", base_el))
            return gc

        lim_upp = _make_m("limUpp")
        lim_upp.append(self._convert_into("e", base_el))
        lim_upp.append(self._convert_into("lim", over_el))
        return lim_upp

    def _handle_munderover(self, elem: etree._Element) -> etree._Element:
        children = _elem_children(elem)
        base_el = children[0] if len(children) > 0 else None
        under_el = children[1] if len(children) > 1 else None
        over_el = children[2] if len(children) > 2 else None

        low = self._build_lim_low(base_el, under_el)
        upp = _make_m("limUpp")
        e_el = _make_m("e", upp)
        e_el.append(low)
        upp.append(self._convert_into("lim", over_el))
        return upp

    def _handle_mfenced(self, elem: etree._Element) -> etree._Element:
        beg = elem.get("open", "(")
        end = elem.get("close", ")")
        seps = elem.get("separators", ",")
        children = _elem_children(elem)

        d_el = _make_m("d")
        dpr = _make_m("dPr", d_el)
        _make_m("begChr", dpr, val=beg)
        if len(children) > 1:
            sep_char = seps[0] if seps else ""
            _make_m("sepChr", dpr, val=sep_char)
        _make_m("endChr", dpr, val=end)

        if not children:
            _make_m("e", d_el)
        elif len(children) > 1 and not seps:
            e_el = _make_m("e", d_el)
            for node in self._convert_sequence(children):
                e_el.append(node)
        else:
            for child in children:
                d_el.append(self._convert_into("e", child))
        return d_el

    def _handle_mtable(self, elem: etree._Element) -> etree._Element:
        raw_rows: list[list[etree._Element]] = []
        max_cols = 0
        for row_el in _elem_children(elem):
            if _local_name(row_el.tag) != "mtr":
                continue
            cells = [c for c in _elem_children(row_el) if _local_name(c.tag) == "mtd"]
            max_cols = max(max_cols, len(cells))
            raw_rows.append(cells)

        max_cols = max(max_cols, 1)
        m_el = _make_m("m")
        mpr = _make_m("mPr", m_el)
        mcs = _make_m("mcs", mpr)
        mc = _make_m("mc", mcs)
        mc_pr = _make_m("mcPr", mc)
        _make_m("count", mc_pr, val=str(max_cols))
        _make_m("mcJc", mc_pr, val="center")

        for cells in raw_rows:
            mr = _make_m("mr", m_el)
            for idx in range(max_cols):
                if idx < len(cells):
                    e_el = _make_m("e", mr)
                    for node in self._convert_sequence(_elem_children(cells[idx])):
                        e_el.append(node)
                else:
                    _make_m("e", mr)
        return m_el

    def _handle_menclose(self, elem: etree._Element) -> list[etree._Element]:
        notation = (elem.get("notation") or "").lower()
        if "box" in notation or "roundedbox" in notation:
            bb = _make_m("borderBox")
            e_el = _make_m("e", bb)
            for node in self._convert_sequence(_elem_children(elem)):
                e_el.append(node)
            return [bb]
        return self._convert_sequence(_elem_children(elem))

    def _handle_mmultiscripts(self, elem: etree._Element) -> etree._Element:
        children = _elem_children(elem)
        base_el = children[0] if children else None
        post_pairs: list[tuple[etree._Element | None, etree._Element | None]] = []
        pre_pairs: list[tuple[etree._Element | None, etree._Element | None]] = []

        in_pre = False
        idx = 1
        while idx < len(children):
            c = children[idx]
            if _local_name(c.tag) == "mprescripts":
                in_pre = True
                idx += 1
                continue
            sub_c = None if _local_name(c.tag) == "none" else c
            sup_raw = children[idx + 1] if idx + 1 < len(children) else None
            sup_c = None if sup_raw is None or _local_name(sup_raw.tag) == "none" else sup_raw
            target = pre_pairs if in_pre else post_pairs
            target.append((sub_c, sup_c))
            idx += 2

        if pre_pairs:
            sub_pre, sup_pre = pre_pairs[0]
            spre = _make_m("sPre")
            spre.append(self._convert_into("sub", sub_pre))
            spre.append(self._convert_into("sup", sup_pre))
            spre.append(self._convert_into("e", base_el))
            return spre

        if post_pairs:
            sub_p, sup_p = post_pairs[0]
            if sub_p is not None and sup_p is not None:
                ss = _make_m("sSubSup")
                ss.append(self._convert_into("e", base_el))
                ss.append(self._convert_into("sub", sub_p))
                ss.append(self._convert_into("sup", sup_p))
                return ss
            if sup_p is not None:
                ssup = _make_m("sSup")
                ssup.append(self._convert_into("e", base_el))
                ssup.append(self._convert_into("sup", sup_p))
                return ssup
            if sub_p is not None:
                ssub = _make_m("sSub")
                ssub.append(self._convert_into("e", base_el))
                ssub.append(self._convert_into("sub", sub_p))
                return ssub

        omath = _make_m("oMath")
        if base_el is not None:
            for node in self.convert_to_nodes(base_el):
                omath.append(node)
        return omath


def latex_to_omml_fallback(tex: str) -> etree._Element:
    """Convert a LaTeX math string to an <m:oMath> element using pure-Python latex2mathml + lxml."""
    cleaned = re.sub(r"\n\s*\n+", "\n", (tex or "").strip())
    if not cleaned:
        raise ValueError("Empty LaTeX math expression.")

    try:
        mathml_xml = latex2mathml.converter.convert(cleaned)
    except Exception:
        normalized = _normalize_tex_for_mathml(cleaned)
        try:
            mathml_xml = latex2mathml.converter.convert(normalized)
        except Exception as exc:
            raise ValueError(f"Cannot convert LaTeX to MathML: {exc}") from exc

    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    math_root = etree.fromstring(mathml_xml.encode("utf-8"), parser=parser)
    return _MathMLToOmmlConverter().convert_root(math_root)


def _safe_fallback_omath(tex: str) -> etree._Element | None:
    try:
        return latex_to_omml_fallback(tex)
    except Exception:
        return None


def _sanitize_batch_tex(tex: str) -> str:
    cleaned = re.sub(r"\n\s*\n+", "\n", tex.strip())
    # Avoid trailing odd backslash escaping closing $
    backslashes = 0
    pos = len(cleaned) - 1
    while pos >= 0 and cleaned[pos] == "\\":
        backslashes += 1
        pos -= 1
    if backslashes % 2 == 1:
        cleaned += " "
    return cleaned


def _build_batch_tex_source(items: list[tuple[int, str, bool]]) -> str:
    lines = [
        r"\documentclass{article}",
        r"\usepackage{amsmath,amssymb}",
        r"\begin{document}",
    ]
    for idx, tex, is_display in items:
        safe_tex = _sanitize_batch_tex(tex)
        lines.append(f"QBANKMATHSTART{idx}END")
        lines.append("")
        if is_display:
            lines.append("$$")
            lines.append(safe_tex)
            lines.append("$$")
        else:
            lines.append(f"${safe_tex}$")
        lines.append("")
    lines.append(r"\end{document}")
    return "\n".join(lines)


def _extract_omath_from_docx_bytes(docx_bytes: bytes) -> dict[int, etree._Element]:
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        doc_xml = zf.read("word/document.xml")
    root = etree.fromstring(doc_xml, parser=parser)
    body = root.find(f"{W}body")
    if body is None:
        return {}

    extracted: dict[int, etree._Element] = {}
    current_idx: int | None = None

    for p in body.findall(f"{W}p"):
        p_text = "".join(t.text for t in p.iter(f"{W}t") if t.text)
        m_sent = _SENTINEL_RE.search(p_text)
        if m_sent:
            current_idx = int(m_sent.group(1))
            inline_omaths = list(p.iter(f"{M}oMath"))
            if inline_omaths and current_idx not in extracted:
                extracted[current_idx] = copy.deepcopy(inline_omaths[0])
                current_idx = None
            continue

        if current_idx is not None:
            omaths = list(p.iter(f"{M}oMath"))
            if omaths:
                extracted[current_idx] = copy.deepcopy(omaths[0])
                current_idx = None

    return extracted


async def _run_pandoc_chunk(
    chunk: list[tuple[int, str, bool]],
    runner: ToolchainRunner,
) -> tuple[dict[int, etree._Element], bool]:
    """Run pandoc on a batch chunk; binary-split on failure to isolate bad formulas.

    Returns (extracted_omaths_by_idx, toolchain_unavailable).
    """
    if not chunk:
        return {}, False

    tex_source = _build_batch_tex_source(chunk)
    with isolated_job_dir(runner.settings.tex_temp_dir) as job_dir:
        (job_dir / "batch.tex").write_text(tex_source, encoding="utf-8")
        res = await runner.run_pandoc(
            ["-f", "latex", "-t", "docx", "-o", "batch.docx", "batch.tex"],
            job_dir,
        )
        docx_path = job_dir / "batch.docx"
        if res.ok and docx_path.is_file():
            try:
                return _extract_omath_from_docx_bytes(docx_path.read_bytes()), False
            except Exception:
                pass

        if res.returncode == 127 or res.timed_out:
            return {}, True

    if len(chunk) <= 1:
        return {}, False

    mid = len(chunk) // 2
    left_map, left_unavail = await _run_pandoc_chunk(chunk[:mid], runner)
    if left_unavail:
        return left_map, True
    right_map, right_unavail = await _run_pandoc_chunk(chunk[mid:], runner)
    left_map.update(right_map)
    return left_map, right_unavail


async def batch_latex_to_omml(
    formulas: list[tuple[str, bool]],
    runner: ToolchainRunner | None,
) -> dict[tuple[str, bool], etree._Element | None]:
    """Batch-convert unique (tex, is_display) formulas to <m:oMath> via Pandoc + fallback."""
    unique = list(dict.fromkeys(formulas))
    if not unique:
        return {}

    result: dict[tuple[str, bool], etree._Element | None] = {}
    non_empty: list[tuple[int, str, bool]] = []
    for idx, (tex, is_display) in enumerate(unique):
        if not tex or not tex.strip():
            result[(tex, is_display)] = None
        else:
            non_empty.append((idx, tex, is_display))

    extracted_by_idx: dict[int, etree._Element] = {}
    if runner is not None and non_empty:
        for start in range(0, len(non_empty), PANDOC_BATCH_SIZE):
            chunk = non_empty[start : start + PANDOC_BATCH_SIZE]
            chunk_map, unavailable = await _run_pandoc_chunk(chunk, runner)
            extracted_by_idx.update(chunk_map)
            if unavailable:
                break

    for idx, tex, is_display in non_empty:
        omath = extracted_by_idx.get(idx)
        if omath is None:
            omath = _safe_fallback_omath(tex)
        result[(tex, is_display)] = omath

    return result

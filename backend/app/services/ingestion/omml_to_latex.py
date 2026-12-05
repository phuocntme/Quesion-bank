"""Pure-Python OMML (<m:oMath> / <m:oMathPara>) to LaTeX converter using lxml."""

from __future__ import annotations

import re

from lxml import etree

OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = f"{{{OMML_NS}}}"
W = f"{{{W_NS}}}"

_SYMBOL_MAP: dict[str, str] = {
    "−": "-",
    "–": "-",
    "′": "'",
    "″": "''",
    "‴": "'''",
    "⋅": r"\cdot ",
    "∙": r"\bullet ",
    "·": r"\cdot ",
    "×": r"\times ",
    "÷": r"\div ",
    "±": r"\pm ",
    "∓": r"\mp ",
    "≈": r"\approx ",
    "≠": r"\ne ",
    "≤": r"\le ",
    "≥": r"\ge ",
    "≡": r"\equiv ",
    "∞": r"\infty ",
    "→": r"\to ",
    "←": r"\leftarrow ",
    "↔": r"\leftrightarrow ",
    "⇒": r"\Rightarrow ",
    "⇐": r"\Leftarrow ",
    "⇔": r"\Leftrightarrow ",
    "∈": r"\in ",
    "∉": r"\notin ",
    "⊂": r"\subset ",
    "⊆": r"\subseteq ",
    "⊃": r"\supset ",
    "⊇": r"\supseteq ",
    "∪": r"\cup ",
    "∩": r"\cap ",
    "∖": r"\setminus ",
    "∅": r"\emptyset ",
    "∀": r"\forall ",
    "∃": r"\exists ",
    "⊥": r"\perp ",
    "∥": r"\parallel ",
    "∠": r"\angle ",
    "Δ": r"\Delta ",
    "α": r"\alpha ",
    "β": r"\beta ",
    "γ": r"\gamma ",
    "δ": r"\delta ",
    "ε": r"\varepsilon ",
    "θ": r"\theta ",
    "λ": r"\lambda ",
    "μ": r"\mu ",
    "π": r"\pi ",
    "ρ": r"\rho ",
    "σ": r"\sigma ",
    "φ": r"\varphi ",
    "ω": r"\omega ",
    "Ω": r"\Omega ",
    "…": r"\ldots ",
    "⋯": r"\cdots ",
    "∑": r"\sum ",
    "∏": r"\prod ",
    "∫": r"\int ",
    "\u2009": r"\,",
    "\u2003": r"\quad ",
    "\u2002": r"\enspace ",
    "\u00a0": " ",
}

_NARY_MAP: dict[str, str] = {
    "∫": r"\int",
    "∬": r"\iint",
    "∭": r"\iiint",
    "∮": r"\oint",
    "∑": r"\sum",
    "∏": r"\prod",
    "∐": r"\coprod",
    "⋃": r"\bigcup",
    "⋂": r"\bigcap",
}

_KNOWN_FUNCS: frozenset[str] = frozenset(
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
    }
)

_VIETNAMESE_CHAR_RE = re.compile(
    r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡ"
    r"ùúụủũưừứựửữỳýỵỷỹđÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨ"
    r"ÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸĐ]"
)

_DELIM_LEFT: dict[str, str] = {
    "": ".",
    "(": "(",
    "[": "[",
    "{": r"\{",
    "|": "|",
    "‖": r"\|",
    "⟨": r"\langle ",
    "⌊": r"\lfloor ",
    "⌈": r"\lceil ",
}

_DELIM_RIGHT: dict[str, str] = {
    "": ".",
    ")": ")",
    "]": "]",
    "}": r"\}",
    "|": "|",
    "‖": r"\|",
    "⟩": r"\rangle ",
    "⌋": r"\rfloor ",
    "⌉": r"\rceil ",
}

_IGNORED_PR_TAGS: frozenset[str] = frozenset(
    {
        "accPr",
        "barPr",
        "boxPr",
        "borderBoxPr",
        "dPr",
        "eqArrPr",
        "fPr",
        "funcPr",
        "groupChrPr",
        "limLowPr",
        "limUppPr",
        "mPr",
        "naryPr",
        "oMathParaPr",
        "phantPr",
        "radPr",
        "rPr",
        "sPrePr",
        "sSubPr",
        "sSubSupPr",
        "sSupPr",
        "ctrlPr",
    }
)


def _local_name(tag: object) -> str:
    if not isinstance(tag, str):
        return ""
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _m_attr(elem: etree._Element | None, attr: str, default: str | None = None) -> str | None:
    if elem is None:
        return default
    val = elem.get(f"{M}{attr}")
    if val is not None:
        return val
    return elem.get(attr, default)


def _wrap_base(latex: str) -> str:
    stripped = latex.strip()
    if not stripped:
        return ""
    if len(stripped) <= 1 and stripped.isalnum():
        return stripped
    return f"{{{stripped}}}"


def _escape_text(text: str) -> str:
    return text.replace("{", r"\{").replace("}", r"\}")


def _translate_math_text(raw: str, *, in_sup: bool = False, normal_text: bool = False) -> str:
    if not raw:
        return ""
    if normal_text or _VIETNAMESE_CHAR_RE.search(raw):
        cleaned = raw.replace("−", "-")
        return rf"\text{{{_escape_text(cleaned)}}}"

    out: list[str] = []
    for ch in raw:
        if ch in ("∘", "°"):
            out.append(r"\circ" if in_sup else r"^{\circ}")
        elif ch in _SYMBOL_MAP:
            out.append(_SYMBOL_MAP[ch])
        elif ch == "{":
            out.append(r"\{")
        elif ch == "}":
            out.append(r"\}")
        else:
            out.append(ch)
    return "".join(out)


class _OmmlConverter:
    def __init__(self) -> None:
        self.unsupported_tags: list[str] = []

    def _record_unsupported(self, tag_name: str) -> None:
        if tag_name not in self.unsupported_tags:
            self.unsupported_tags.append(tag_name)

    def convert(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        name = _local_name(elem.tag)
        if not name or name in _IGNORED_PR_TAGS:
            return ""

        if name in ("oMathPara", "oMath", "e", "num", "den", "deg", "sub", "sup", "lim", "fName"):
            return self._convert_children(elem, in_sup=in_sup)

        handler = getattr(self, f"_handle_{name}", None)
        if handler is not None:
            return handler(elem, in_sup=in_sup)

        self._record_unsupported(name)
        return self._convert_children(elem, in_sup=in_sup)

    def _convert_children(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        parts: list[str] = []
        for child in elem:
            if not isinstance(child.tag, str):
                continue
            cname = _local_name(child.tag)
            if cname in _IGNORED_PR_TAGS:
                continue
            parts.append(self.convert(child, in_sup=in_sup))
        return "".join(parts)

    def _handle_r(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        rpr = elem.find(f"{M}rPr")
        is_normal = False
        scr_val: str | None = None
        if rpr is not None:
            nor_el = rpr.find(f"{M}nor")
            if nor_el is not None and _m_attr(nor_el, "val", "on") != "off":
                is_normal = True
            scr_el = rpr.find(f"{M}scr")
            if scr_el is not None:
                scr_val = _m_attr(scr_el, "val")

        texts = [
            t.text for t in elem if isinstance(t.tag, str) and _local_name(t.tag) == "t" and t.text
        ]
        raw = "".join(texts)
        if not raw:
            return ""

        if scr_val == "double-struck":
            return rf"\mathbb{{{raw}}}"
        if scr_val == "script":
            return rf"\mathcal{{{raw}}}"
        if scr_val == "fraktur":
            return rf"\mathfrak{{{raw}}}"
        if scr_val == "sans-serif":
            return rf"\mathsf{{{raw}}}"

        return _translate_math_text(raw, in_sup=in_sup, normal_text=is_normal)

    def _handle_f(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        fpr = elem.find(f"{M}fPr")
        ftype = "bar"
        if fpr is not None:
            type_el = fpr.find(f"{M}type")
            if type_el is not None:
                ftype = _m_attr(type_el, "val", "bar") or "bar"

        num_el = elem.find(f"{M}num")
        den_el = elem.find(f"{M}den")
        num = self.convert(num_el).strip() if num_el is not None else ""
        den = self.convert(den_el).strip() if den_el is not None else ""

        if ftype == "noBar":
            return rf"\binom{{{num}}}{{{den}}}"
        if ftype in ("lin", "skw"):
            return f"{num}/{den}"
        return rf"\frac{{{num}}}{{{den}}}"

    def _handle_rad(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        deg_el = elem.find(f"{M}deg")
        e_el = elem.find(f"{M}e")
        deg = self.convert(deg_el).strip() if deg_el is not None else ""
        body = self.convert(e_el).strip() if e_el is not None else ""
        if deg:
            return rf"\sqrt[{deg}]{{{body}}}"
        return rf"\sqrt{{{body}}}"

    def _handle_sSup(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        e_el = elem.find(f"{M}e")
        sup_el = elem.find(f"{M}sup")
        base = self.convert(e_el).strip() if e_el is not None else ""
        sup = self.convert(sup_el, in_sup=True).strip() if sup_el is not None else ""
        if not sup:
            return base
        return f"{_wrap_base(base)}^{{{sup}}}"

    def _handle_sSub(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        e_el = elem.find(f"{M}e")
        sub_el = elem.find(f"{M}sub")
        base = self.convert(e_el).strip() if e_el is not None else ""
        sub = self.convert(sub_el).strip() if sub_el is not None else ""
        if not sub:
            return base
        return f"{_wrap_base(base)}_{{{sub}}}"

    def _handle_sSubSup(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        e_el = elem.find(f"{M}e")
        sub_el = elem.find(f"{M}sub")
        sup_el = elem.find(f"{M}sup")
        base = self.convert(e_el).strip() if e_el is not None else ""
        sub = self.convert(sub_el).strip() if sub_el is not None else ""
        sup = self.convert(sup_el, in_sup=True).strip() if sup_el is not None else ""
        out = _wrap_base(base)
        if sub:
            out += f"_{{{sub}}}"
        if sup:
            out += f"^{{{sup}}}"
        return out

    def _handle_sPre(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        e_el = elem.find(f"{M}e")
        sub_el = elem.find(f"{M}sub")
        sup_el = elem.find(f"{M}sup")
        base = self.convert(e_el).strip() if e_el is not None else ""
        sub = self.convert(sub_el).strip() if sub_el is not None else ""
        sup = self.convert(sup_el, in_sup=True).strip() if sup_el is not None else ""
        pre = ""
        if sub:
            pre += f"_{{{sub}}}"
        if sup:
            pre += f"^{{{sup}}}"
        return f"{{}}{pre}{base}"

    def _handle_d(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        dpr = elem.find(f"{M}dPr")
        beg = "("
        end = ")"
        sep = "|"
        if dpr is not None:
            b_el = dpr.find(f"{M}begChr")
            e_el = dpr.find(f"{M}endChr")
            s_el = dpr.find(f"{M}sepChr")
            if b_el is not None:
                beg = _m_attr(b_el, "val", "(")
                if beg is None:
                    beg = ""
            if e_el is not None:
                end = _m_attr(e_el, "val", ")")
                if end is None:
                    end = ""
            if s_el is not None:
                sep = _m_attr(s_el, "val", "|") or "|"

        e_nodes = elem.findall(f"{M}e")
        # Special case: { eqArr } with empty endChr -> \begin{cases}...\end{cases}
        if len(e_nodes) == 1 and beg == "{" and end == "":
            children = [c for c in e_nodes[0] if isinstance(c.tag, str)]
            if len(children) == 1 and _local_name(children[0].tag) == "eqArr":
                rows = [self.convert(row_e).strip() for row_e in children[0].findall(f"{M}e")]
                return r"\begin{cases}" + r" \\ ".join(rows) + r"\end{cases}"
            if len(children) == 1 and _local_name(children[0].tag) == "m":
                rows = self._matrix_rows(children[0])
                if rows and all(len(r) == 2 and r[0] == "" for r in rows):
                    return r"\begin{cases}" + r" \\ ".join(r[1] for r in rows) + r"\end{cases}"

        # Special case: [ eqArr ] with empty endChr -> \left[\begin{aligned}...\end{aligned}\right.
        if len(e_nodes) == 1 and beg == "[" and end == "":
            children = [c for c in e_nodes[0] if isinstance(c.tag, str)]
            if len(children) == 1 and _local_name(children[0].tag) == "eqArr":
                rows = [self.convert(row_e).strip() for row_e in children[0].findall(f"{M}e")]
                return r"\left[\begin{aligned}" + r" \\ ".join(rows) + r"\end{aligned}\right."

        inner_parts = [self.convert(e).strip() for e in e_nodes]
        sep_latex = r" \middle" + _DELIM_LEFT.get(sep, sep) + " "
        inner = sep_latex.join(inner_parts) if len(inner_parts) > 1 else "".join(inner_parts)

        left_tok = _DELIM_LEFT.get(beg, beg)
        right_tok = _DELIM_RIGHT.get(end, end)

        # Keep simple (x) and [a; b) clean when not wrapping multi-line environments
        simple_delims = beg in ("(", "[", "|") and end in (")", "]", "|")
        has_multiline = (
            r"\begin{" in inner or r"\frac" in inner or r"\sum" in inner or r"\int" in inner
        )
        if simple_delims and not has_multiline and len(inner_parts) == 1:
            return f"{beg}{inner}{end}"

        return rf"\left{left_tok}{inner}\right{right_tok}"

    def _handle_eqArr(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        rows = [self.convert(e).strip() for e in elem.findall(f"{M}e")]
        return r"\begin{aligned}" + r" \\ ".join(rows) + r"\end{aligned}"

    def _matrix_rows(self, elem: etree._Element) -> list[list[str]]:
        rows: list[list[str]] = []
        for mr in elem.findall(f"{M}mr"):
            cells = [self.convert(e).strip() for e in mr.findall(f"{M}e")]
            rows.append(cells)
        return rows

    def _handle_m(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        rows = self._matrix_rows(elem)
        if not rows:
            return ""
        # Drop uniformly empty leading column (common in Word aligned equation blocks)
        while rows and all(len(r) > 1 and r[0] == "" for r in rows):
            rows = [r[1:] for r in rows]
        if all(len(r) == 1 for r in rows):
            return r"\begin{aligned}" + r" \\ ".join(r[0] for r in rows) + r"\end{aligned}"
        joined_rows = [" & ".join(r) for r in rows]
        return r"\begin{aligned}" + r" \\ ".join(joined_rows) + r"\end{aligned}"

    def _handle_acc(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        acc_pr = elem.find(f"{M}accPr")
        chr_val = "\u0302"
        if acc_pr is not None:
            chr_el = acc_pr.find(f"{M}chr")
            if chr_el is not None:
                chr_val = _m_attr(chr_el, "val", "\u0302") or "\u0302"

        e_el = elem.find(f"{M}e")
        inner = self.convert(e_el).strip() if e_el is not None else ""
        base_len = len(re.sub(r"[^A-Za-z0-9]", "", inner))

        if chr_val in ("⃗", "\u20d7", "→"):
            cmd = r"\vec" if base_len <= 1 else r"\overrightarrow"
            return rf"{cmd}{{{inner}}}"
        if chr_val in ("̂", "\u0302", "^"):
            cmd = r"\hat" if base_len <= 1 else r"\widehat"
            return rf"{cmd}{{{inner}}}"
        if chr_val in ("̃", "\u0303", "~"):
            cmd = r"\tilde" if base_len <= 1 else r"\widetilde"
            return rf"{cmd}{{{inner}}}"
        if chr_val in ("̄", "\u0304", "\u0305", "‾"):
            cmd = r"\bar" if base_len <= 1 else r"\overline"
            return rf"{cmd}{{{inner}}}"
        return rf"\widehat{{{inner}}}"

    def _handle_bar(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        bar_pr = elem.find(f"{M}barPr")
        pos = "top"
        if bar_pr is not None:
            pos_el = bar_pr.find(f"{M}pos")
            if pos_el is not None:
                pos = _m_attr(pos_el, "val", "top") or "top"
        e_el = elem.find(f"{M}e")
        inner = self.convert(e_el).strip() if e_el is not None else ""
        if pos == "bot":
            return rf"\underline{{{inner}}}"
        return rf"\overline{{{inner}}}"

    def _handle_limLow(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        e_el = elem.find(f"{M}e")
        lim_el = elem.find(f"{M}lim")
        base = self.convert(e_el).strip() if e_el is not None else ""
        lim = self.convert(lim_el).strip() if lim_el is not None else ""
        if base in _KNOWN_FUNCS:
            return rf"\{base}_{{{lim}}} "
        return rf"\underset{{{lim}}}{{{base}}}"

    def _handle_limUpp(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        e_el = elem.find(f"{M}e")
        lim_el = elem.find(f"{M}lim")
        base = self.convert(e_el).strip() if e_el is not None else ""
        lim = self.convert(lim_el).strip() if lim_el is not None else ""
        return rf"\overset{{{lim}}}{{{base}}}"

    def _handle_nary(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        nary_pr = elem.find(f"{M}naryPr")
        op_chr = "∫"
        if nary_pr is not None:
            chr_el = nary_pr.find(f"{M}chr")
            if chr_el is not None:
                op_chr = _m_attr(chr_el, "val", "∫") or "∫"
        op_latex = _NARY_MAP.get(op_chr, r"\int")
        sub_el = elem.find(f"{M}sub")
        sup_el = elem.find(f"{M}sup")
        e_el = elem.find(f"{M}e")
        sub = self.convert(sub_el).strip() if sub_el is not None else ""
        sup = self.convert(sup_el, in_sup=True).strip() if sup_el is not None else ""
        body = self.convert(e_el).strip() if e_el is not None else ""
        out = op_latex
        if sub:
            out += f"_{{{sub}}}"
        if sup:
            out += f"^{{{sup}}}"
        if body:
            out += f" {body}"
        return out

    def _handle_func(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        fn_el = elem.find(f"{M}fName")
        e_el = elem.find(f"{M}e")
        fn = self.convert(fn_el).strip() if fn_el is not None else ""
        body = self.convert(e_el).strip() if e_el is not None else ""
        if fn in _KNOWN_FUNCS:
            return rf"\{fn} {body}".strip()
        if fn:
            return rf"\operatorname{{{fn}}} {body}".strip()
        return body

    def _handle_box(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        e_el = elem.find(f"{M}e")
        return self.convert(e_el, in_sup=in_sup) if e_el is not None else ""

    def _handle_borderBox(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        e_el = elem.find(f"{M}e")
        inner = self.convert(e_el, in_sup=in_sup).strip() if e_el is not None else ""
        return rf"\boxed{{{inner}}}"

    def _handle_groupChr(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        pr = elem.find(f"{M}groupChrPr")
        chr_val = "⏟"
        if pr is not None:
            chr_el = pr.find(f"{M}chr")
            if chr_el is not None:
                chr_val = _m_attr(chr_el, "val", "⏟") or "⏟"
        e_el = elem.find(f"{M}e")
        inner = self.convert(e_el).strip() if e_el is not None else ""
        if chr_val in ("⏞", "︷"):
            return rf"\overbrace{{{inner}}}"
        return rf"\underbrace{{{inner}}}"

    def _handle_phant(self, elem: etree._Element, *, in_sup: bool = False) -> str:
        e_el = elem.find(f"{M}e")
        inner = self.convert(e_el).strip() if e_el is not None else ""
        return rf"\phantom{{{inner}}}"


def omml_element_to_latex(elem: etree._Element) -> tuple[str, list[str]]:
    """Convert an <m:oMath> or <m:oMathPara> lxml element into (latex, unsupported_tags)."""
    converter = _OmmlConverter()
    latex = converter.convert(elem).strip()
    latex = re.sub(r" {2,}", " ", latex)
    return latex, converter.unsupported_tags


def convert_omml_xml(xml_str: str) -> tuple[str, list[str]]:
    """Parse an OMML XML string and return (latex, unsupported_tags)."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    elem = etree.fromstring(xml_str.encode("utf-8"), parser=parser)
    return omml_element_to_latex(elem)

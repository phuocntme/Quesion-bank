"""Unit tests for pure-Python OMML fallback, math segment splitting, and batching."""

from __future__ import annotations

import latex2mathml.converter
import pytest
from lxml import etree

from app.services.exports.omml_writer import (
    M,
    batch_latex_to_omml,
    latex_to_omml_fallback,
    split_math_segments,
)
from app.services.ingestion.omml_to_latex import omml_element_to_latex


def _tag_names(elem: etree._Element) -> list[str]:
    return [etree.QName(node).localname for node in elem.iter() if isinstance(node.tag, str)]


def test_split_math_segments_delimiters_and_backslash_parity():
    assert split_math_segments("") == []

    raw = r"Giá 10\$ và $x_1^2$ cùng $$a+b$$, thêm \(y-1\) và \[z^3\], dấu \\$k=1$."
    segs = split_math_segments(raw)
    assert segs == [
        ("text", "Giá 10$ và "),
        ("inline", "x_1^2"),
        ("text", " cùng "),
        ("display", "a+b"),
        ("text", ", thêm "),
        ("inline", "y-1"),
        ("text", " và "),
        ("display", "z^3"),
        ("text", r", dấu \\"),
        ("inline", "k=1"),
        ("text", "."),
    ]

    # Unclosed delimiter stays safe plain text
    assert split_math_segments("Chưa đóng $x + 1") == [("text", "Chưa đóng $x + 1")]


def test_omml_fallback_fraction_and_roots():
    elem = latex_to_omml_fallback(r"\frac{x^2 + 1}{\sqrt{x - 1}}")
    assert etree.QName(elem).localname == "oMath"
    tags = _tag_names(elem)
    assert "f" in tags
    assert "sSup" in tags
    assert "rad" in tags

    nth = latex_to_omml_fallback(r"\sqrt[3]{2x + 1}")
    assert etree.QName(nth).localname == "oMath"
    rad = nth.find(f".//{M}rad")
    assert rad is not None
    deg = rad.find(f"{M}deg")
    assert deg is not None
    assert "".join(deg.itertext()).strip() == "3"


def test_omml_fallback_scripts_and_limits():
    elem = latex_to_omml_fallback(r"a_{n+1} + x_1^2")
    tags = _tag_names(elem)
    assert "sSub" in tags
    assert "sSubSup" in tags

    lim_elem = latex_to_omml_fallback(r"\lim_{x \to 1^{-}} f(x)")
    lim_tags = _tag_names(lim_elem)
    assert "limLow" in lim_tags
    lim_low = lim_elem.find(f".//{M}limLow")
    assert lim_low is not None
    base_txt = "".join(lim_low.find(f"{M}e").itertext()).strip()
    assert base_txt == "lim"


def test_omml_fallback_nary_sum_and_integral():
    sum_elem = latex_to_omml_fallback(r"\sum_{i=1}^{n} i^2")
    nary = sum_elem.find(f".//{M}nary")
    assert nary is not None
    assert "".join(nary.find(f"{M}sub").itertext()).strip() == "i=1"
    assert "".join(nary.find(f"{M}sup").itertext()).strip() == "n"
    assert "".join(nary.find(f"{M}e").itertext()).strip() != ""

    int_elem = latex_to_omml_fallback(r"\int_{0}^{1} x\,dx")
    int_nary = int_elem.find(f".//{M}nary")
    assert int_nary is not None
    assert "".join(int_nary.find(f"{M}sub").itertext()).strip() == "0"
    assert "".join(int_nary.find(f"{M}sup").itertext()).strip() == "1"


def test_omml_fallback_cases_matrix_vectors_and_vietnamese_text():
    cases_elem = latex_to_omml_fallback(r"\begin{cases} x = 1 \\ y = 2 \end{cases}")
    tags = _tag_names(cases_elem)
    assert "d" in tags
    assert "m" in tags
    assert len(cases_elem.findall(f".//{M}mr")) == 2

    mat_elem = latex_to_omml_fallback(r"\begin{pmatrix} 1 & 2 \\ 3 & 4 \end{pmatrix}")
    assert mat_elem.find(f".//{M}d") is not None
    assert len(mat_elem.findall(f".//{M}mr")) == 2
    assert len(mat_elem.findall(f".//{M}mr/{M}e")) == 4

    vi_elem = latex_to_omml_fallback(r"\text{Giá trị nhỏ nhất} = 5")
    nor_runs = [r for r in vi_elem.findall(f".//{M}r") if r.find(f"{M}rPr/{M}nor") is not None]
    assert nor_runs
    nor_text = " ".join("".join("".join(r.itertext()) for r in nor_runs).split())
    assert "Giá trị nhỏ nhất" in nor_text

    vec_elem = latex_to_omml_fallback(r"\vec{u} + \overrightarrow{AB} + \widehat{BAC}")
    assert len(vec_elem.findall(f".//{M}acc")) >= 3

    # Bidirectional sanity check using Phase 1 OMML -> LaTeX parser
    roundtrip, unsupported = omml_element_to_latex(cases_elem)
    assert unsupported == []
    compact = roundtrip.replace(" ", "")
    assert "x=1" in compact
    assert "y=2" in compact


@pytest.mark.asyncio
async def test_batch_latex_to_omml_without_runner_dedup_and_graceful_none(monkeypatch):
    real_convert = latex2mathml.converter.convert

    def fake_convert(tex: str, *args, **kwargs):
        if "unsupported_macro_boom" in tex:
            raise RuntimeError("boom")
        return real_convert(tex, *args, **kwargs)

    monkeypatch.setattr(latex2mathml.converter, "convert", fake_convert)

    formulas = [
        (r"\frac{1}{2}", False),
        (r"\frac{1}{2}", False),
        (r"\sqrt{x+1}", True),
        ("", False),
        (r"\unsupported_macro_boom", False),
    ]
    res = await batch_latex_to_omml(formulas, runner=None)
    assert len(res) == 4
    assert res[(r"\frac{1}{2}", False)] is not None
    assert res[(r"\frac{1}{2}", False)].find(f".//{M}f") is not None
    assert res[(r"\sqrt{x+1}", True)] is not None
    assert res[("", False)] is None
    assert res[(r"\unsupported_macro_boom", False)] is None

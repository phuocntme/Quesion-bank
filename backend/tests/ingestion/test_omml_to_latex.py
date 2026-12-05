"""Golden tests for pure-Python OMML -> LaTeX converter and full scan of 2,574 sample formulas."""

from __future__ import annotations

import zipfile
from pathlib import Path

from lxml import etree

from app.services.ingestion.omml_to_latex import M, convert_omml_xml, omml_element_to_latex

SAMPLE_DOCX = (
    Path(__file__).resolve().parents[3]
    / "example-data"
    / "Bo_de_on_tap_CK1_Toan12_ThS_Truong_Tran_Thu_Thuy.docx"
)

OMML_NS_DECL = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'


def test_omml_fraction_and_radical():
    xml = f"""
    <m:oMath {OMML_NS_DECL}>
      <m:f>
        <m:fPr><m:type m:val="bar"/></m:fPr>
        <m:num>
          <m:r><m:t>x</m:t></m:r>
          <m:sSup><m:e><m:r><m:t>2</m:t></m:r></m:e><m:sup><m:r><m:t>3</m:t></m:r></m:sup></m:sSup>
        </m:num>
        <m:den>
          <m:rad>
            <m:radPr><m:degHide m:val="on"/></m:radPr><m:deg/><m:e><m:r><m:t>x+1</m:t></m:r></m:e>
          </m:rad>
        </m:den>
      </m:f>
    </m:oMath>
    """
    latex, unsupported = convert_omml_xml(xml)
    assert unsupported == []
    assert latex == r"\frac{x2^{3}}{\sqrt{x+1}}"


def test_omml_cases_and_left_bracket_system():
    cases_xml = f"""
    <m:oMath {OMML_NS_DECL}>
      <m:d>
        <m:dPr><m:begChr m:val="{{"/><m:endChr m:val=""/></m:dPr>
        <m:e>
          <m:eqArr>
            <m:e><m:r><m:t>x=1</m:t></m:r></m:e>
            <m:e><m:r><m:t>y=2</m:t></m:r></m:e>
          </m:eqArr>
        </m:e>
      </m:d>
    </m:oMath>
    """
    latex, unsupported = convert_omml_xml(cases_xml)
    assert unsupported == []
    assert latex == r"\begin{cases}x=1 \\ y=2\end{cases}"

    or_xml = cases_xml.replace('m:val="{"', 'm:val="["')
    latex_or, _ = convert_omml_xml(or_xml)
    assert latex_or == r"\left[\begin{aligned}x=1 \\ y=2\end{aligned}\right."


def test_omml_vectors_angles_degrees_limits_and_double_struck():
    vec_xml = f"""
    <m:oMath {OMML_NS_DECL}>
      <m:acc><m:accPr><m:chr m:val="⃗"/></m:accPr><m:e><m:r><m:t>AB</m:t></m:r></m:e></m:acc>
      <m:r><m:t>+</m:t></m:r>
      <m:acc><m:accPr><m:chr m:val="⃗"/></m:accPr><m:e><m:r><m:t>u</m:t></m:r></m:e></m:acc>
      <m:r><m:t>,</m:t></m:r>
      <m:acc><m:accPr><m:chr m:val="̂"/></m:accPr><m:e><m:r><m:t>BAC</m:t></m:r></m:e></m:acc>
      <m:r><m:t>=</m:t></m:r>
      <m:sSup><m:e><m:r><m:t>120</m:t></m:r></m:e><m:sup><m:r><m:t>∘</m:t></m:r></m:sup></m:sSup>
    </m:oMath>
    """
    latex, _ = convert_omml_xml(vec_xml)
    assert r"\overrightarrow{AB}" in latex
    assert r"\vec{u}" in latex
    assert r"\widehat{BAC}" in latex
    assert r"^{\circ}" in latex
    assert r"^{^\circ}" not in latex

    lim_xml = f"""
    <m:oMath {OMML_NS_DECL}>
      <m:limLow>
        <m:e><m:r><m:t>lim</m:t></m:r></m:e>
        <m:lim>
          <m:r><m:t>x→</m:t></m:r>
          <m:sSup><m:e><m:r><m:t>1</m:t></m:r></m:e><m:sup><m:r><m:t>−</m:t></m:r></m:sup></m:sSup>
        </m:lim>
      </m:limLow>
      <m:r><m:rPr><m:scr m:val="double-struck"/></m:rPr><m:t>R</m:t></m:r>
    </m:oMath>
    """
    lim_latex, _ = convert_omml_xml(lim_xml)
    assert r"\lim_{x\to 1^{-}}" in lim_latex
    assert r"\mathbb{R}" in lim_latex


def test_omml_nary_matrix_and_unsupported_tag():
    xml = f"""
    <m:oMath {OMML_NS_DECL}>
      <m:nary>
        <m:naryPr><m:chr m:val="∑"/></m:naryPr>
        <m:sub><m:r><m:t>i=1</m:t></m:r></m:sub>
        <m:sup><m:r><m:t>n</m:t></m:r></m:sup>
        <m:e><m:r><m:t>x</m:t></m:r></m:e>
      </m:nary>
      <m:weirdCustomTag><m:r><m:t>z</m:t></m:r></m:weirdCustomTag>
    </m:oMath>
    """
    latex, unsupported = convert_omml_xml(xml)
    assert r"\sum_{i=1}^{n} x" in latex
    assert unsupported == ["weirdCustomTag"]


def test_omml_all_2574_formulas_in_sample_docx():
    assert SAMPLE_DOCX.is_file()
    with zipfile.ZipFile(SAMPLE_DOCX) as zf:
        root = etree.fromstring(zf.read("word/document.xml"))

    omaths = list(root.iter(f"{M}oMath"))
    assert len(omaths) == 2574

    unsupported_all: list[str] = []
    for elem in omaths:
        latex, unsupported = omml_element_to_latex(elem)
        assert isinstance(latex, str) and len(latex) > 0
        unsupported_all.extend(unsupported)

    assert unsupported_all == []

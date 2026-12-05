"""Unit tests for VariationTable SVG and tkz-tab LaTeX generators."""

from __future__ import annotations

from app.schemas.figures import VariationTableSpec
from app.services.figures.variation_table import (
    render_variation_table_svg,
    render_variation_table_tkz_tab,
)


def test_variation_table_cubic_svg_and_tkz_tab():
    spec = VariationTableSpec(
        title="Bảng biến thiên hàm bậc 3",
        points=[
            {"x": r"-\infty", "deriv_mark": "", "y_pos": "bot", "y_text": r"-\infty"},
            {"x": "-1", "deriv_mark": "0", "y_pos": "top", "y_text": "3"},
            {"x": "1", "deriv_mark": "0", "y_pos": "bot", "y_text": "-1"},
            {"x": r"+\infty", "deriv_mark": "", "y_pos": "top", "y_text": r"+\infty"},
        ],
        interval_signs=["+", "-", "+"],
    )
    svg = render_variation_table_svg(spec)
    assert "<svg" in svg
    assert "-∞" in svg
    assert "+∞" in svg
    assert "bbt-arrow" in svg

    tkz = render_variation_table_tkz_tab(spec)
    assert r"\tkzTabInit" in tkz
    assert r"\tkzTabLine" in tkz
    assert r"\tkzTabVar" in tkz
    assert "vietnam" not in tkz


def test_variation_table_rational_double_bar_and_hatched_quartic():
    rational_spec = VariationTableSpec(
        points=[
            {"x": r"-\infty", "deriv_mark": "", "y_pos": "mid", "y_text": "2"},
            {
                "x": "1",
                "deriv_mark": "d",
                "y_pos": "d_both",
                "y_text": "",
                "y_left": r"-\infty",
                "y_left_pos": "bot",
                "y_right": r"+\infty",
                "y_right_pos": "top",
            },
            {"x": r"+\infty", "deriv_mark": "", "y_pos": "mid", "y_text": "2"},
        ],
        interval_signs=["-", "-"],
    )
    r_svg = render_variation_table_svg(rational_spec)
    assert "<line" in r_svg
    assert "-∞" in r_svg and "+∞" in r_svg

    r_tkz = render_variation_table_tkz_tab(rational_spec)
    assert "d" in r_tkz
    assert "-D+/" in r_tkz

    hatched_spec = VariationTableSpec(
        points=[
            {"x": r"-\infty", "deriv_mark": "", "y_pos": "top", "y_text": r"+\infty"},
            {"x": "-2", "deriv_mark": "0", "y_pos": "bot", "y_text": "0"},
            {"x": "2", "deriv_mark": "d", "y_pos": "bot", "y_text": "0"},
            {"x": r"+\infty", "deriv_mark": "", "y_pos": "top", "y_text": r"+\infty"},
        ],
        interval_signs=["-", "h", "+"],
    )
    h_svg = render_variation_table_svg(hatched_spec)
    assert "url(#bbt-hatch)" in h_svg
    h_tkz = render_variation_table_tkz_tab(hatched_spec)
    assert ", h, " in h_tkz

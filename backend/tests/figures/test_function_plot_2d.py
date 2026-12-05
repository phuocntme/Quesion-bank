"""Unit tests for safe expr_parser and 2D Function Plot SVG/pgfplots generators."""

from __future__ import annotations

import math

import pytest

from app.schemas.figures import FunctionPlot2DSpec
from app.services.figures.expr_parser import (
    compile_math_expr,
    to_pgfplots_expr,
    validate_math_expr,
)
from app.services.figures.function_plot_2d import (
    render_function_plot_pgfplots,
    render_function_plot_svg,
)


def test_expr_parser_safe_evaluation_and_injection_rejection():
    validate_math_expr("2x^3 - 3(x - 1) + sin(pi*x/2) + cot(1) + log(10)")
    fn = compile_math_expr("2x^2 - 3x + 1")
    assert fn(2.0) == pytest.approx(3.0)

    # Right-associative power and unary minus precedence
    assert compile_math_expr("-x^2")(3.0) == pytest.approx(-9.0)
    assert compile_math_expr("2^3^2")(0.0) == pytest.approx(512.0)

    # Domain errors yield NaN cleanly rather than raising
    assert math.isnan(compile_math_expr("(2x-1)/(x-1)")(1.0))
    assert math.isnan(compile_math_expr("sqrt(x)")(-4.0))

    pgf = to_pgfplots_expr("2x + cot(x) + log(x)")
    assert "1/tan(x)" in pgf
    assert "log10(x)" in pgf
    assert "(2*x)" in pgf

    unsafe_exprs = [
        "__import__('os').system('id')",
        "eval('1+1')",
        "constructor",
        r"\write18{ls}",
        "x; 1+1",
        "os.system('id')",
        "",
    ]
    for bad in unsafe_exprs:
        with pytest.raises(ValueError):
            validate_math_expr(bad)


def test_function_plot_2d_svg_and_pgfplots_asymptotes_and_trig():
    spec = FunctionPlot2DSpec(
        x_min=-4,
        x_max=5,
        y_min=-4,
        y_max=6,
        curves=[
            {"expr": "(2x - 1)/(x - 1)", "color": "#1D4ED8", "label": "y = (2x-1)/(x-1)"},
            {"expr": "sin(x)", "color": "#059669", "dashed": True},
        ],
        asymptotes=[
            {"kind": "vertical", "value": 1.0, "color": "#DC2626"},
            {"kind": "horizontal", "value": 2.0, "color": "#DC2626"},
        ],
        horizontal_lines=[{"y": 3.5, "label": "y = 3,5", "dashed": True}],
        points=[
            {
                "x": 0.0,
                "y": 1.0,
                "label": "A(0;1)",
                "project_axes": True,
                "x_tick_label": "0",
                "y_tick_label": "1",
            }
        ],
    )

    svg = render_function_plot_svg(spec)
    assert "<svg" in svg
    assert '<clipPath id="plot-clip"' in svg
    # Vertical asymptote splits curve into >= 2 separate polylines
    assert svg.count("<polyline") >= 3

    pgf = render_function_plot_pgfplots(spec)
    assert "trig format=rad" in pgf
    assert "unbounded coords=jump" in pgf
    assert r"\definecolor{qplotC0}{HTML}{1D4ED8}" in pgf
    assert r"\begin{axis}" in pgf

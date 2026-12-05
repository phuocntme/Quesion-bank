"""Integration tests for TikZ/tkz-tab/pgfplots compilation inside qbank-dev-tex."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.schemas.figures import FunctionPlot2DSpec, VariationTableSpec
from app.services.export.toolchain import ToolchainRunner
from app.services.figures.function_plot_2d import render_function_plot_pgfplots
from app.services.figures.svg_rasterizer import svg_bytes_to_png
from app.services.figures.tikz_compiler import compile_tikz_to_svg
from app.services.figures.tikz_templates import TIKZ_TEMPLATES
from app.services.figures.variation_table import render_variation_table_tkz_tab


def _tex_settings() -> Settings:
    return Settings(
        tex_execution_mode="docker_exec",
        tex_docker_container="qbank-dev-tex",
        tex_temp_dir="/tmp/qbank-work",
    )


async def _require_tex_runner() -> ToolchainRunner:
    runner = ToolchainRunner(_tex_settings())
    health = await runner.check_health()
    if not health.get("healthy"):
        pytest.skip(f"qbank-dev-tex toolchain not available: {health}")
    return runner


@pytest.mark.tex
async def test_compile_bbt_pgfplots_3d_tikz_and_rasterize():
    runner = await _require_tex_runner()

    # 1. Variation table with || double bar
    bbt_spec = VariationTableSpec(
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
    bbt_res = await compile_tikz_to_svg(render_variation_table_tkz_tab(bbt_spec), runner)
    assert bbt_res.ok, bbt_res.log
    assert bbt_res.svg_bytes is not None and b"<svg" in bbt_res.svg_bytes
    assert b"<script" not in bbt_res.svg_bytes

    # 2. 2D Function plot (pgfplots)
    plot_spec = FunctionPlot2DSpec(
        x_min=-4,
        x_max=4,
        y_min=-4,
        y_max=5,
        curves=[{"expr": "(2x-1)/(x-1)"}],
        asymptotes=[{"kind": "vertical", "value": 1.0}],
    )
    plot_res = await compile_tikz_to_svg(render_function_plot_pgfplots(plot_spec), runner)
    assert plot_res.ok, plot_res.log
    assert plot_res.svg_bytes is not None and b"<svg" in plot_res.svg_bytes

    # 3. 3D template pyramid_sabcd + NewComputerModern10 font check + PNG rasterization
    pyr_src = TIKZ_TEMPLATES["pyramid_sabcd"]["source_code"]
    pyr_res = await compile_tikz_to_svg(pyr_src, runner, font_key="new_cm")
    assert pyr_res.ok, pyr_res.log
    assert pyr_res.svg_bytes is not None
    png_bytes = await svg_bytes_to_png(pyr_res.svg_bytes, runner, dpi=300)
    assert png_bytes.startswith(b"\x89PNG")

    # 4. Dangerous \write18 rejected before touching TeX
    with pytest.raises(ValueError):
        await compile_tikz_to_svg(r"\write18{id}", runner)

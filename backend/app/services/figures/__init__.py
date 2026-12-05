"""Vector figure generators, safe expression parser, TikZ compiler, and SVG rasterizer."""

from app.services.figures.expr_parser import (
    compile_math_expr,
    to_pgfplots_expr,
    validate_math_expr,
)
from app.services.figures.function_plot_2d import (
    render_function_plot_pgfplots,
    render_function_plot_svg,
)
from app.services.figures.svg_rasterizer import svg_bytes_to_pdf, svg_bytes_to_png
from app.services.figures.tikz_compiler import (
    TikzCompileResult,
    compile_tikz_to_svg,
    compute_tikz_cache_key,
)
from app.services.figures.tikz_templates import TIKZ_TEMPLATES, list_tikz_templates
from app.services.figures.variation_table import (
    render_variation_table_svg,
    render_variation_table_tkz_tab,
)

__all__ = [
    "TIKZ_TEMPLATES",
    "TikzCompileResult",
    "compile_math_expr",
    "compile_tikz_to_svg",
    "compute_tikz_cache_key",
    "list_tikz_templates",
    "render_function_plot_pgfplots",
    "render_function_plot_svg",
    "render_variation_table_svg",
    "render_variation_table_tkz_tab",
    "svg_bytes_to_pdf",
    "svg_bytes_to_png",
    "to_pgfplots_expr",
    "validate_math_expr",
]

"""SVG to PNG (300 DPI for DOCX) and SVG to vector PDF (for XeLaTeX) via rsvg-convert."""

from __future__ import annotations

from app.core.storage import sanitize_svg
from app.services.export.toolchain import ToolchainRunner, isolated_job_dir


async def svg_bytes_to_png(
    svg_bytes: bytes,
    runner: ToolchainRunner,
    *,
    dpi: int = 300,
) -> bytes:
    """Rasterize sanitized SVG bytes to high-DPI PNG bytes using rsvg-convert."""
    clean_svg = sanitize_svg(svg_bytes)
    with isolated_job_dir(runner.settings.tex_temp_dir) as job_dir:
        (job_dir / "input.svg").write_bytes(clean_svg)
        res = await runner.run_rsvg_convert("input.svg", "output.png", job_dir, fmt="png", dpi=dpi)
        out_path = job_dir / "output.png"
        if not res.ok or not out_path.is_file():
            raise RuntimeError(f"rsvg-convert PNG thất bại: {res.combined_log}")
        return out_path.read_bytes()


async def svg_bytes_to_pdf(
    svg_bytes: bytes,
    runner: ToolchainRunner,
) -> bytes:
    """Convert sanitized SVG bytes to vector PDF bytes using rsvg-convert."""
    clean_svg = sanitize_svg(svg_bytes)
    with isolated_job_dir(runner.settings.tex_temp_dir) as job_dir:
        (job_dir / "input.svg").write_bytes(clean_svg)
        res = await runner.run_rsvg_convert("input.svg", "output.pdf", job_dir, fmt="pdf")
        out_path = job_dir / "output.pdf"
        if not res.ok or not out_path.is_file():
            raise RuntimeError(f"rsvg-convert PDF thất bại: {res.combined_log}")
        return out_path.read_bytes()

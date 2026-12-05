"""TikZ -> XeLaTeX (-no-pdf) -> dvisvgm (--no-fonts) -> sanitized SVG compiler."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from app.core.storage import sanitize_svg
from app.services.export.font_map import resolve_font_family
from app.services.export.toolchain import ToolchainRunner, assert_safe_latex, isolated_job_dir

PREAMBLE_VERSION = "v1"


@dataclass(slots=True)
class TikzCompileResult:
    ok: bool
    svg_bytes: bytes | None = None
    sha256: str | None = None
    log: str = ""
    error: str | None = None


def compute_tikz_cache_key(source_code: str, font_key: str = "tex_gyre_termes") -> str:
    """Compute deterministic SHA-256 cache key for TikZ source + preamble/font version."""
    payload = f"{PREAMBLE_VERSION}:{font_key}:{source_code.strip()}".encode()
    return hashlib.sha256(payload).hexdigest()


def extract_latex_error(log_text: str) -> str:
    """Extract concise LaTeX `! ...` error lines from XeLaTeX output."""
    lines = log_text.splitlines()
    for idx, line in enumerate(lines):
        if line.startswith("! "):
            snippet = lines[idx : min(len(lines), idx + 4)]
            return "\n".join(snippet).strip()
    tail = [ln for ln in lines[-8:] if ln.strip()]
    return "\n".join(tail).strip() or "Biên dịch XeLaTeX thất bại."


def build_standalone_tikz_doc(source_code: str, font_key: str = "tex_gyre_termes") -> str:
    """Wrap TikZ snippet in a safe standalone XeLaTeX preview document."""
    font_name = resolve_font_family(font_key)
    return (
        "\\documentclass[tikz,border=4pt]{standalone}\n"
        "\\usepackage{fontspec}\n"
        f"\\setmainfont{{{font_name}}}\n"
        "\\usepackage{amsmath,amssymb,amsfonts}\n"
        "\\usepackage{tikz}\n"
        "\\usepackage{pgfplots}\n"
        "\\pgfplotsset{compat=1.18}\n"
        "\\usepackage{tkz-tab}\n"
        "\\usetikzlibrary{arrows.meta,calc,patterns,positioning}\n"
        "\\begin{document}\n"
        f"{source_code.strip()}\n"
        "\\end{document}\n"
    )


async def compile_tikz_to_svg(
    source_code: str,
    runner: ToolchainRunner,
    *,
    font_key: str = "tex_gyre_termes",
) -> TikzCompileResult:
    """Compile TikZ source to sanitized SVG via xelatex -no-pdf and dvisvgm --no-fonts."""
    assert_safe_latex(source_code)
    doc = build_standalone_tikz_doc(source_code, font_key=font_key)
    assert_safe_latex(doc)

    with isolated_job_dir(runner.settings.tex_temp_dir) as job_dir:
        tex_path = job_dir / "main.tex"
        tex_path.write_text(doc, encoding="utf-8")

        tex_res = await runner.run_xelatex("main.tex", job_dir, no_pdf=True)
        if not tex_res.ok:
            log = tex_res.combined_log
            if tex_res.timed_out:
                err = "Quá thời gian biên dịch TikZ."
            else:
                err = extract_latex_error(log)
            return TikzCompileResult(ok=False, log=log, error=err)

        xdv_path = job_dir / "main.xdv"
        if not xdv_path.is_file():
            log = tex_res.combined_log
            return TikzCompileResult(
                ok=False,
                log=log,
                error="XeLaTeX không tạo được tệp XDV trung gian.",
            )

        dvi_res = await runner.run_dvisvgm("main.xdv", "main.svg", job_dir)
        combined_log = "\n".join(p for p in (tex_res.combined_log, dvi_res.combined_log) if p)
        svg_path = job_dir / "main.svg"
        if not dvi_res.ok or not svg_path.is_file():
            return TikzCompileResult(
                ok=False,
                log=combined_log,
                error=dvi_res.stderr.strip() or "dvisvgm chuyển SVG thất bại.",
            )

        raw_svg = svg_path.read_bytes()
        clean_svg = sanitize_svg(raw_svg)
        sha = hashlib.sha256(clean_svg).hexdigest()
        return TikzCompileResult(
            ok=True,
            svg_bytes=clean_svg,
            sha256=sha,
            log=combined_log,
        )

"""XeLaTeX PDF compiler executing isolated 1-pass or 2-pass builds."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.services.export.toolchain import ToolchainRunner, assert_safe_latex, isolated_job_dir
from app.services.figures.tikz_compiler import extract_latex_error


@dataclass(slots=True)
class PdfCompileResult:
    ok: bool
    pdf_bytes: bytes | None = None
    tex_source: str = ""
    log: str = ""
    error: str | None = None
    passes: int = 1


def _safe_rel_path(job_dir: Path, rel_path: str) -> Path:
    if not rel_path or rel_path.startswith("/") or "\\" in rel_path:
        raise ValueError(f"Đường dẫn tài nguyên không hợp lệ: {rel_path}")
    target = (job_dir / rel_path).resolve()
    if not target.is_relative_to(job_dir.resolve()):
        raise ValueError(f"Đường dẫn tài nguyên vượt khỏi thư mục job: {rel_path}")
    return target


async def compile_latex_to_pdf(
    tex_source: str,
    asset_files: dict[str, bytes],
    runner: ToolchainRunner,
    *,
    two_pass: bool = False,
    timeout_sec: int | None = None,
) -> PdfCompileResult:
    """Compile LaTeX source + relative assets to PDF via isolated XeLaTeX passes."""
    assert_safe_latex(tex_source)
    passes = 2 if two_pass else 1
    logs: list[str] = []

    with isolated_job_dir(runner.settings.tex_temp_dir) as job_dir:
        for rel_path, content in asset_files.items():
            dest = _safe_rel_path(job_dir, rel_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)

            if rel_path.lower().endswith(".svg"):
                pdf_rel = rel_path[:-4] + ".pdf"
                rsvg_res = await runner.run_rsvg_convert(
                    rel_path,
                    pdf_rel,
                    job_dir,
                    fmt="pdf",
                )
                if rsvg_res.combined_log:
                    logs.append(rsvg_res.combined_log)
                if not rsvg_res.ok:
                    return PdfCompileResult(
                        ok=False,
                        tex_source=tex_source,
                        log="\n".join(logs),
                        error=f"Không thể chuyển SVG sang PDF: {rel_path}",
                        passes=0,
                    )

        (job_dir / "main.tex").write_text(tex_source, encoding="utf-8")

        for pass_idx in range(1, passes + 1):
            tex_res = await runner.run_xelatex(
                "main.tex",
                job_dir,
                no_pdf=False,
                timeout_sec=timeout_sec,
            )
            if tex_res.combined_log:
                logs.append(f"=== Pass {pass_idx}/{passes} ===\n{tex_res.combined_log}")
            if not tex_res.ok:
                full_log = "\n".join(logs)
                err = (
                    "Quá thời gian biên dịch PDF."
                    if tex_res.timed_out
                    else extract_latex_error(tex_res.combined_log or full_log)
                )
                return PdfCompileResult(
                    ok=False,
                    tex_source=tex_source,
                    log=full_log,
                    error=err,
                    passes=pass_idx,
                )

        pdf_path = job_dir / "main.pdf"
        if not pdf_path.is_file():
            return PdfCompileResult(
                ok=False,
                tex_source=tex_source,
                log="\n".join(logs),
                error="XeLaTeX không tạo được tệp main.pdf.",
                passes=passes,
            )

        pdf_bytes = pdf_path.read_bytes()
        if not pdf_bytes.startswith(b"%PDF-"):
            return PdfCompileResult(
                ok=False,
                tex_source=tex_source,
                log="\n".join(logs),
                error="Tệp đầu ra không đúng định dạng PDF.",
                passes=passes,
            )

        return PdfCompileResult(
            ok=True,
            pdf_bytes=pdf_bytes,
            tex_source=tex_source,
            log="\n".join(logs),
            passes=passes,
        )

"""Isolated TeX/Pandoc/rsvg-convert execution runner (local & Cách C docker_exec)."""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.core.config import Settings

MAX_LOG_BYTES = 64 * 1024

_DANGEROUS_LATEX_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\\write\s*18\b"), r"\write18"),
    (re.compile(r"\\immediate\s*\\write\b"), r"\immediate\write"),
    (re.compile(r"\\(?:input|include)\s*(?:\{\s*(?:/|\\string)|/)"), r"\input/include path"),
    (re.compile(r"\\openin\b"), r"\openin"),
    (re.compile(r"\\openout\b"), r"\openout"),
    (re.compile(r"\\read\b"), r"\read"),
    (re.compile(r"\\catcode\b"), r"\catcode"),
    (re.compile(r"\\directlua\b"), r"\directlua"),
    (re.compile(r"\\latelua\b"), r"\latelua"),
    (re.compile(r"\\pdfshellescape\b"), r"\pdfshellescape"),
    (re.compile(r"\\special\s*\{"), r"\special{"),
    (
        re.compile(r"\\usepackage(?:\s*\[[^\]]*\])?\s*\{[^}]*\bvietnam\b[^}]*\}"),
        r"\usepackage{vietnam}",
    ),
    (
        re.compile(r"\\usepackage\s*\[[^\]]*\bT5\b[^\]]*\]\s*\{[^}]*\bfontenc\b[^}]*\}"),
        r"\usepackage[T5]{fontenc}",
    ),
]


def assert_safe_latex(tex: str) -> None:
    """Reject dangerous LaTeX primitives and disallowed legacy Vietnamese TeX packages."""
    for pattern, label in _DANGEROUS_LATEX_RULES:
        if pattern.search(tex):
            raise ValueError(f"Mã LaTeX chứa lệnh/gói bị cấm vì lý do bảo mật: {label}")


def extract_latex_error(log_text: str) -> str:
    """Extract concise LaTeX `! ...` error lines from XeLaTeX output."""
    lines = log_text.splitlines()
    for idx, line in enumerate(lines):
        if line.startswith("! "):
            snippet = lines[idx : min(len(lines), idx + 4)]
            return "\n".join(snippet).strip()
    tail = [ln for ln in lines[-8:] if ln.strip()]
    return "\n".join(tail).strip() or "Biên dịch XeLaTeX thất bại."


@contextmanager
def isolated_job_dir(base_dir: str | Path) -> Iterator[Path]:
    """Create an isolated temp job dir with assets/ and .home/.texmf-var, cleaning up on exit."""
    base = Path(base_dir)
    base.mkdir(parents=True, exist_ok=True)
    (base / ".home" / ".texmf-var").mkdir(parents=True, exist_ok=True)
    job_dir = base / str(uuid.uuid4())
    (job_dir / "assets").mkdir(parents=True, exist_ok=True)
    try:
        yield job_dir
    finally:
        shutil.rmtree(job_dir, ignore_errors=True)


def _truncate_log(text: str, max_bytes: int = MAX_LOG_BYTES) -> str:
    raw = text.encode("utf-8", errors="replace")
    if len(raw) <= max_bytes:
        return text
    marker = b"\n...[truncated]...\n"
    keep = max(0, max_bytes - len(marker))
    tail = raw[-keep:].decode("utf-8", errors="ignore") if keep else ""
    return marker.decode("utf-8") + tail


@dataclass(slots=True)
class ToolchainResult:
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False
    command: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out

    @property
    def combined_log(self) -> str:
        parts = [p for p in (self.stdout.strip(), self.stderr.strip()) if p]
        return _truncate_log("\n".join(parts))


class ToolchainRunner:
    """Unified subprocess runner supporting local binaries and isolated docker_exec."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def build_command(
        self,
        binary: str,
        args: Sequence[str],
        job_dir: str | Path,
        timeout_sec: int,
    ) -> list[str]:
        """Build argv list without shell=True for local or docker_exec execution."""
        if self.settings.tex_execution_mode == "docker_exec":
            home_dir = str(Path(self.settings.tex_temp_dir) / ".home")
            return [
                "docker",
                "exec",
                "-w",
                str(job_dir),
                "-e",
                "openin_any=p",
                "-e",
                "openout_any=p",
                "-e",
                f"HOME={home_dir}",
                "-e",
                f"TEXMFVAR={home_dir}/.texmf-var",
                self.settings.tex_docker_container,
                "timeout",
                "--kill-after=3",
                str(timeout_sec),
                binary,
                *args,
            ]
        return [binary, *args]

    def _local_env(self) -> dict[str, str]:
        env = dict(os.environ)
        env["openin_any"] = "p"
        env["openout_any"] = "p"
        return env

    async def _exec(
        self,
        binary: str,
        args: Sequence[str],
        job_dir: str | Path,
        timeout_sec: int,
    ) -> ToolchainResult:
        cmd = self.build_command(binary, args, job_dir, timeout_sec)
        host_timeout = timeout_sec + 5
        env = None if self.settings.tex_execution_mode == "docker_exec" else self._local_env()

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=str(job_dir),
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as exc:
            return ToolchainResult(
                returncode=127,
                stdout="",
                stderr=_truncate_log(f"Không tìm thấy công cụ '{cmd[0]}': {exc}"),
                timed_out=False,
                command=cmd,
            )

        try:
            out_b, err_b = await asyncio.wait_for(proc.communicate(), timeout=host_timeout)
            rc = int(proc.returncode or 0)
            timed_out = self.settings.tex_execution_mode == "docker_exec" and rc in (124, 137)
            return ToolchainResult(
                returncode=rc,
                stdout=_truncate_log(out_b.decode("utf-8", errors="replace")),
                stderr=_truncate_log(err_b.decode("utf-8", errors="replace")),
                timed_out=timed_out,
                command=cmd,
            )
        except TimeoutError:
            proc.kill()
            out_b, err_b = await proc.communicate()
            return ToolchainResult(
                returncode=124,
                stdout=_truncate_log(out_b.decode("utf-8", errors="replace")),
                stderr=_truncate_log(
                    err_b.decode("utf-8", errors="replace")
                    + f"\nProcess exceeded timeout ({timeout_sec}s)."
                ),
                timed_out=True,
                command=cmd,
            )

    async def run_xelatex(
        self,
        tex_filename: str,
        job_dir: str | Path,
        *,
        no_pdf: bool = False,
        timeout_sec: int | None = None,
    ) -> ToolchainResult:
        default_timeout = (
            self.settings.tex_tikz_timeout_sec if no_pdf else self.settings.tex_pdf_timeout_sec
        )
        t_sec = timeout_sec if timeout_sec is not None else default_timeout
        args = ["-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error"]
        if no_pdf:
            args.append("-no-pdf")
        args.append(tex_filename)
        return await self._exec(self.settings.xelatex_bin, args, job_dir, t_sec)

    async def run_dvisvgm(
        self,
        xdv_filename: str,
        svg_filename: str,
        job_dir: str | Path,
        *,
        timeout_sec: int | None = None,
    ) -> ToolchainResult:
        t_sec = timeout_sec if timeout_sec is not None else self.settings.tex_tikz_timeout_sec
        args = ["--no-fonts", "--exact-bbox", "-o", svg_filename, xdv_filename]
        return await self._exec(self.settings.dvisvgm_bin, args, job_dir, t_sec)

    async def run_pandoc(
        self,
        args: Sequence[str],
        job_dir: str | Path,
        *,
        timeout_sec: int | None = None,
    ) -> ToolchainResult:
        t_sec = timeout_sec if timeout_sec is not None else self.settings.tex_pdf_timeout_sec
        return await self._exec(self.settings.pandoc_bin, args, job_dir, t_sec)

    async def run_rsvg_convert(
        self,
        svg_filename: str,
        output_filename: str,
        job_dir: str | Path,
        *,
        fmt: str = "png",
        dpi: int = 300,
        timeout_sec: int | None = None,
    ) -> ToolchainResult:
        t_sec = timeout_sec if timeout_sec is not None else self.settings.tex_tikz_timeout_sec
        if fmt == "pdf":
            args = ["-f", "pdf", "-o", output_filename, svg_filename]
        else:
            args = ["-f", fmt, "-d", str(dpi), "-p", str(dpi), "-o", output_filename, svg_filename]
        return await self._exec(self.settings.rsvg_convert_bin, args, job_dir, t_sec)

    async def check_health(self) -> dict[str, Any]:
        """Check availability and versions of xelatex, dvisvgm, pandoc, and rsvg-convert."""
        tools: dict[str, dict[str, Any]] = {}
        bins = {
            "xelatex": self.settings.xelatex_bin,
            "dvisvgm": self.settings.dvisvgm_bin,
            "pandoc": self.settings.pandoc_bin,
            "rsvg_convert": self.settings.rsvg_convert_bin,
        }
        with isolated_job_dir(self.settings.tex_temp_dir) as job_dir:
            for key, binary in bins.items():
                res = await self._exec(binary, ["--version"], job_dir, 10)
                output = res.stdout or res.stderr
                first_line = output.splitlines()[0] if output else ""
                tools[key] = {
                    "available": res.ok,
                    "version": first_line.strip(),
                    "returncode": res.returncode,
                }
        return {
            "mode": self.settings.tex_execution_mode,
            "container": (
                self.settings.tex_docker_container
                if self.settings.tex_execution_mode == "docker_exec"
                else None
            ),
            "healthy": all(t["available"] for t in tools.values()),
            "tools": tools,
        }

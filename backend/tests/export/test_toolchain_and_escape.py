"""Unit tests for Phase 2 WS0/WS1: LaTeX safety, escaping, ToolchainRunner, and figure DTOs."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.schemas.figures import FunctionPlot2DSpec, VariationTableSpec
from app.services.export.font_map import resolve_font_family, validate_font_key
from app.services.export.latex_escape import escape_latex_text
from app.services.export.toolchain import ToolchainRunner, assert_safe_latex, isolated_job_dir


def test_assert_safe_latex_blocks_dangerous_macros_and_legacy_vietnamese_pkgs():
    # Safe XeLaTeX source passes
    assert_safe_latex(
        r"""
        \documentclass{article}
        \usepackage{fontspec}
        \usepackage{amsmath,amssymb}
        \input{assets/table1}
        \begin{document}Xin chào\end{document}
        """
    )

    dangerous_samples = [
        r"\write18{rm -rf /}",
        r"\immediate\write18{id}",
        r"\input{/etc/passwd}",
        r"\input{\string|id}",
        r"\include{/etc/shadow}",
        r"\openin\myfile=secret.txt",
        r"\openout\myfile=out.txt",
        r"\catcode`\@=11",
        r"\directlua{os.execute('id')}",
        r"\special{ps: plotfile}",
        r"\usepackage[utf8]{vietnam}",
        r"\usepackage[T5]{fontenc}",
    ]
    for sample in dangerous_samples:
        with pytest.raises(ValueError):
            assert_safe_latex(sample)


def test_escape_latex_text_preserves_all_math_delimiters_and_backslash_parity():
    assert escape_latex_text("") == ""
    assert escape_latex_text(r"Giá trị 50% & #1 _ {a} ~ ^ \test") == (
        r"Giá trị 50\% \& \#1 \_ \{a\} \textasciitilde{} \textasciicircum{} \textbackslash{}test"
    )
    # Escaped literal dollar stays literal; math spans stay untouched
    assert escape_latex_text(r"Giá 10\$ và $x_1^2 + \frac{1}{2}$") == (
        r"Giá 10\$ và $x_1^2 + \frac{1}{2}$"
    )
    # Escaped backslash \\ followed by real math delimiter $
    assert escape_latex_text(r"Dấu \\$x_1 + y_2$") == (
        r"Dấu \textbackslash{}\textbackslash{}$x_1 + y_2$"
    )
    # $$...$$, \(...\), \[...\] preserved while surrounding plain text is escaped
    raw = r"Đề & $$a_1 + \$5$$ và \(x^2 + b_0\) hoặc \[c_n = 100%\]!"
    expected = r"Đề \& $$a_1 + \$5$$ và \(x^2 + b_0\) hoặc \[c_n = 100%\]!"
    assert escape_latex_text(raw) == expected


def test_toolchain_runner_command_shapes_and_isolated_dir(tmp_path):
    with isolated_job_dir(tmp_path) as job_dir:
        assert job_dir.is_dir()
        assert (job_dir / "assets").is_dir()
        assert (tmp_path / ".home" / ".texmf-var").is_dir()
    assert not job_dir.exists()

    local_cfg = Settings(tex_execution_mode="local", tex_temp_dir=str(tmp_path))
    local_runner = ToolchainRunner(local_cfg)
    assert local_runner.build_command("xelatex", ["-no-pdf", "main.tex"], tmp_path, 30) == [
        "xelatex",
        "-no-pdf",
        "main.tex",
    ]

    docker_cfg = Settings(
        tex_execution_mode="docker_exec",
        tex_docker_container="qbank-dev-tex",
        tex_temp_dir="/tmp/qbank-work",
    )
    docker_runner = ToolchainRunner(docker_cfg)
    job_path = Path("/tmp/qbank-work/job-123")
    cmd = docker_runner.build_command(
        "xelatex",
        ["-no-shell-escape", "-interaction=nonstopmode", "main.tex"],
        job_path,
        30,
    )
    assert cmd == [
        "docker",
        "exec",
        "-w",
        "/tmp/qbank-work/job-123",
        "-e",
        "openin_any=p",
        "-e",
        "openout_any=p",
        "-e",
        "HOME=/tmp/qbank-work/.home",
        "-e",
        "TEXMFVAR=/tmp/qbank-work/.home/.texmf-var",
        "qbank-dev-tex",
        "timeout",
        "--kill-after=3",
        "30",
        "xelatex",
        "-no-shell-escape",
        "-interaction=nonstopmode",
        "main.tex",
    ]


def test_font_map_and_figure_spec_validation():
    assert resolve_font_family("tex_gyre_termes") == "TeX Gyre Termes"
    assert resolve_font_family("stix_two") == "STIX Two Text"
    assert resolve_font_family("libertine") == "Linux Libertine O"
    assert resolve_font_family("new_cm") == "NewComputerModern10"
    assert resolve_font_family("unknown") == "TeX Gyre Termes"
    assert validate_font_key("stix_two") == "stix_two"
    with pytest.raises(ValueError):
        validate_font_key("comic_sans")

    valid_vt = VariationTableSpec(
        points=[
            {"x": r"-\infty", "deriv_mark": "", "y_pos": "bot", "y_text": r"-\infty"},
            {"x": "0", "deriv_mark": "0", "y_pos": "top", "y_text": "1"},
            {"x": r"+\infty", "deriv_mark": "", "y_pos": "bot", "y_text": r"-\infty"},
        ],
        interval_signs=["+", "-"],
    )
    assert len(valid_vt.points) == 3

    with pytest.raises(ValidationError):
        VariationTableSpec(
            points=[
                {"x": r"-\infty", "y_pos": "bot", "y_text": r"-\infty"},
                {"x": r"+\infty", "y_pos": "top", "y_text": r"+\infty"},
            ],
            interval_signs=["+", "-"],  # should be length 1
        )

    valid_plot = FunctionPlot2DSpec(
        x_min=-4,
        x_max=4,
        y_min=-3,
        y_max=5,
        curves=[{"expr": "x^3 - 3*x + 1"}],
    )
    assert valid_plot.x_min == -4

    with pytest.raises(ValidationError):
        FunctionPlot2DSpec(x_min=5, x_max=2, curves=[{"expr": "x"}])

    with pytest.raises(ValidationError):
        FunctionPlot2DSpec(x_step=0, curves=[{"expr": "x"}])

"""Export and TeX toolchain package."""

from app.services.export.font_map import (
    DEFAULT_FONT_KEY,
    FONT_MAP,
    resolve_font_family,
    validate_font_key,
)
from app.services.export.latex_builder import (
    build_collection_latex,
    build_exam_latex,
    build_tex_zip_bytes,
)
from app.services.export.latex_escape import escape_latex_text, normalize_math_unicode
from app.services.export.models import (
    ExportAssetData,
    ExportBranding,
    ExportCollectionData,
    ExportExam,
    ExportQuestion,
    ExportSection,
)
from app.services.export.toolchain import (
    ToolchainResult,
    ToolchainRunner,
    assert_safe_latex,
    isolated_job_dir,
)
from app.services.export.xelatex_runner import PdfCompileResult, compile_latex_to_pdf

__all__ = [
    "DEFAULT_FONT_KEY",
    "ExportAssetData",
    "ExportBranding",
    "ExportCollectionData",
    "ExportExam",
    "ExportQuestion",
    "ExportSection",
    "FONT_MAP",
    "PdfCompileResult",
    "ToolchainResult",
    "ToolchainRunner",
    "assert_safe_latex",
    "build_collection_latex",
    "build_exam_latex",
    "build_tex_zip_bytes",
    "compile_latex_to_pdf",
    "escape_latex_text",
    "isolated_job_dir",
    "normalize_math_unicode",
    "resolve_font_family",
    "validate_font_key",
]

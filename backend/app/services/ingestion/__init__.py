"""Pure-Python DOCX ingestion pipeline (OMML, tables, segmentation, matching, QA)."""

from app.services.ingestion.matcher import (
    ParsedImportResult,
    ParsedQuestionDraft,
    parse_docx_combined,
    parse_docx_split_pair,
)
from app.services.ingestion.omml_to_latex import convert_omml_xml, omml_element_to_latex
from app.services.ingestion.qa_validator import (
    DEFAULT_CV_7991_PROFILE,
    validate_exam_section_points,
    validate_question_draft,
)

__all__ = [
    "DEFAULT_CV_7991_PROFILE",
    "ParsedImportResult",
    "ParsedQuestionDraft",
    "convert_omml_xml",
    "omml_element_to_latex",
    "parse_docx_combined",
    "parse_docx_split_pair",
    "validate_exam_section_points",
    "validate_question_draft",
]

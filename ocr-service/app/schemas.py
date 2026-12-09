"""Pydantic schemas for the lightweight OCR + Cropper + Markdown sandbox."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

TextEngineName = Literal["viesvtr_math", "viesvtr", "tesseract", "rapidocr"]


class HealthOut(BaseModel):
    status: str = "ok"
    device: str = "cpu"
    cpu_threads: int
    engines: dict[str, bool]
    ai_assist_enabled: bool = False
    ai_assist_provider: str = "disabled"


class PdfInspectOut(BaseModel):
    filename: str
    file_type: Literal["pdf", "image"]
    total_pages: int
    width: int
    height: int
    size_bytes: int
    suggested_pages: str


class BlockOut(BaseModel):
    index: int
    label: str
    bbox: list[int] | None = None
    content: str = ""


class FigureOut(BaseModel):
    index: int
    filename: str
    url: str
    bbox_norm: list[float]
    width: int
    height: int


class SessionPageOut(BaseModel):
    page_number: int
    width: int
    height: int
    display_image_url: str
    layout_image_url: str | None = None
    blocks: list[BlockOut] = Field(default_factory=list)


class SessionCreateOut(BaseModel):
    session_id: str
    filename: str
    file_type: Literal["pdf", "image"]
    total_source_pages: int
    loaded_pages: list[int]
    elapsed_ms: int
    pages: list[SessionPageOut] = Field(default_factory=list)
    figures: list[FigureOut] = Field(default_factory=list)
    markdown: str = ""
    markdown_download_url: str
    json_download_url: str


class PageOcrRequest(BaseModel):
    engine: TextEngineName = "viesvtr_math"
    auto_postprocess: bool = True
    force_image_ocr: bool = False


class PageOcrOut(BaseModel):
    page_number: int
    engine: str
    elapsed_ms: int
    text: str
    raw_text: str = ""
    changes_applied: list[str] = Field(default_factory=list)
    layout_image_url: str
    blocks: list[BlockOut] = Field(default_factory=list)
    auto_cropped_figures: list[FigureOut] = Field(default_factory=list)


class RegionActionRequest(BaseModel):
    action: Literal["crop_figure", "ocr_formula", "ocr_text"]
    x1: float = Field(ge=0.0, le=1.0)
    y1: float = Field(ge=0.0, le=1.0)
    x2: float = Field(ge=0.0, le=1.0)
    y2: float = Field(ge=0.0, le=1.0)
    text_engine: TextEngineName = "viesvtr"
    formula_display: bool = True

    @model_validator(mode="after")
    def _validate_bounds(self) -> RegionActionRequest:
        if self.x2 <= self.x1 or self.y2 <= self.y1:
            raise ValueError("Tọa độ vùng chọn phải thỏa mãn x2 > x1 và y2 > y1.")
        return self


class RegionActionOut(BaseModel):
    action: str
    page_number: int
    elapsed_ms: int
    text: str | None = None
    latex: str | None = None
    markdown_snippet: str
    figure: FigureOut | None = None


class PostprocessOptionsIn(BaseModel):
    strip_headers_footers: bool = True
    fix_vietnamese_typos: bool = True
    remove_diagram_noise: bool = True
    merge_split_fractions: bool = True
    fix_grouped_tables: bool = True
    normalize_inline_math: bool = True
    extract_questions: bool = True


class PostprocessRequest(BaseModel):
    markdown: str | None = None
    options: PostprocessOptionsIn = Field(default_factory=PostprocessOptionsIn)


class PostprocessWarningOut(BaseModel):
    code: str
    message: str


class StructuredChoiceOut(BaseModel):
    key: str
    text: str


class StructuredTableOut(BaseModel):
    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)


class StructuredQuestionOut(BaseModel):
    exam_index: int = 1
    part_label: str
    question_number: int
    question_type: str
    stem_markdown: str
    options: list[StructuredChoiceOut] = Field(default_factory=list)
    statements: list[StructuredChoiceOut] = Field(default_factory=list)
    tables: list[StructuredTableOut] = Field(default_factory=list)
    figure_urls: list[str] = Field(default_factory=list)
    answer_key: Any = None
    solution_markdown: str = ""
    warnings: list[PostprocessWarningOut] = Field(default_factory=list)


class PostprocessResponse(BaseModel):
    session_id: str
    cleaned_markdown: str
    changes_applied: list[str] = Field(default_factory=list)
    warnings: list[PostprocessWarningOut] = Field(default_factory=list)
    questions: list[StructuredQuestionOut] = Field(default_factory=list)
    stats: dict[str, int] = Field(default_factory=dict)
    questions_download_url: str
    markdown_download_url: str


class SaveDraftRequest(BaseModel):
    markdown: str


class SaveDraftOut(BaseModel):
    session_id: str
    saved_bytes: int
    markdown_download_url: str
    json_download_url: str


class AiAssistRequest(BaseModel):
    mode: Literal["page", "region"] = "page"
    bbox_norm: list[float] | None = None
    prompt_hint: str | None = None


class SessionSummaryOut(BaseModel):
    session_id: str
    filename: str
    created_at: datetime
    loaded_pages: list[int] = Field(default_factory=list)
    elapsed_ms: int

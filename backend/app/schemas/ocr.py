"""Schemas for integrated OCR Workbench bridge and Markdown-to-Import staging conversion."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

OcrEngineName = Literal["viesvtr_math", "viesvtr", "tesseract", "rapidocr"]


class OcrHealthOut(BaseModel):
    available: bool
    status: str
    service_url: str
    device: str = "cpu"
    cpu_threads: int = 0
    engines: dict[str, bool] = Field(default_factory=dict)
    ai_assist_enabled: bool = False
    ai_assist_provider: str = "disabled"
    detail: str | None = None


class OcrInspectOut(BaseModel):
    filename: str
    file_type: Literal["pdf", "image"]
    total_pages: int
    width: int
    height: int
    size_bytes: int
    suggested_pages: str


class OcrBlockOut(BaseModel):
    index: int
    label: str
    bbox: list[int] | None = None
    content: str = ""


class OcrFigureOut(BaseModel):
    index: int
    filename: str
    url: str
    bbox_norm: list[float]
    width: int
    height: int


class OcrSessionPageOut(BaseModel):
    page_number: int
    width: int
    height: int
    display_image_url: str
    layout_image_url: str | None = None
    blocks: list[OcrBlockOut] = Field(default_factory=list)


class OcrSessionOut(BaseModel):
    session_id: str
    filename: str
    file_type: Literal["pdf", "image"]
    total_source_pages: int
    loaded_pages: list[int] = Field(default_factory=list)
    elapsed_ms: int
    pages: list[OcrSessionPageOut] = Field(default_factory=list)
    figures: list[OcrFigureOut] = Field(default_factory=list)
    markdown: str = ""
    markdown_download_url: str = ""
    json_download_url: str = ""


class OcrSessionSummaryOut(BaseModel):
    session_id: str
    filename: str
    created_at: datetime
    loaded_pages: list[int] = Field(default_factory=list)
    elapsed_ms: int


class OcrPageRequest(BaseModel):
    engine: OcrEngineName = "viesvtr_math"
    auto_postprocess: bool = True
    force_image_ocr: bool = False


class OcrPageOut(BaseModel):
    page_number: int
    engine: str
    elapsed_ms: int
    text: str
    raw_text: str = ""
    changes_applied: list[str] = Field(default_factory=list)
    layout_image_url: str
    blocks: list[OcrBlockOut] = Field(default_factory=list)
    auto_cropped_figures: list[OcrFigureOut] = Field(default_factory=list)


class OcrRegionRequest(BaseModel):
    action: Literal["crop_figure", "ocr_formula", "ocr_text"]
    x1: float = Field(ge=0.0, le=1.0)
    y1: float = Field(ge=0.0, le=1.0)
    x2: float = Field(ge=0.0, le=1.0)
    y2: float = Field(ge=0.0, le=1.0)
    text_engine: OcrEngineName = "viesvtr"
    formula_display: bool = True


class OcrRegionOut(BaseModel):
    action: str
    page_number: int
    elapsed_ms: int
    text: str | None = None
    latex: str | None = None
    markdown_snippet: str
    figure: OcrFigureOut | None = None


class OcrPostprocessRequest(BaseModel):
    markdown: str | None = None
    options: dict[str, Any] = Field(default_factory=dict)


class OcrPostprocessOut(BaseModel):
    session_id: str
    cleaned_markdown: str
    changes_applied: list[str] = Field(default_factory=list)
    warnings: list[dict[str, Any]] = Field(default_factory=list)
    questions: list[dict[str, Any]] = Field(default_factory=list)
    stats: dict[str, int] = Field(default_factory=dict)
    questions_download_url: str = ""
    markdown_download_url: str = ""


class OcrSaveDraftRequest(BaseModel):
    markdown: str


class OcrSaveDraftOut(BaseModel):
    session_id: str
    saved_bytes: int
    markdown_download_url: str = ""
    json_download_url: str = ""


class OcrCommitImportRequest(BaseModel):
    markdown: str
    validation_profile_code: str = Field(default="cv_7991_thpt", max_length=64)
    filename: str | None = Field(default=None, max_length=255)
    source_label: str | None = Field(default=None, max_length=255)


class OcrCommitImportOut(BaseModel):
    import_job_id: uuid.UUID
    job_record_id: uuid.UUID
    total_items: int
    clean_items: int
    warning_items: int
    unique_images: int

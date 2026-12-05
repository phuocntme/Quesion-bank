"""Vector figure schemas (variation_table, function_plot_2d, TikZ, SVG)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class VariationPoint(BaseModel):
    x: str
    deriv_mark: Literal["", "0", "d"] = ""
    y_pos: Literal["top", "mid", "bot", "d_both"] = "mid"
    y_text: str = ""
    y_left: str | None = None
    y_left_pos: Literal["top", "bot"] | None = None
    y_right: str | None = None
    y_right_pos: Literal["top", "bot"] | None = None


class VariationTableSpec(BaseModel):
    x_label: str = "x"
    deriv_label: str = "f'(x)"
    func_label: str = "f(x)"
    show_deriv_row: bool = True
    points: list[VariationPoint] = Field(min_length=2)
    interval_signs: list[Literal["+", "-", "", "h"]]
    interval_arrows: list[Literal["up", "down", "flat", "none"]] | None = None
    width_px: int = Field(default=640, ge=200, le=2000)
    title: str | None = None

    @model_validator(mode="after")
    def validate_lengths(self) -> VariationTableSpec:
        expected = len(self.points) - 1
        if len(self.interval_signs) != expected:
            raise ValueError(f"interval_signs phải có đúng {expected} phần tử (len(points) - 1).")
        if self.interval_arrows is not None and len(self.interval_arrows) != expected:
            raise ValueError(f"interval_arrows phải có đúng {expected} phần tử (len(points) - 1).")
        return self


class PlotCurve(BaseModel):
    expr: str = Field(min_length=1)
    color: str = "#1D4ED8"
    label: str | None = None
    label_x: float | None = None
    domain_min: float | None = None
    domain_max: float | None = None
    dashed: bool = False
    stroke_width: float = Field(default=2.0, gt=0, le=10)

    @model_validator(mode="after")
    def validate_domain(self) -> PlotCurve:
        if (
            self.domain_min is not None
            and self.domain_max is not None
            and self.domain_min >= self.domain_max
        ):
            raise ValueError("domain_min phải nhỏ hơn domain_max.")
        return self


class PlotAsymptote(BaseModel):
    kind: Literal["vertical", "horizontal", "oblique"]
    value: float | None = None
    slope: float | None = None
    intercept: float | None = None
    label: str | None = None
    color: str = "#DC2626"


class PlotPoint(BaseModel):
    x: float
    y: float
    label: str | None = None
    x_tick_label: str | None = None
    y_tick_label: str | None = None
    project_axes: bool = False
    filled: bool = True
    color: str = "#111827"


class PlotHorizontalLine(BaseModel):
    y: float
    label: str | None = None
    color: str = "#059669"
    dashed: bool = True


class FunctionPlot2DSpec(BaseModel):
    x_min: float = -5
    x_max: float = 5
    y_min: float = -5
    y_max: float = 5
    x_step: float = 1
    y_step: float = 1
    x_label: str = "x"
    y_label: str = "y"
    show_grid: bool = True
    show_ticks: bool = True
    curves: list[PlotCurve]
    asymptotes: list[PlotAsymptote] = Field(default_factory=list)
    points: list[PlotPoint] = Field(default_factory=list)
    horizontal_lines: list[PlotHorizontalLine] = Field(default_factory=list)
    width_px: int = Field(default=460, ge=200, le=2000)
    height_px: int = Field(default=360, ge=160, le=2000)

    @model_validator(mode="after")
    def validate_bounds(self) -> FunctionPlot2DSpec:
        if self.x_min >= self.x_max:
            raise ValueError("x_min phải nhỏ hơn x_max.")
        if self.y_min >= self.y_max:
            raise ValueError("y_min phải nhỏ hơn y_max.")
        if self.x_step <= 0:
            raise ValueError("x_step phải lớn hơn 0.")
        if self.y_step <= 0:
            raise ValueError("y_step phải lớn hơn 0.")
        return self


class VectorAssetCreate(BaseModel):
    kind: Literal["variation_table", "function_plot_2d", "tikz", "svg"]
    spec_json: dict[str, Any] | None = None
    source_code: str | None = None
    width_cm: float | None = Field(default=None, gt=0, le=30)
    caption: str | None = None


class VectorAssetUpdate(BaseModel):
    spec_json: dict[str, Any] | None = None
    source_code: str | None = None
    width_cm: float | None = Field(default=None, gt=0, le=30)
    caption: str | None = None


class VectorAssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    spec_json: dict[str, Any] | None
    source_code: str | None
    file_path: str | None
    rendered_svg_path: str | None
    url: str | None = None
    rendered_svg_url: str | None = None
    sha256: str | None
    mime_type: str | None
    byte_size: int | None
    width_px: int | None
    height_px: int | None
    width_cm: float | None
    caption: str | None
    created_at: datetime
    updated_at: datetime


class TikzPreviewRequest(BaseModel):
    source_code: str = Field(min_length=1)
    font_family: str = "tex_gyre_termes"


class TikzPreviewResponse(BaseModel):
    success: bool
    svg_url: str | None = None
    svg_content: str | None = None
    asset_id: uuid.UUID | None = None
    log_text: str = ""
    error_message: str | None = None


class TikzTemplateOut(BaseModel):
    code: str
    name: str
    description: str
    source_code: str

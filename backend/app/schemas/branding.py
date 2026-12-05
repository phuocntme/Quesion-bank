"""BrandingProfile schemas with #RRGGBB hex color and font_family validation."""

from __future__ import annotations

import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.export.font_map import validate_font_key

_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _validate_hex_color(value: str) -> str:
    cleaned = value.strip()
    if not _HEX_COLOR_RE.fullmatch(cleaned):
        raise ValueError("Màu hex phải theo định dạng #RRGGBB (ví dụ #1E3A8A).")
    return cleaned.upper()


class BrandingProfileCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    is_default: bool = False
    org_name: str | None = Field(default=None, max_length=255)
    author_name: str | None = Field(default=None, max_length=255)
    contact_info: str | None = Field(default=None, max_length=255)
    website: str | None = Field(default=None, max_length=255)
    font_family: str = "tex_gyre_termes"
    primary_color_hex: str = "#1E3A8A"
    accent_color_hex: str = "#C62828"
    logo_asset_id: uuid.UUID | None = None
    watermark_text: str | None = Field(default=None, max_length=255)
    watermark_logo_asset_id: uuid.UUID | None = None
    watermark_opacity: float = Field(default=0.06, ge=0.0, le=1.0)
    header_template: str | None = None
    footer_template: str | None = None

    @field_validator("font_family")
    @classmethod
    def check_font(cls, value: str) -> str:
        return validate_font_key(value)

    @field_validator("primary_color_hex", "accent_color_hex")
    @classmethod
    def check_hex_color(cls, value: str) -> str:
        return _validate_hex_color(value)


class BrandingProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    is_default: bool | None = None
    org_name: str | None = Field(default=None, max_length=255)
    author_name: str | None = Field(default=None, max_length=255)
    contact_info: str | None = Field(default=None, max_length=255)
    website: str | None = Field(default=None, max_length=255)
    font_family: str | None = None
    primary_color_hex: str | None = None
    accent_color_hex: str | None = None
    logo_asset_id: uuid.UUID | None = None
    watermark_text: str | None = Field(default=None, max_length=255)
    watermark_logo_asset_id: uuid.UUID | None = None
    watermark_opacity: float | None = Field(default=None, ge=0.0, le=1.0)
    header_template: str | None = None
    footer_template: str | None = None

    @field_validator("font_family")
    @classmethod
    def check_font(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_font_key(value)

    @field_validator("primary_color_hex", "accent_color_hex")
    @classmethod
    def check_hex_color(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_hex_color(value)


class BrandingProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    is_default: bool
    org_name: str | None
    author_name: str | None
    contact_info: str | None
    website: str | None
    font_family: str
    primary_color_hex: str
    accent_color_hex: str
    logo_asset_id: uuid.UUID | None
    watermark_text: str | None
    watermark_logo_asset_id: uuid.UUID | None
    watermark_opacity: float
    header_template: str | None
    footer_template: str | None
    owner_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

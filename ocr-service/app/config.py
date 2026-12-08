"""Configuration settings for the lightweight CPU OCR + Cropper service."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class OcrSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="OCR_",
        env_file=".env",
        extra="ignore",
    )

    cpu_threads: int = 2
    display_dpi: int = 150
    crop_dpi: int = 300
    max_pages: int = 120
    max_upload_mb: int = 50
    max_image_edge_px: int = 2600
    runs_dir: str = "/app/runs"
    models_dir: str = "/root/.cache/ocr_models"
    ai_assist_provider: str = "disabled"


@lru_cache(maxsize=1)
def get_settings() -> OcrSettings:
    return OcrSettings()

"""Application configuration settings."""

from __future__ import annotations

import logging
import uuid
from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

DEFAULT_DEV_SECRET = "dev-secret-change-in-production"
DEFAULT_OWNER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Question Bank API"
    database_url: str = "postgresql+asyncpg://qbank:qbank_dev_pass@localhost:5432/qbank"
    redis_url: str = "redis://localhost:6379/0"
    task_execution_mode: Literal["arq", "inline"] = "arq"

    storage_backend: str = "local"
    media_root: str = "/data/media"
    media_serve_mode: Literal["x_accel", "direct"] = "x_accel"
    tex_temp_dir: str = "/tmp/qbank-work"

    app_access_key: str = ""
    app_secret_key: str = DEFAULT_DEV_SECRET
    cookie_secure: bool = False

    xelatex_bin: str = "xelatex"
    dvisvgm_bin: str = "dvisvgm"
    pandoc_bin: str = "pandoc"
    rsvg_convert_bin: str = "rsvg-convert"

    tex_execution_mode: Literal["local", "docker_exec"] = "local"
    tex_docker_container: str = "qbank-dev-tex"
    tex_tikz_timeout_sec: int = 30
    tex_pdf_timeout_sec: int = 120

    ocr_service_url: str = "http://127.0.0.1:8090"
    ocr_timeout_sec: int = 180
    sympy_sandbox_timeout_sec: int = 3
    ai_request_timeout_sec: int = 60

    @model_validator(mode="after")
    def validate_security_settings(self) -> Settings:
        if self.app_access_key and not self.app_secret_key.strip():
            raise ValueError("APP_SECRET_KEY must not be empty when APP_ACCESS_KEY is configured.")
        if self.app_access_key and self.app_secret_key == DEFAULT_DEV_SECRET:
            logger.warning(
                "APP_ACCESS_KEY is enabled while APP_SECRET_KEY is still using the default "
                "development secret; configure a strong random APP_SECRET_KEY in production."
            )
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()

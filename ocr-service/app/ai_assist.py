"""Pluggable AI Assist interface for future integration (Gemini/OpenAI/Mistral)."""

from __future__ import annotations

from typing import Protocol

from PIL import Image


class AiAssistProvider(Protocol):
    """Contract for optional AI-assisted OCR on a full page or cropped region."""

    @property
    def is_enabled(self) -> bool: ...

    @property
    def provider_name(self) -> str: ...

    def assist_page(self, image: Image.Image, prompt_hint: str | None = None) -> str: ...

    def assist_region(self, image: Image.Image, prompt_hint: str | None = None) -> str: ...


class DisabledAiAssistProvider:
    """Default no-op AI provider until user configures cloud/BYOK credentials."""

    @property
    def is_enabled(self) -> bool:
        return False

    @property
    def provider_name(self) -> str:
        return "disabled"

    def assist_page(self, image: Image.Image, prompt_hint: str | None = None) -> str:
        raise NotImplementedError(
            "AI Assist chưa được cấu hình. Sau này chỉ cần gắn provider (Gemini/OpenAI/Mistral) vào app/ai_assist.py."
        )

    def assist_region(self, image: Image.Image, prompt_hint: str | None = None) -> str:
        raise NotImplementedError(
            "AI Assist chưa được cấu hình. Sau này chỉ cần gắn provider (Gemini/OpenAI/Mistral) vào app/ai_assist.py."
        )


def build_ai_assist_provider(provider_name: str) -> AiAssistProvider:
    """Factory hook returning the active AI assist implementation."""
    _ = provider_name
    return DisabledAiAssistProvider()

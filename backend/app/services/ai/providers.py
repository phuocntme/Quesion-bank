"""Multi-provider BYOK LLM adapter (Gemini, OpenAI, Anthropic, Ollama/OpenAI-compatible)."""

from __future__ import annotations

import json
import re
from typing import Any, Protocol

import httpx

from app.core.exceptions import AppError, BadRequestError

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


def parse_json_object(raw_text: str) -> dict[str, Any]:
    """Parse a structured JSON object from LLM text output safely."""
    s = (raw_text or "").strip()
    m = _JSON_FENCE_RE.search(s)
    if m:
        s = m.group(1).strip()
    if not s.startswith("{"):
        start = s.find("{")
        end = s.rfind("}")
        if start != -1 and end > start:
            s = s[start : end + 1]
    try:
        parsed = json.loads(s)
    except json.JSONDecodeError as exc:
        raise AppError(f"AI trả về JSON không hợp lệ: {exc.msg}", status_code=502) from exc
    if not isinstance(parsed, dict):
        raise AppError("AI phải trả về JSON object.", status_code=502)
    return parsed


class LLMProvider(Protocol):
    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Request structured JSON output from the configured LLM."""

    async def embed_text(self, text: str) -> list[float] | None:
        """Compute embedding vector when embedding_model is configured."""


class GeminiProvider:
    def __init__(
        self,
        *,
        api_key: str,
        model_name: str,
        embedding_model: str | None = None,
        base_url: str | None = None,
        timeout_sec: int = 60,
    ) -> None:
        self.api_key = api_key
        self.model_name = model_name
        self.embedding_model = embedding_model
        self.base_url = (base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        self.timeout_sec = float(timeout_sec)

    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        url = f"{self.base_url}/models/{self.model_name}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_sec) as client:
                resp = await client.post(url, params={"key": self.api_key}, json=payload)
        except httpx.HTTPError as exc:
            raise AppError(f"Lỗi kết nối Gemini API: {exc}", status_code=502) from exc
        if resp.status_code >= 400:
            raise AppError(
                f"Gemini API lỗi HTTP {resp.status_code}: {resp.text[:250]}", status_code=502
            )
        data = resp.json()
        text = (
            data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
        )
        return parse_json_object(text)

    async def embed_text(self, text: str) -> list[float] | None:
        if not self.embedding_model:
            return None
        url = f"{self.base_url}/models/{self.embedding_model}:embedContent"
        payload = {"content": {"parts": [{"text": text}]}}
        try:
            async with httpx.AsyncClient(timeout=self.timeout_sec) as client:
                resp = await client.post(url, params={"key": self.api_key}, json=payload)
        except httpx.HTTPError:
            return None
        if resp.status_code >= 400:
            return None
        vals = resp.json().get("embedding", {}).get("values")
        return [float(x) for x in vals] if isinstance(vals, list) else None


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        api_key: str | None,
        model_name: str,
        embedding_model: str | None = None,
        base_url: str | None = None,
        timeout_sec: int = 60,
    ) -> None:
        self.api_key = api_key or ""
        self.model_name = model_name
        self.embedding_model = embedding_model
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.timeout_sec = float(timeout_sec)

    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_sec) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions", headers=headers, json=payload
                )
        except httpx.HTTPError as exc:
            raise AppError(f"Lỗi kết nối OpenAI-compatible API: {exc}", status_code=502) from exc
        if resp.status_code >= 400:
            raise AppError(
                f"AI API lỗi HTTP {resp.status_code}: {resp.text[:250]}", status_code=502
            )
        text = resp.json()["choices"][0]["message"]["content"]
        return parse_json_object(text)

    async def embed_text(self, text: str) -> list[float] | None:
        if not self.embedding_model:
            return None
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout_sec) as client:
                resp = await client.post(
                    f"{self.base_url}/embeddings",
                    headers=headers,
                    json={"model": self.embedding_model, "input": text},
                )
        except httpx.HTTPError:
            return None
        if resp.status_code >= 400:
            return None
        vec = resp.json().get("data", [{}])[0].get("embedding")
        return [float(x) for x in vec] if isinstance(vec, list) else None


class AnthropicProvider:
    def __init__(
        self,
        *,
        api_key: str,
        model_name: str,
        base_url: str | None = None,
        timeout_sec: int = 60,
    ) -> None:
        self.api_key = api_key
        self.model_name = model_name
        self.base_url = (base_url or "https://api.anthropic.com/v1").rstrip("/")
        self.timeout_sec = float(timeout_sec)

    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": self.model_name,
            "max_tokens": 2048,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_sec) as client:
                resp = await client.post(f"{self.base_url}/messages", headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise AppError(f"Lỗi kết nối Claude API: {exc}", status_code=502) from exc
        if resp.status_code >= 400:
            raise AppError(
                f"Claude API lỗi HTTP {resp.status_code}: {resp.text[:250]}", status_code=502
            )
        parts = resp.json().get("content", [])
        text = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
        return parse_json_object(text)

    async def embed_text(self, text: str) -> list[float] | None:
        return None


def build_llm_provider(
    *,
    provider: str,
    api_key: str | None,
    model_name: str,
    embedding_model: str | None = None,
    base_url: str | None = None,
    timeout_sec: int = 60,
) -> LLMProvider:
    """Construct concrete BYOK LLMProvider adapter."""
    if provider == "gemini":
        if not api_key:
            raise BadRequestError("Gemini yêu cầu API key.")
        return GeminiProvider(
            api_key=api_key,
            model_name=model_name,
            embedding_model=embedding_model,
            base_url=base_url,
            timeout_sec=timeout_sec,
        )
    if provider == "anthropic":
        if not api_key:
            raise BadRequestError("Claude API yêu cầu API key.")
        return AnthropicProvider(
            api_key=api_key,
            model_name=model_name,
            base_url=base_url,
            timeout_sec=timeout_sec,
        )
    if provider in ("openai", "openai_compatible"):
        if provider == "openai" and not api_key:
            raise BadRequestError("OpenAI yêu cầu API key.")
        return OpenAICompatibleProvider(
            api_key=api_key,
            model_name=model_name,
            embedding_model=embedding_model,
            base_url=base_url,
            timeout_sec=timeout_sec,
        )
    raise BadRequestError(f"Nhà cung cấp AI '{provider}' không được hỗ trợ.")

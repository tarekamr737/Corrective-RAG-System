"""Minimal OpenRouter client using documented Chat Completions and Embeddings endpoints."""

from __future__ import annotations

import time
from collections.abc import Sequence
from typing import Any

import requests

from .config import OpenRouterSettings
from .logging_utils import get_logger


logger = get_logger(__name__)


class OpenRouterError(RuntimeError):
    """User-safe API failure. API keys and raw response bodies are never included."""


class OpenRouterClient:
    base_url = "https://openrouter.ai/api/v1"

    def __init__(self, settings: OpenRouterSettings, timeout_seconds: int = 90):
        self.settings = settings
        self.timeout_seconds = timeout_seconds
        self.session = requests.Session()

    @property
    def configured(self) -> bool:
        return self.settings.configured

    def _headers(self) -> dict[str, str]:
        if not self.configured:
            raise OpenRouterError("OpenRouter is not configured. Add OPENROUTER_API_KEY to .env, then restart the app.")
        headers = {
            "Authorization": f"Bearer {self.settings.api_key}",
            "Content-Type": "application/json",
        }
        if self.settings.site_url:
            headers["HTTP-Referer"] = self.settings.site_url
        if self.settings.app_name:
            headers["X-Title"] = self.settings.app_name
        return headers

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                response = self.session.post(
                    f"{self.base_url}{path}",
                    headers=self._headers(),
                    json=payload,
                    timeout=(10, self.timeout_seconds),
                )
                if response.status_code in {429, 500, 502, 503, 529} and attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                if not response.ok:
                    logger.warning("OpenRouter request failed with status %s on %s", response.status_code, path)
                    if response.status_code == 401:
                        raise OpenRouterError("OpenRouter rejected the API key. Check OPENROUTER_API_KEY and restart the app.")
                    if response.status_code == 429:
                        raise OpenRouterError("OpenRouter is rate-limiting requests. Wait a moment, then try again.")
                    if response.status_code == 402:
                        raise OpenRouterError("OpenRouter could not process this request because the account has no available credit.")
                    raise OpenRouterError(f"OpenRouter could not complete the request (HTTP {response.status_code}). Try again shortly.")
                payload_data = response.json()
                if not isinstance(payload_data, dict):
                    raise OpenRouterError("OpenRouter returned an unexpected response. Try again shortly.")
                provider_error = payload_data.get("error")
                if provider_error:
                    error_code = provider_error.get("code") if isinstance(provider_error, dict) else None
                    logger.warning("OpenRouter returned provider error %s on %s", error_code or "unknown", path)
                    detail = f" (provider error {error_code})" if error_code is not None else ""
                    raise OpenRouterError(f"OpenRouter could not complete the request{detail}. Check the selected model parameters and try again.")
                return payload_data
            except OpenRouterError:
                raise
            except (requests.RequestException, ValueError) as exc:
                last_error = exc
                logger.warning("OpenRouter request attempt %s failed on %s: %s", attempt + 1, path, type(exc).__name__)
                if attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
        raise OpenRouterError("We could not reach OpenRouter. Check your connection and try again.") from last_error

    def embed_texts(self, texts: Sequence[str], input_type: str) -> list[list[float]]:
        if not texts:
            return []
        provider_input_type = input_type
        nvidia_model = self.settings.embedding_model.casefold()
        if nvidia_model.startswith(("nvidia/nemotron-3-embed-", "nvidia/llama-nemotron-embed-vl-")):
            provider_input_type = {
                "search_document": "passage",
                "search_query": "query",
            }.get(input_type, input_type)
        vectors: list[list[float]] = []
        for offset in range(0, len(texts), 32):
            batch = list(texts[offset : offset + 32])
            response = self._post(
                "/embeddings",
                {
                    "model": self.settings.embedding_model,
                    "input": batch,
                    "input_type": provider_input_type,
                    "encoding_format": "float",
                },
            )
            data = response.get("data")
            if not isinstance(data, list) or len(data) != len(batch):
                raise OpenRouterError("OpenRouter returned incomplete embeddings. Try indexing the document again.")
            ordered = sorted(data, key=lambda item: item.get("index", 0))
            try:
                vectors.extend([[float(value) for value in item["embedding"]] for item in ordered])
            except (KeyError, TypeError, ValueError) as exc:
                raise OpenRouterError("OpenRouter returned an invalid embedding. Try again shortly.") from exc
        return vectors

    def chat(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.0,
        max_tokens: int = 1_200,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        payload: dict[str, Any] = {
            "model": self.settings.chat_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format is not None:
            payload["response_format"] = response_format
        response = self._post("/chat/completions", payload)
        try:
            content = response["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise OpenRouterError("OpenRouter returned no answer text. Try again shortly.") from exc
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        if not isinstance(content, str) or not content.strip():
            raise OpenRouterError("OpenRouter returned no answer text. Try again shortly.")
        return content.strip()

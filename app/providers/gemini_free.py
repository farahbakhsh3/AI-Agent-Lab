from typing import Any

import httpx

from app.providers.base import CloudProviderError


class GeminiFreeProvider:
    """Google Gemini API adapter restricted to a free-tier text model allowlist.

    This adapter uses one request only. It never retries or switches providers.
    """

    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
    ALLOWED_MODELS = frozenset({"gemini-3.8-flash", "gemini-3.1-flash-lite"})

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float = 60.0,
        client: httpx.Client | None = None,
        allowed_models: list[str] | None = None,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.model = (model or "").strip()
        self.timeout_seconds = timeout_seconds
        self.client = client
        self.allowed_models = frozenset(allowed_models if allowed_models is not None else self.ALLOWED_MODELS)

    @classmethod
    def available_models(cls) -> list[str]:
        return sorted(cls.ALLOWED_MODELS)

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate(self, prompt: str, model: str | None = None) -> dict[str, Any]:
        if not self.api_key:
            raise CloudProviderError("Gemini API key is not configured.", 503)
        selected_model = (model or "").strip()
        if not selected_model:
            raise CloudProviderError("Select a model before sending the request.", 400)
        if selected_model not in self.allowed_models:
            raise CloudProviderError("The selected model is not in the Gemini free-model allowlist.", 400)
        if not prompt or not prompt.strip():
            raise CloudProviderError("Prompt cannot be empty.", 400)
        if len(prompt) > 100_000:
            raise CloudProviderError("Prompt exceeds the 100000-character limit.", 413)

        url = f"{self.BASE_URL}/{selected_model}:generateContent"
        headers = {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": 4096, "temperature": 0.2},
        }

        try:
            if self.client is not None:
                response = self.client.post(url, headers=headers, json=payload, timeout=self.timeout_seconds)
            else:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    response = client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise CloudProviderError("Gemini request timed out. No automatic retry was attempted.", 504) from exc
        except httpx.RequestError as exc:
            raise CloudProviderError("Could not connect to Gemini.", 502) from exc

        if response.status_code == 429:
            raise CloudProviderError(
                "Gemini free-tier quota/rate limit reached. No retry or provider fallback was attempted.", 429
            )
        if response.status_code in (401, 403):
            raise CloudProviderError("Gemini rejected the API key or access to the selected model.", 502)
        if response.status_code >= 500:
            raise CloudProviderError("Gemini is temporarily unavailable.", 502)
        if response.is_error:
            raise CloudProviderError(f"Gemini rejected the request (HTTP {response.status_code}).", 502)

        try:
            data = response.json()
            content = "".join(part["text"] for part in data["candidates"][0]["content"]["parts"] if "text" in part)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise CloudProviderError("Gemini returned an unexpected response format.", 502) from exc
        if not content.strip():
            raise CloudProviderError("Gemini returned an empty response.", 502)

        return {
            "provider": "gemini",
            "model": selected_model,
            "response": content,
            "usage": data.get("usageMetadata"),
        }

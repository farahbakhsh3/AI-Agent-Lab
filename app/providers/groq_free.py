from typing import Any

import httpx


from app.providers.base import CloudProviderError


class GroqFreeProvider:
    """Groq adapter restricted to the documented free-plan text model IDs.

    No retries, provider switching, or paid fallback are performed.
    """

    BASE_URL = "https://api.groq.com/openai/v1/chat/completions"
    ALLOWED_MODELS = frozenset({
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
        "openai/gpt-oss-safeguard-20b",
        "qwen/qwen3.8-27b",
    })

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
            raise CloudProviderError("Groq API key is not configured in config/secrets.json.", 503)

        selected_model = (model or "").strip()
        if not selected_model:
            raise CloudProviderError("Select a model before sending the request.", 400)
        if selected_model not in self.allowed_models:
            raise CloudProviderError("The selected model is not in the free-model allowlist.", 400)
        if not prompt or not prompt.strip():
            raise CloudProviderError("Prompt cannot be empty.", 400)
        if len(prompt) > 100_000:
            raise CloudProviderError("Prompt exceeds the 100000-character limit.", 413)

        payload = {
            "model": selected_model,
            "messages": [{"role": "user", "content": prompt}],
            "max_completion_tokens": 4096,
            "temperature": 0.2,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        try:
            if self.client is not None:
                response = self.client.post(
                    self.BASE_URL,
                    headers=headers,
                    json=payload,
                    timeout=self.timeout_seconds,
                )
            else:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    response = client.post(self.BASE_URL, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise CloudProviderError("Groq request timed out. No automatic retry was attempted.", 504) from exc
        except httpx.RequestError as exc:
            raise CloudProviderError("Could not connect to Groq.", 502) from exc

        if response.status_code == 429:
            raise CloudProviderError(
                "Groq rate/quota limit reached. Wait for the provider reset; no fallback or retry was attempted.",
                429,
            )
        if response.status_code in (401, 403):
            raise CloudProviderError("Groq rejected the API key or access to the selected model.", 502)
        if response.status_code >= 500:
            raise CloudProviderError("Groq is temporarily unavailable.", 502)
        if response.is_error:
            raise CloudProviderError(f"Groq rejected the request (HTTP {response.status_code}).", 502)

        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise CloudProviderError("Groq returned an unexpected response format.", 502) from exc

        if not isinstance(content, str) or not content.strip():
            raise CloudProviderError("Groq returned an empty response.", 502)

        return {
            "provider": "groq",
            "model": data.get("model", selected_model),
            "response": content,
            "usage": data.get("usage"),
        }

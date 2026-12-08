from ipaddress import ip_address
from typing import Any
from urllib.parse import urlparse

import httpx

from app.providers.base import CloudProviderError


class OpenAICompatibleProvider:
    """Generic OpenAI Chat Completions-compatible provider.

    Custom endpoints must use HTTPS and a public DNS hostname. This is a
    configuration-driven adapter; it does not retry or switch providers.
    """

    def __init__(
        self,
        *,
        provider_name: str,
        base_url: str,
        api_key: str,
        model: str,
        allowed_models: list[str],
        timeout_seconds: float = 60.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.provider_name = provider_name
        self.base_url = self._validate_base_url(base_url)
        self.api_key = (api_key or "").strip()
        self.model = model.strip()
        self.allowed_models = frozenset(item.strip() for item in allowed_models if isinstance(item, str) and item.strip())
        self.timeout_seconds = timeout_seconds
        self.client = client
        if not self.allowed_models:
            raise ValueError("At least one allowed model is required.")
        if self.model not in self.allowed_models:
            raise ValueError("The default model must be in the provider model allowlist.")

    @staticmethod
    def _validate_base_url(value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Provider base_url must be a non-empty URL.")
        parsed = urlparse(value.strip())
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("Custom provider URLs must use HTTPS and include a hostname.")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Provider base_url cannot contain credentials, query, or fragment.")
        if parsed.port not in (None, 443):
            raise ValueError("Custom provider URLs must use the default HTTPS port.")
        hostname = parsed.hostname.rstrip(".").lower()
        if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(".local"):
            raise ValueError("Local provider endpoints are not allowed.")
        try:
            address = ip_address(hostname)
        except ValueError:
            address = None
        if address is not None and (not address.is_global):
            raise ValueError("Private and non-public IP addresses are not allowed.")
        return value.strip().rstrip("/")

    @classmethod
    def available_models_for(cls, models: list[str]) -> list[str]:
        return sorted(set(models))

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate(self, prompt: str, model: str | None = None) -> dict[str, Any]:
        if not self.api_key:
            raise CloudProviderError(f"{self.provider_name} API key is not configured.", 503)
        selected_model = (model or self.model).strip()
        if selected_model not in self.allowed_models:
            raise CloudProviderError("The selected model is not in this provider's model allowlist.", 400)
        if not prompt or not prompt.strip():
            raise CloudProviderError("Prompt cannot be empty.", 400)
        if len(prompt) > 100_000:
            raise CloudProviderError("Prompt exceeds the 100000-character limit.", 413)

        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {
            "model": selected_model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 4096,
            "temperature": 0.2,
        }
        try:
            if self.client is not None:
                response = self.client.post(url, headers=headers, json=payload, timeout=self.timeout_seconds)
            else:
                with httpx.Client(timeout=self.timeout_seconds, follow_redirects=False) as client:
                    response = client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise CloudProviderError(f"{self.provider_name} request timed out; no retry was attempted.", 504) from exc
        except httpx.RequestError as exc:
            raise CloudProviderError(f"Could not connect to {self.provider_name}.", 502) from exc

        if response.status_code == 429:
            raise CloudProviderError(f"{self.provider_name} quota/rate limit reached; no retry or fallback was attempted.", 429)
        if response.status_code in (401, 403):
            raise CloudProviderError(f"{self.provider_name} rejected the API key or model access.", 502)
        if response.status_code >= 500:
            raise CloudProviderError(f"{self.provider_name} is temporarily unavailable.", 502)
        if response.is_error:
            raise CloudProviderError(f"{self.provider_name} rejected the request (HTTP {response.status_code}).", 502)
        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise CloudProviderError(f"{self.provider_name} returned an unexpected response format.", 502) from exc
        if not isinstance(content, str) or not content.strip():
            raise CloudProviderError(f"{self.provider_name} returned an empty response.", 502)
        return {"provider": self.provider_name, "model": data.get("model", selected_model),
                "response": content, "usage": data.get("usage")}

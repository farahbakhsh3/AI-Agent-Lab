from typing import Any

from app.config.provider_config import load_provider_secrets, load_provider_settings
from app.providers.gemini_free import GeminiFreeProvider
from app.providers.groq_free import GroqFreeProvider
from app.providers.openai_compatible import OpenAICompatibleProvider


class ProviderRegistryError(RuntimeError):
    """Raised when a provider definition cannot be registered safely."""


class ProviderRegistry:
    """Build provider adapters from configuration without coupling agents to vendors."""

    def __init__(self, settings: dict[str, Any] | None = None, secrets: dict[str, Any] | None = None) -> None:
        self.settings = settings if settings is not None else load_provider_settings()
        self.secrets = secrets if secrets is not None else load_provider_secrets()
        self.providers = self.settings.get("providers", {})
        self.secret_providers = self.secrets.get("providers", {})
        if not isinstance(self.providers, dict) or not isinstance(self.secret_providers, dict):
            raise ProviderRegistryError("Provider settings and secrets must contain object-valued providers sections.")

    def names(self) -> list[str]:
        return sorted(self.providers)

    def get(self, name: str):
        definition = self.providers.get(name)
        secret = self.secret_providers.get(name, {})
        if not isinstance(definition, dict) or not isinstance(secret, dict):
            raise ProviderRegistryError(f"Invalid provider definition: {name}")
        enabled = definition.get("enabled", False)
        protocol = definition.get("protocol", "openai_chat_completions" if name == "groq" else "gemini_native" if name == "gemini" else "")
        model = definition.get("model", "")
        timeout = definition.get("timeout_seconds", 60)
        api_key = secret.get("api_key", "")
        if not isinstance(enabled, bool) or not isinstance(model, str) or not isinstance(api_key, str):
            raise ProviderRegistryError(f"Invalid provider fields: {name}")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 0 < timeout <= 300:
            raise ProviderRegistryError(f"Invalid timeout for provider: {name}")
        if protocol == "groq_native":
            raise ProviderRegistryError("Unsupported protocol identifier.")
        if name == "groq" and protocol == "openai_chat_completions":
            adapter = GroqFreeProvider(api_key=api_key, model=model or "openai/gpt-oss-20b", timeout_seconds=timeout)
            available = adapter.available_models()
            configured_models = definition.get("models")
            models = [item for item in available if item in configured_models] if isinstance(configured_models, list) and configured_models else available
            if model and model not in models:
                raise ProviderRegistryError(f"Default model is not enabled for provider: {name}")
        elif name == "gemini" and protocol == "gemini_native":
            adapter = GeminiFreeProvider(api_key=api_key, model=model or "gemini-3.8-flash", timeout_seconds=timeout)
            available = adapter.available_models()
            configured_models = definition.get("models")
            models = [item for item in available if item in configured_models] if isinstance(configured_models, list) and configured_models else available
            if model and model not in models:
                raise ProviderRegistryError(f"Default model is not enabled for provider: {name}")
        elif protocol == "openai_chat_completions":
            base_url = definition.get("base_url", "")
            models = definition.get("models", [])
            if not isinstance(models, list) or not all(isinstance(item, str) for item in models):
                raise ProviderRegistryError(f"Provider models must be a list of strings: {name}")
            try:
                adapter = OpenAICompatibleProvider(
                    provider_name=name, base_url=base_url, api_key=api_key,
                    model=model, allowed_models=models, timeout_seconds=timeout,
                )
            except ValueError as exc:
                raise ProviderRegistryError(f"Invalid provider definition for {name}: {exc}") from exc
            models = adapter.available_models_for(models)
        else:
            raise ProviderRegistryError(f"Unsupported provider protocol for {name}: {protocol}")
        return {
            "provider": name, "display_name": definition.get("display_name", name), "enabled": enabled, "configured": enabled and adapter.is_configured(),
            "protocol": protocol, "models": models, "default_model": adapter.model,
            "adapter": adapter,
        }

    def catalog(self) -> dict[str, Any]:
        items = []
        for name in self.names():
            item = self.get(name)
            items.append({key: value for key, value in item.items() if key != "adapter"})
        default = self.settings.get("default_provider", "")
        if default not in self.providers:
            default = ""
        return {"default_provider": default, "automatic_fallback": False, "providers": items}

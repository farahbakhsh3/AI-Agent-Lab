import json
from pathlib import Path
from typing import Any

from app.core.config import BASE_DIR


CONFIG_DIR = BASE_DIR / "config"
PROVIDERS_FILE = CONFIG_DIR / "providers.json"
SECRETS_FILE = CONFIG_DIR / "secrets.json"

DEFAULT_PROVIDER_CONFIG: dict[str, Any] = {
    "default_provider": "groq",
    "providers": {
        "groq": {"enabled": False, "model": "openai/gpt-oss-20b", "timeout_seconds": 60},
        "gemini": {"enabled": False, "model": "gemini-3.8-flash", "timeout_seconds": 60},
    },
}


class ProviderConfigurationError(RuntimeError):
    """Raised when provider configuration files are invalid."""


def _read_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return default.copy()
    try:
        with path.open("r", encoding="utf-8") as file:
            value = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        raise ProviderConfigurationError(f"Could not read configuration file: {path.name}") from exc
    if not isinstance(value, dict):
        raise ProviderConfigurationError(f"Configuration file must contain a JSON object: {path.name}")
    return value


def load_provider_settings() -> dict[str, Any]:
    return _read_json(PROVIDERS_FILE, DEFAULT_PROVIDER_CONFIG)


def load_provider_secrets() -> dict[str, Any]:
    return _read_json(SECRETS_FILE, {"providers": {}})


def get_provider_configuration(provider_name: str) -> dict[str, Any]:
    if provider_name not in {"groq", "gemini"}:
        raise ProviderConfigurationError("Unknown provider.")
    settings = load_provider_settings()
    secrets = load_provider_secrets()
    providers = settings.get("providers", {})
    secret_providers = secrets.get("providers", {})
    if not isinstance(providers, dict) or not isinstance(secret_providers, dict):
        raise ProviderConfigurationError("The providers sections must be JSON objects.")

    provider_settings = providers.get(provider_name, {})
    provider_secrets = secret_providers.get(provider_name, {})
    if not isinstance(provider_settings, dict) or not isinstance(provider_secrets, dict):
        raise ProviderConfigurationError(f"The {provider_name} configuration must be a JSON object.")

    api_key = provider_secrets.get("api_key", "")
    model_default = "openai/gpt-oss-20b" if provider_name == "groq" else "gemini-3.8-flash"
    model = provider_settings.get("model", model_default)
    timeout_seconds = provider_settings.get("timeout_seconds", 60)
    enabled = provider_settings.get("enabled", False)

    if not isinstance(api_key, str):
        raise ProviderConfigurationError(f"{provider_name} api_key must be a string.")
    if not isinstance(model, str) or not model.strip():
        raise ProviderConfigurationError(f"{provider_name} model must be a non-empty string.")
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
        raise ProviderConfigurationError(f"{provider_name} timeout_seconds must be a number.")
    if timeout_seconds <= 0 or timeout_seconds > 300:
        raise ProviderConfigurationError(f"{provider_name} timeout_seconds must be between 0 and 300 seconds.")
    if not isinstance(enabled, bool):
        raise ProviderConfigurationError(f"{provider_name} enabled must be a boolean.")

    return {
        "provider": provider_name,
        "enabled": enabled,
        "api_key": api_key.strip(),
        "model": model.strip(),
        "timeout_seconds": float(timeout_seconds),
    }


def get_groq_configuration() -> dict[str, Any]:
    return get_provider_configuration("groq")


def get_gemini_configuration() -> dict[str, Any]:
    return get_provider_configuration("gemini")

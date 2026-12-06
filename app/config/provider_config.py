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
        "groq": {
            "enabled": False,
            "model": "openai/gpt-oss-20b",
            "timeout_seconds": 60,
        }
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
        raise ProviderConfigurationError(
            f"Could not read configuration file: {path.name}"
        ) from exc
    if not isinstance(value, dict):
        raise ProviderConfigurationError(
            f"Configuration file must contain a JSON object: {path.name}"
        )
    return value


def load_provider_settings() -> dict[str, Any]:
    """Load non-secret provider settings from config/providers.json."""
    return _read_json(PROVIDERS_FILE, DEFAULT_PROVIDER_CONFIG)


def load_provider_secrets() -> dict[str, Any]:
    """Load local API credentials from the git-ignored config/secrets.json."""
    return _read_json(SECRETS_FILE, {"providers": {}})


def get_groq_configuration() -> dict[str, Any]:
    settings = load_provider_settings()
    secrets = load_provider_secrets()

    providers = settings.get("providers", {})
    secret_providers = secrets.get("providers", {})
    if not isinstance(providers, dict) or not isinstance(secret_providers, dict):
        raise ProviderConfigurationError("The providers sections must be JSON objects.")

    groq_settings = providers.get("groq", {})
    groq_secrets = secret_providers.get("groq", {})
    if not isinstance(groq_settings, dict) or not isinstance(groq_secrets, dict):
        raise ProviderConfigurationError("The Groq configuration must be a JSON object.")

    api_key = groq_secrets.get("api_key", "")
    model = groq_settings.get("model", "openai/gpt-oss-20b")
    timeout_seconds = groq_settings.get("timeout_seconds", 60)
    enabled = groq_settings.get("enabled", False)

    if not isinstance(api_key, str):
        raise ProviderConfigurationError("Groq api_key must be a string.")
    if not isinstance(model, str) or not model.strip():
        raise ProviderConfigurationError("Groq model must be a non-empty string.")
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
        raise ProviderConfigurationError("Groq timeout_seconds must be a number.")
    if timeout_seconds <= 0 or timeout_seconds > 300:
        raise ProviderConfigurationError("Groq timeout_seconds must be between 0 and 300 seconds.")
    if not isinstance(enabled, bool):
        raise ProviderConfigurationError("Groq enabled must be a boolean.")

    return {
        "enabled": enabled,
        "api_key": api_key.strip(),
        "model": model.strip(),
        "timeout_seconds": float(timeout_seconds),
    }

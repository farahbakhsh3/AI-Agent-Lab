import ipaddress
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from app.config.provider_config import PROVIDERS_FILE


_PROVIDER_ID = re.compile(r"^[a-z][a-z0-9_-]{1,63}$")
_ALLOWED_PROTOCOLS = {
    "openai_chat_completions",
    "gemini_native",
    "openai_responses",
    "anthropic_messages",
    "manual_cloud_bridge",
}


class ProviderConfigManagerError(ValueError):
    """Raised when a provider configuration cannot be safely changed."""


def _validate_definition(provider_id: str, definition: dict[str, Any]) -> dict[str, Any]:
    if not _PROVIDER_ID.fullmatch(provider_id):
        raise ProviderConfigManagerError("Provider ID must be 2-64 lowercase letters, digits, '_' or '-'.")
    if not isinstance(definition, dict):
        raise ProviderConfigManagerError("Provider definition must be an object.")

    display_name = definition.get("display_name", provider_id)
    enabled = definition.get("enabled", False)
    protocol = definition.get("protocol", "openai_chat_completions")
    model = definition.get("model", "")
    models = definition.get("models", [])
    timeout = definition.get("timeout_seconds", 60)
    base_url = definition.get("base_url", "")

    if not isinstance(display_name, str) or not display_name.strip() or len(display_name) > 100:
        raise ProviderConfigManagerError("display_name must contain 1-100 characters.")
    if not isinstance(enabled, bool):
        raise ProviderConfigManagerError("enabled must be a boolean.")
    if protocol not in _ALLOWED_PROTOCOLS:
        raise ProviderConfigManagerError("Unsupported provider protocol.")
    if not isinstance(model, str) or len(model) > 200:
        raise ProviderConfigManagerError("model must be a string up to 200 characters.")
    if not isinstance(models, list) or len(models) > 100:
        raise ProviderConfigManagerError("models must be a list with at most 100 entries.")
    if any(not isinstance(item, str) or not item.strip() or len(item) > 200 for item in models):
        raise ProviderConfigManagerError("Every model ID must be a non-empty string up to 200 characters.")
    if len(set(models)) != len(models):
        raise ProviderConfigManagerError("Model IDs must be unique.")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 1 <= timeout <= 300:
        raise ProviderConfigManagerError("timeout_seconds must be between 1 and 300.")
    if model and models and model not in models:
        raise ProviderConfigManagerError("The default model must be included in models.")

    if protocol == "openai_chat_completions":
        parsed = urlparse(base_url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ProviderConfigManagerError("Custom provider base_url must be HTTPS without credentials, query, or fragment.")
        if parsed.port not in (None, 443):
            raise ProviderConfigManagerError("Custom provider URLs must use the default HTTPS port.")
        host = parsed.hostname.lower().rstrip(".")
        if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
            raise ProviderConfigManagerError("Local provider endpoints are not allowed.")
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            raise ProviderConfigManagerError("Non-public IP addresses are not allowed as provider endpoints.")
    elif base_url and not isinstance(base_url, str):
        raise ProviderConfigManagerError("base_url must be a string.")

    clean = dict(definition)
    clean.update({
        "display_name": display_name.strip(),
        "enabled": enabled,
        "protocol": protocol,
        "model": model.strip(),
        "models": models,
        "timeout_seconds": float(timeout),
    })
    if base_url:
        clean["base_url"] = base_url.strip().rstrip("/")
    return clean


class ProviderConfigManager:
    """Atomic settings-file management. Secrets are deliberately out of scope."""

    def __init__(self, path: Path = PROVIDERS_FILE) -> None:
        self.path = Path(path)

    def read(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"default_provider": "groq", "providers": {}}
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ProviderConfigManagerError("Provider settings file is unreadable or invalid JSON.") from exc
        if not isinstance(value, dict) or not isinstance(value.get("providers"), dict):
            raise ProviderConfigManagerError("Provider settings must contain an object-valued providers section.")
        return value

    def write(self, settings: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(settings, ensure_ascii=False, indent=2) + "\n"
        fd, temporary = tempfile.mkstemp(prefix=".providers-", suffix=".tmp", dir=str(self.path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        except OSError as exc:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise ProviderConfigManagerError("Could not save provider settings atomically.") from exc

    def list(self) -> dict[str, Any]:
        settings = self.read()
        return {
            "default_provider": settings.get("default_provider", ""),
            "providers": [
                {"provider": key, **value}
                for key, value in sorted(settings["providers"].items())
                if isinstance(value, dict)
            ],
        }

    def create(self, provider_id: str, definition: dict[str, Any]) -> dict[str, Any]:
        settings = self.read()
        if provider_id in settings["providers"]:
            raise ProviderConfigManagerError("Provider ID already exists.")
        clean = _validate_definition(provider_id, definition)
        settings["providers"][provider_id] = clean
        self.write(settings)
        return {"provider": provider_id, **clean}

    def update(self, provider_id: str, definition: dict[str, Any]) -> dict[str, Any]:
        settings = self.read()
        if provider_id not in settings["providers"]:
            raise KeyError(provider_id)
        clean = _validate_definition(provider_id, definition)
        settings["providers"][provider_id] = clean
        self.write(settings)
        return {"provider": provider_id, **clean}

    def set_enabled(self, provider_id: str, enabled: bool) -> dict[str, Any]:
        settings = self.read()
        if provider_id not in settings["providers"]:
            raise KeyError(provider_id)
        if not isinstance(enabled, bool):
            raise ProviderConfigManagerError("enabled must be a boolean.")
        settings["providers"][provider_id]["enabled"] = enabled
        if not enabled and settings.get("default_provider") == provider_id:
            settings["default_provider"] = ""
        self.write(settings)
        return {"provider": provider_id, "enabled": enabled}

    def set_default(self, provider_id: str) -> dict[str, str]:
        settings = self.read()
        if provider_id not in settings["providers"]:
            raise KeyError(provider_id)
        if not settings["providers"][provider_id].get("enabled", False):
            raise ProviderConfigManagerError("The default provider must be enabled.")
        settings["default_provider"] = provider_id
        self.write(settings)
        return {"default_provider": provider_id}

    def delete(self, provider_id: str) -> None:
        settings = self.read()
        if provider_id not in settings["providers"]:
            raise KeyError(provider_id)
        if provider_id in {"groq", "gemini"}:
            raise ProviderConfigManagerError("Built-in providers cannot be deleted; disable them instead.")
        del settings["providers"][provider_id]
        if settings.get("default_provider") == provider_id:
            settings["default_provider"] = ""
        self.write(settings)

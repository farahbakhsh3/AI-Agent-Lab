import ipaddress
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from app.config.provider_config import PROVIDERS_FILE, SECRETS_FILE


_PROVIDER_ID = re.compile(r"^[a-z][a-z0-9_-]{1,63}$")
_ALLOWED_PROTOCOLS = {
    "openai_chat_completions",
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
    if provider_id in {"groq", "gemini"}:
        protocol = definition.get("protocol", "openai_chat_completions" if provider_id == "groq" else "gemini_native")
        if protocol not in {"openai_chat_completions", "gemini_native"}:
            raise ProviderConfigManagerError("Unsupported built-in provider protocol.")
    elif protocol not in _ALLOWED_PROTOCOLS:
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
    if provider_id not in {"groq", "gemini"} and (not models or not model or model not in models):
        raise ProviderConfigManagerError("A custom provider must have at least one enabled model and a default selected from that list.")
    if model and models and model not in models:
        raise ProviderConfigManagerError("The default model must be included in models.")

    if provider_id in {"groq", "gemini"}:
        if base_url and not isinstance(base_url, str):
            raise ProviderConfigManagerError("base_url must be a string.")
    elif protocol == "openai_chat_completions":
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

    clean = {key: value for key, value in definition.items() if key != 'api_key'}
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
    """Atomic provider settings and separate local API-key file management."""

    def __init__(self, path: Path = PROVIDERS_FILE, secrets_path: Path = SECRETS_FILE) -> None:
        self.path = Path(path)
        self.secrets_path = Path(secrets_path)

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
        secrets = self._read_secrets()
        secret_providers = secrets.get("providers", {})
        if not isinstance(secret_providers, dict):
            raise ProviderConfigManagerError("Provider secrets must contain an object-valued providers section.")
        return {
            "default_provider": settings.get("default_provider", ""),
            "providers": [
                {"provider": key, **value, "has_api_key": bool(secret_providers.get(key, {}).get("api_key")) if isinstance(secret_providers.get(key, {}), dict) else False}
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
        if definition.get("api_key"):
            self.set_api_key(provider_id, definition["api_key"])
        return {"provider": provider_id, **clean, "has_api_key": self.has_api_key(provider_id)}

    def update(self, provider_id: str, definition: dict[str, Any]) -> dict[str, Any]:
        settings = self.read()
        if provider_id not in settings["providers"]:
            raise KeyError(provider_id)
        clean = _validate_definition(provider_id, definition)
        settings["providers"][provider_id] = clean
        self.write(settings)
        if definition.get("api_key"):
            self.set_api_key(provider_id, definition["api_key"])
        return {"provider": provider_id, **clean, "has_api_key": self.has_api_key(provider_id)}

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
        secrets = self._read_secrets()
        secrets.get("providers", {}).pop(provider_id, None)
        self._write_secrets(secrets)
        if settings.get("default_provider") == provider_id:
            settings["default_provider"] = ""
        self.write(settings)
 
    def _read_secrets(self) -> dict[str, Any]:
        if not self.secrets_path.exists():
            return {"providers": {}}
        try:
            value = json.loads(self.secrets_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ProviderConfigManagerError("Provider secrets file is unreadable or invalid JSON.") from exc
        if not isinstance(value, dict) or not isinstance(value.get("providers", {}), dict):
            raise ProviderConfigManagerError("Provider secrets must contain an object-valued providers section.")
        value.setdefault("providers", {})
        return value

    def _write_secrets(self, secrets: dict[str, Any]) -> None:
        self.secrets_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(secrets, ensure_ascii=False, indent=2) + "\n"
        fd, temporary = tempfile.mkstemp(prefix=".secrets-", suffix=".tmp", dir=str(self.secrets_path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.secrets_path)
        except OSError as exc:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise ProviderConfigManagerError("Could not save provider secrets atomically.") from exc

    def has_api_key(self, provider_id: str) -> bool:
        secret = self._read_secrets()["providers"].get(provider_id, {})
        return isinstance(secret, dict) and bool(secret.get("api_key"))

    def set_api_key(self, provider_id: str, api_key: str) -> None:
        if not isinstance(api_key, str) or len(api_key) > 4096:
            raise ProviderConfigManagerError("api_key must be a string up to 4096 characters.")
        secrets = self._read_secrets()
        if api_key.strip():
            secrets["providers"][provider_id] = {"api_key": api_key.strip()}
        else:
            secrets["providers"].pop(provider_id, None)
        self._write_secrets(secrets)

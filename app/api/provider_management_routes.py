from typing import Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.providers.config_manager import ProviderConfigManager, ProviderConfigManagerError
from app.providers.model_discovery import ModelDiscoveryError, discover_openai_compatible_models

router = APIRouter(prefix="/provider-management", tags=["Provider Management"])

class ProviderDefinitionRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=100)
    enabled: bool = False
    protocol: str = "openai_chat_completions"
    base_url: str = ""
    models: list[str] = Field(default_factory=list)
    timeout_seconds: float = Field(default=60, ge=1, le=300)
    api_key: str = Field(default="", max_length=4096)

class ModelDiscoveryRequest(BaseModel):
    base_url: str = Field(min_length=1, max_length=500)
    api_key: str = Field(default="", max_length=4096)
    provider_id: str | None = Field(default=None, max_length=64)
    timeout_seconds: float = Field(default=15, ge=1, le=30)

class ProviderEnabledRequest(BaseModel):
    enabled: bool

def _manager() -> ProviderConfigManager:
    return ProviderConfigManager()

def _handle_error(exc: Exception) -> None:
    if isinstance(exc, KeyError):
        raise HTTPException(status_code=404, detail="Provider not found.") from exc
    if isinstance(exc, ProviderConfigManagerError):
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    raise HTTPException(status_code=500, detail="Provider configuration operation failed.") from exc

@router.get("")
def list_managed_providers() -> dict[str, Any]:
    try: return _manager().list()
    except ProviderConfigManagerError as exc: _handle_error(exc)

@router.post("/discover-models")
def discover_models(request: ModelDiscoveryRequest) -> dict[str, Any]:
    try:
        api_key = request.api_key
        if not api_key and request.provider_id:
            api_key = _manager()._read_secrets().get("providers", {}).get(request.provider_id, {}).get("api_key", "")
        models = discover_openai_compatible_models(request.base_url, api_key, request.timeout_seconds)
        return {"models": models}
    except ModelDiscoveryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("", status_code=201)
def create_provider(provider_id: str, request: ProviderDefinitionRequest) -> dict[str, Any]:
    try:
        payload = request.model_dump() if hasattr(request, "model_dump") else request.dict()
        return _manager().create(provider_id, payload)
    except (ProviderConfigManagerError, KeyError) as exc: _handle_error(exc)

@router.put("/{provider_id}")
def update_provider(provider_id: str, request: ProviderDefinitionRequest) -> dict[str, Any]:
    try:
        payload = request.model_dump() if hasattr(request, "model_dump") else request.dict()
        return _manager().update(provider_id, payload)
    except (ProviderConfigManagerError, KeyError) as exc: _handle_error(exc)

@router.patch("/{provider_id}/enabled")
def set_provider_enabled(provider_id: str, request: ProviderEnabledRequest) -> dict[str, Any]:
    try: return _manager().set_enabled(provider_id, request.enabled)
    except (ProviderConfigManagerError, KeyError) as exc: _handle_error(exc)

@router.put("/default/{provider_id}")
def set_default_provider(provider_id: str) -> dict[str, str]:
    try: return _manager().set_default(provider_id)
    except (ProviderConfigManagerError, KeyError) as exc: _handle_error(exc)

@router.delete("/{provider_id}", status_code=204)
def delete_provider(provider_id: str) -> None:
    try: _manager().delete(provider_id)
    except (ProviderConfigManagerError, KeyError) as exc: _handle_error(exc)

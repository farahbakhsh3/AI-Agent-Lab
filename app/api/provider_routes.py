from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.providers.base import CloudProviderError
from app.providers.registry import ProviderRegistry, ProviderRegistryError


router = APIRouter()


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=100000)
    model: str | None = None


def _registry() -> ProviderRegistry:
    try:
        return ProviderRegistry()
    except ProviderRegistryError as exc:
        raise HTTPException(status_code=500, detail="Provider registry configuration is invalid.") from exc


def _load_provider(provider_name: str):
    try:
        return _registry().get(provider_name)
    except ProviderRegistryError as exc:
        if "Unsupported provider protocol" in str(exc):
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        raise HTTPException(status_code=404, detail="Unknown or invalid cloud provider.") from exc


@router.get("/providers")
def list_providers() -> dict[str, Any]:
    try:
        return _registry().catalog()
    except ProviderRegistryError as exc:
        raise HTTPException(status_code=500, detail="Provider registry configuration is invalid.") from exc


@router.post("/providers/{provider_name}/generate")
def generate_with_provider(provider_name: str, request: GenerateRequest) -> dict[str, Any]:
    item = _load_provider(provider_name)
    if not item["enabled"]:
        raise HTTPException(
            status_code=503,
            detail=f"{provider_name} provider is disabled in config/providers.json.",
        )
    try:
        return item["adapter"].generate(request.prompt, request.model)
    except CloudProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


# Backward-compatible Groq endpoints.
@router.get("/providers/groq/status")
def groq_status() -> dict[str, Any]:
    item = _load_provider("groq")
    return {
        "provider": "groq",
        "enabled": item["enabled"],
        "configured": item["configured"],
        "models": item["models"],
        "default_model": item["default_model"],
        "automatic_fallback": False,
    }


@router.post("/providers/groq/generate")
def groq_generate(request: GenerateRequest) -> dict[str, Any]:
    return generate_with_provider("groq", request)

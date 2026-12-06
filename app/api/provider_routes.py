from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config.provider_config import get_gemini_configuration, get_groq_configuration, load_provider_settings
from app.providers.gemini_free import GeminiFreeProvider
from app.providers.base import CloudProviderError
from app.providers.groq_free import GroqFreeProvider


router = APIRouter()


def _load_provider(provider_name: str):
    if provider_name == "groq":
        config = get_groq_configuration()
        adapter = GroqFreeProvider(
            api_key=config["api_key"], model=config["model"], timeout_seconds=config["timeout_seconds"]
        )
    elif provider_name == "gemini":
        config = get_gemini_configuration()
        adapter = GeminiFreeProvider(
            api_key=config["api_key"], model=config["model"], timeout_seconds=config["timeout_seconds"]
        )
    else:
        raise HTTPException(status_code=404, detail="Unknown cloud provider.")
    return config, adapter


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=100000)
    model: str | None = None


@router.get("/providers")
def list_providers() -> dict[str, Any]:
    providers = []
    for name in ("groq", "gemini"):
        config, adapter = _load_provider(name)
        providers.append({
            "provider": name,
            "enabled": config["enabled"],
            "configured": config["enabled"] and adapter.is_configured(),
            "models": adapter.available_models(),
            "default_model": adapter.model,
        })
    settings = load_provider_settings()
    default_provider = settings.get("default_provider", "groq")
    if not isinstance(default_provider, str) or default_provider not in {"groq", "gemini"}:
        default_provider = "groq"
    return {
        "default_provider": default_provider,
        "automatic_fallback": False,
        "providers": providers,
    }


@router.post("/providers/{provider_name}/generate")
def generate_with_provider(provider_name: str, request: GenerateRequest) -> dict[str, Any]:
    config, adapter = _load_provider(provider_name)
    if not config["enabled"]:
        raise HTTPException(
            status_code=503,
            detail=f"{provider_name} provider is disabled in config/providers.json.",
        )
    try:
        return adapter.generate(request.prompt, request.model)
    except CloudProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


# Backward-compatible Groq endpoints.
@router.get("/providers/groq/status")
def groq_status() -> dict[str, Any]:
    config, adapter = _load_provider("groq")
    return {
        "provider": "groq",
        "enabled": config["enabled"],
        "configured": config["enabled"] and adapter.is_configured(),
        "models": adapter.available_models(),
        "default_model": adapter.model,
        "automatic_fallback": False,
    }


@router.post("/providers/groq/generate")
def groq_generate(request: GenerateRequest) -> dict[str, Any]:
    return generate_with_provider("groq", request)

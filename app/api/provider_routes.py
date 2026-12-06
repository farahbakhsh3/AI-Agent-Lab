from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config.provider_config import get_groq_configuration
from app.providers.groq_free import CloudProviderError, GroqFreeProvider


router = APIRouter()

_groq_config = get_groq_configuration()
_groq_enabled = _groq_config["enabled"]
provider = GroqFreeProvider(
    api_key=_groq_config["api_key"],
    model=_groq_config["model"],
    timeout_seconds=_groq_config["timeout_seconds"],
)


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=100000)
    model: str | None = None


@router.get("/providers/groq/status")
def groq_status() -> dict[str, Any]:
    return {
        "provider": "groq",
        "enabled": _groq_enabled,
        "configured": _groq_enabled and provider.is_configured(),
        "models": provider.available_models(),
        "default_model": provider.model,
        "automatic_fallback": False,
    }


@router.post("/providers/groq/generate")
def groq_generate(request: GenerateRequest) -> dict[str, Any]:
    if not _groq_enabled:
        raise HTTPException(status_code=503, detail="Groq provider is disabled in config/providers.json.")
    try:
        return provider.generate(request.prompt, request.model)
    except CloudProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

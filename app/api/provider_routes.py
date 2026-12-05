from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.providers.groq_free import CloudProviderError, GroqFreeProvider


router = APIRouter()
provider = GroqFreeProvider()


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=100000)
    model: str | None = None


@router.get("/providers/groq/status")
def groq_status() -> dict[str, Any]:
    return {
        "provider": "groq",
        "configured": provider.is_configured(),
        "models": provider.available_models(),
        "default_model": provider.model,
        "automatic_fallback": False,
    }


@router.post("/providers/groq/generate")
def groq_generate(request: GenerateRequest) -> dict[str, Any]:
    try:
        return provider.generate(request.prompt, request.model)
    except CloudProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

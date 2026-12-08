"""Curated model suggestions for providers with publicly documented free access tiers.

Availability and quotas change. Entries are suggestions, not a guarantee of free usage.
"""
from typing import Any

FREE_MODEL_CATALOG: dict[str, dict[str, Any]] = {
    "groq": {
        "display_name": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "models": [
            {"id": "openai/gpt-oss-20b", "name": "GPT OSS 20B"},
            {"id": "qwen/qwen3.8-27b", "name": "Qwen 3.8 27B"},
        ],
    },
    "cerebras": {
        "display_name": "Cerebras",
        "base_url": "https://api.cerebras.ai/v1",
        "models": [
            {"id": "llama-3.3-70b", "name": "Llama 3.3 70B"},
            {"id": "qwen-3-32b", "name": "Qwen 3 32B"},
        ],
    },
        "gemini": {
        "display_name": "Google Gemini",
        "base_url": "",
        "models": [
            {"id": "gemini-3.8-flash", "name": "Gemini 3.8 Flash"},
        ],
    },
}


def get_free_model_catalog() -> dict[str, Any]:
    return {
        "disclaimer": "Free-tier availability, model IDs and quotas can change. Verify current provider terms before use.",
        "providers": [
            {"provider": key, **value}
            for key, value in FREE_MODEL_CATALOG.items()
        ],
    }

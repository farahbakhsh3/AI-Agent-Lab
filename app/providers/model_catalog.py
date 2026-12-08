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
            {"id": "openai/gpt-oss-120b", "name": "GPT OSS 120B"},
            {"id": "llama-3.3-70b-versatile", "name": "Llama 3.3 70B"},
            {"id": "qwen/qwen3-32b", "name": "Qwen 3 32B"},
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
    "sambanova": {
        "display_name": "SambaNova",
        "base_url": "https://api.sambanova.ai/v1",
        "models": [
            {"id": "Meta-Llama-3.3-70B-Instruct", "name": "Llama 3.3 70B Instruct"},
            {"id": "Qwen3-32B", "name": "Qwen 3 32B"},
        ],
    },
    "gemini": {
        "display_name": "Google Gemini",
        "base_url": "",
        "models": [
            {"id": "gemini-2.5-flash", "name": "Gemini 2.5 Flash"},
            {"id": "gemini-2.5-flash-lite", "name": "Gemini 2.5 Flash-Lite"},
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

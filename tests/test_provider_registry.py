import unittest

import httpx

from app.providers.openai_compatible import OpenAICompatibleProvider
from app.providers.registry import ProviderRegistry, ProviderRegistryError


class ProviderRegistryTests(unittest.TestCase):
    def test_registry_lists_builtin_and_custom_providers(self):
        registry = ProviderRegistry(
            settings={"default_provider": "custom", "providers": {
                "custom": {"enabled": True, "protocol": "openai_chat_completions",
                           "base_url": "https://api.example.com/v1", "model": "model-a",
                           "models": ["model-a", "model-b"], "timeout_seconds": 30}
            }},
            secrets={"providers": {"custom": {"api_key": "test-key"}}},
        )
        result = registry.catalog()
        self.assertEqual(result["default_provider"], "custom")
        self.assertEqual(result["providers"][0]["models"], ["model-a", "model-b"])
        self.assertTrue(result["providers"][0]["configured"])

    def test_custom_provider_generates_openai_compatible_response(self):
        def handler(request):
            self.assertEqual(request.url.host, "api.example.com")
            self.assertEqual(request.headers["Authorization"], "Bearer test-key")
            return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})
        client = httpx.Client(transport=httpx.MockTransport(handler))
        provider = OpenAICompatibleProvider(
            provider_name="custom", base_url="https://api.example.com/v1", api_key="test-key",
            model="model-a", allowed_models=["model-a"], client=client,
        )
        result = provider.generate("hello")
        self.assertEqual(result["response"], "ok")
        client.close()

    def test_rejects_non_https_and_local_urls(self):
        for url in ("http://api.example.com/v1", "https://localhost/v1", "https://127.0.0.1/v1",
                    "https://192.168.1.10/v1"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                OpenAICompatibleProvider(
                    provider_name="custom", base_url=url, api_key="key",
                    model="m", allowed_models=["m"],
                )

    def test_rejects_default_model_outside_allowlist(self):
        with self.assertRaises(ValueError):
            OpenAICompatibleProvider(
                provider_name="custom", base_url="https://api.example.com/v1", api_key="key",
                model="other", allowed_models=["model-a"],
            )

    def test_registry_rejects_invalid_protocol(self):
        registry = ProviderRegistry(
            settings={"providers": {"x": {"enabled": True, "protocol": "unknown"}}},
            secrets={"providers": {}},
        )
        with self.assertRaises(ProviderRegistryError):
            registry.get("x")


if __name__ == "__main__":
    unittest.main()

import unittest
import httpx

from app.providers.openai_compatible import OpenAICompatibleProvider
from app.providers.registry import ProviderRegistry, ProviderRegistryError


class ProviderRegistryTests(unittest.TestCase):
    def test_registry_lists_selected_models_without_default(self):
        registry = ProviderRegistry(
            settings={"default_provider": "custom", "providers": {
                "custom": {"enabled": True, "protocol": "openai_chat_completions",
                           "base_url": "https://api.example.com/v1",
                           "models": ["model-b", "model-a"], "timeout_seconds": 30}
            }},
            secrets={"providers": {"custom": {"api_key": "test-key"}}},
        )
        result = registry.catalog()
        self.assertEqual(result["default_provider"], "custom")
        self.assertEqual(result["providers"][0]["models"], ["model-a", "model-b"])
        self.assertNotIn("default_model", result["providers"][0])
        self.assertTrue(result["providers"][0]["configured"])

    def test_custom_provider_requires_explicit_model_at_runtime(self):
        def handler(request):
            return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})
        client = httpx.Client(transport=httpx.MockTransport(handler))
        provider = OpenAICompatibleProvider(
            provider_name="custom", base_url="https://api.example.com/v1",
            api_key="test-key", allowed_models=["model-a"], client=client,
        )
        with self.assertRaises(Exception):
            provider.generate("hello")
        result = provider.generate("hello", "model-a")
        self.assertEqual(result["response"], "ok")
        client.close()

    def test_rejects_non_https_and_local_urls(self):
        for url in ("http://api.example.com/v1", "https://localhost/v1",
                    "https://127.0.0.1/v1", "https://192.168.1.10/v1"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                OpenAICompatibleProvider(provider_name="custom", base_url=url,
                                         api_key="key", allowed_models=["m"])

    def test_rejects_model_outside_allowlist(self):
        provider = OpenAICompatibleProvider(provider_name="custom",
            base_url="https://api.example.com/v1", api_key="key", allowed_models=["model-a"])
        with self.assertRaises(Exception):
            provider.generate("hello", "other")

    def test_registry_rejects_invalid_protocol(self):
        registry = ProviderRegistry(settings={"providers": {"x": {"enabled": True, "protocol": "unknown"}}},
                                    secrets={"providers": {}})
        with self.assertRaises(ProviderRegistryError):
            registry.get("x")


if __name__ == "__main__":
    unittest.main()

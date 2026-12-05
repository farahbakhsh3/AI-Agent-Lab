import json
import unittest

import httpx

from app.providers.groq_free import CloudProviderError, GroqFreeProvider


class GroqFreeProviderTests(unittest.TestCase):
    def make_client(self, status_code=200, payload=None):
        body = payload or {
            "model": "openai/gpt-oss-20b",
            "choices": [{"message": {"content": "Generated answer"}}],
            "usage": {"total_tokens": 12},
        }

        def handler(request):
            self.assertEqual(request.url.host, "api.groq.com")
            self.assertEqual(request.headers["Authorization"], "Bearer test-key")
            return httpx.Response(status_code, json=body)

        return httpx.Client(transport=httpx.MockTransport(handler))

    def test_generates_with_allowlisted_model(self):
        client = self.make_client()
        provider = GroqFreeProvider(api_key="test-key", client=client)
        result = provider.generate("Hello")
        self.assertEqual(result["response"], "Generated answer")
        self.assertEqual(result["provider"], "groq")
        client.close()

    def test_rejects_missing_api_key(self):
        with self.assertRaises(CloudProviderError) as context:
            GroqFreeProvider(api_key="").generate("Hello")
        self.assertEqual(context.exception.status_code, 503)

    def test_rejects_model_outside_free_allowlist(self):
        provider = GroqFreeProvider(api_key="test-key")
        with self.assertRaises(CloudProviderError) as context:
            provider.generate("Hello", "some/paid-model")
        self.assertEqual(context.exception.status_code, 400)

    def test_rejects_empty_prompt(self):
        provider = GroqFreeProvider(api_key="test-key")
        with self.assertRaises(CloudProviderError):
            provider.generate("  ")

    def test_quota_limit_is_returned_without_fallback(self):
        client = self.make_client(status_code=429, payload={"error": {"message": "rate limit"}})
        provider = GroqFreeProvider(api_key="test-key", client=client)
        with self.assertRaises(CloudProviderError) as context:
            provider.generate("Hello")
        self.assertEqual(context.exception.status_code, 429)
        self.assertIn("no fallback", str(context.exception))
        client.close()

    def test_rejects_unexpected_response(self):
        client = self.make_client(payload={"unexpected": True})
        provider = GroqFreeProvider(api_key="test-key", client=client)
        with self.assertRaises(CloudProviderError):
            provider.generate("Hello")
        client.close()


if __name__ == "__main__":
    unittest.main()

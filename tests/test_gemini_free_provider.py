import unittest

import httpx

from app.providers.gemini_free import GeminiFreeProvider
from app.providers.groq_free import CloudProviderError


class GeminiFreeProviderTests(unittest.TestCase):
    def make_client(self, status_code=200, payload=None):
        body = payload or {
            "candidates": [{"content": {"parts": [{"text": "Generated "}, {"text": "answer"}]}}],
            "usageMetadata": {"totalTokenCount": 9},
        }

        def handler(request):
            self.assertEqual(request.url.host, "generativelanguage.googleapis.com")
            self.assertEqual(request.headers["x-goog-api-key"], "test-key")
            self.assertTrue(request.url.path.endswith(":generateContent"))
            return httpx.Response(status_code, json=body)

        return httpx.Client(transport=httpx.MockTransport(handler))

    def test_generates_with_allowlisted_free_model(self):
        client = self.make_client()
        result = GeminiFreeProvider(api_key="test-key", client=client).generate("Hello")
        self.assertEqual(result["response"], "Generated answer")
        self.assertEqual(result["provider"], "gemini")
        client.close()

    def test_rejects_missing_api_key(self):
        with self.assertRaises(CloudProviderError) as context:
            GeminiFreeProvider(api_key="").generate("Hello")
        self.assertEqual(context.exception.status_code, 503)

    def test_rejects_model_outside_allowlist(self):
        with self.assertRaises(CloudProviderError) as context:
            GeminiFreeProvider(api_key="test-key").generate("Hello", "paid-model")
        self.assertEqual(context.exception.status_code, 400)

    def test_quota_limit_has_no_retry_or_fallback(self):
        client = self.make_client(status_code=429, payload={"error": {"message": "quota"}})
        with self.assertRaises(CloudProviderError) as context:
            GeminiFreeProvider(api_key="test-key", client=client).generate("Hello")
        self.assertEqual(context.exception.status_code, 429)
        self.assertIn("No retry or provider fallback", str(context.exception))
        client.close()

    def test_rejects_unexpected_response(self):
        client = self.make_client(payload={"unexpected": True})
        with self.assertRaises(CloudProviderError):
            GeminiFreeProvider(api_key="test-key", client=client).generate("Hello")
        client.close()


if __name__ == "__main__":
    unittest.main()

import unittest
from unittest.mock import patch
import httpx

from app.providers.model_discovery import ModelDiscoveryError, discover_openai_compatible_models


class ModelDiscoveryTests(unittest.TestCase):
    @patch("app.providers.model_discovery.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))])
    def test_discovers_and_sorts_models(self, _dns):
        def handler(request):
            self.assertEqual(request.url.path, "/v1/models")
            self.assertEqual(request.headers["Authorization"], "Bearer key-123")
            return httpx.Response(200, json={"data": [{"id": "z-model"}, {"id": "a-model"}, {"id": "a-model"}]})
        client = httpx.Client(transport=httpx.MockTransport(handler))
        self.assertEqual(discover_openai_compatible_models("https://api.example.test/v1", "key-123", client=client),
                         ["a-model", "z-model"])
        client.close()

    def test_rejects_private_and_local_targets(self):
        for url in ("http://api.example.com/v1", "https://localhost/v1",
                    "https://127.0.0.1/v1", "https://192.168.1.2/v1"):
            with self.subTest(url=url), self.assertRaises(ModelDiscoveryError):
                discover_openai_compatible_models(url)

    @patch("app.providers.model_discovery.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("10.0.0.2", 443))])
    def test_rejects_hostname_resolving_to_private_ip(self, _dns):
        with self.assertRaises(ModelDiscoveryError):
            discover_openai_compatible_models("https://api.example.test/v1")

    @patch("app.providers.model_discovery.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))])
    def test_rejects_redirects(self, _dns):
        client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(302, headers={"Location": "https://elsewhere.test"})))
        with self.assertRaises(ModelDiscoveryError):
            discover_openai_compatible_models("https://api.example.test/v1", client=client)
        client.close()

    @patch("app.providers.model_discovery.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))])
    def test_rejects_unauthorized_and_invalid_payloads(self, _dns):
        for response in (httpx.Response(401), httpx.Response(200, json={"models": []}),
                         httpx.Response(200, json={"data": []})):
            client = httpx.Client(transport=httpx.MockTransport(lambda request, r=response: r))
            with self.assertRaises(ModelDiscoveryError):
                discover_openai_compatible_models("https://api.example.test/v1", client=client)
            client.close()


if __name__ == "__main__":
    unittest.main()

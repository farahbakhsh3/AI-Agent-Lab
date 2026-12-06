import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.config import provider_config


class ProviderConfigurationTests(unittest.TestCase):
    def test_reads_groq_settings_and_secret_from_separate_json_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            providers_file = root / "providers.json"
            secrets_file = root / "secrets.json"
            providers_file.write_text(json.dumps({
                "providers": {
                    "groq": {
                        "enabled": True,
                        "model": "openai/gpt-oss-20b",
                        "timeout_seconds": 45
                    }
                }
            }), encoding="utf-8")
            secrets_file.write_text(json.dumps({
                "providers": {"groq": {"api_key": "test-key"}}
            }), encoding="utf-8")

            with patch.object(provider_config, "PROVIDERS_FILE", providers_file), patch.object(
                provider_config, "SECRETS_FILE", secrets_file
            ):
                result = provider_config.get_groq_configuration()

        self.assertTrue(result["enabled"])
        self.assertEqual(result["api_key"], "test-key")
        self.assertEqual(result["model"], "openai/gpt-oss-20b")
        self.assertEqual(result["timeout_seconds"], 45.0)

    def test_missing_secrets_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            providers_file = root / "providers.json"
            providers_file.write_text(json.dumps({
                "providers": {"groq": {"enabled": True}}
            }), encoding="utf-8")

            with patch.object(provider_config, "PROVIDERS_FILE", providers_file), patch.object(
                provider_config, "SECRETS_FILE", root / "missing.json"
            ):
                result = provider_config.get_groq_configuration()

        self.assertEqual(result["api_key"], "")

    def test_rejects_invalid_timeout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            providers_file = root / "providers.json"
            providers_file.write_text(json.dumps({
                "providers": {"groq": {"timeout_seconds": 0}}
            }), encoding="utf-8")

            with patch.object(provider_config, "PROVIDERS_FILE", providers_file), patch.object(
                provider_config, "SECRETS_FILE", root / "missing.json"
            ):
                with self.assertRaises(provider_config.ProviderConfigurationError):
                    provider_config.get_groq_configuration()


if __name__ == "__main__":
    unittest.main()

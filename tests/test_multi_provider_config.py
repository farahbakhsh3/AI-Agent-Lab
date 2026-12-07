import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.config import provider_config


class MultiProviderConfigurationTests(unittest.TestCase):
    def test_reads_gemini_settings_and_secret_from_json_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            providers_file = root / "providers.json"
            secrets_file = root / "secrets.json"
            providers_file.write_text(json.dumps({
                "default_provider": "gemini",
                "providers": {"gemini": {
                    "enabled": True,
                    "model": "gemini-3.8-flash",
                    "timeout_seconds": 30
                }}
            }), encoding="utf-8")
            secrets_file.write_text(json.dumps({
                "providers": {"gemini": {"api_key": "gemini-test-key"}}
            }), encoding="utf-8")

            with patch.object(provider_config, "PROVIDERS_FILE", providers_file), patch.object(
                provider_config, "SECRETS_FILE", secrets_file
            ):
                result = provider_config.get_gemini_configuration()

        self.assertTrue(result["enabled"])
        self.assertEqual(result["api_key"], "gemini-test-key")
        self.assertEqual(result["model"], "gemini-3.8-flash")
        self.assertEqual(result["timeout_seconds"], 30.0)


if __name__ == "__main__":
    unittest.main()

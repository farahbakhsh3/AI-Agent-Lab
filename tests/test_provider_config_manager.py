import json
import tempfile
import unittest
from pathlib import Path

from app.providers.config_manager import ProviderConfigManager, ProviderConfigManagerError


class ProviderConfigManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "providers.json"
        self.path.write_text(json.dumps({
            "default_provider": "groq",
            "providers": {
                "groq": {"enabled": True, "model": "m1", "timeout_seconds": 60},
                "gemini": {"enabled": False, "model": "g1", "timeout_seconds": 60},
            },
        }), encoding="utf-8")
        self.secrets_path = Path(self.temp_dir.name) / "secrets.json"
        self.manager = ProviderConfigManager(self.path, self.secrets_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def definition(self, **overrides):
        value = {
            "display_name": "Example",
            "enabled": False,
            "protocol": "openai_chat_completions",
            "base_url": "https://api.example.com/v1",
            "model": "model-a",
            "models": ["model-a", "model-b"],
            "timeout_seconds": 30,
        }
        value.update(overrides)
        return value

    def test_create_and_list_provider(self):
        self.manager.create("example", self.definition())
        result = self.manager.list()
        self.assertIn("example", [item["provider"] for item in result["providers"]])
        example = next(item for item in result["providers"] if item["provider"] == "example")
        self.assertFalse(example["enabled"])

    def test_duplicate_provider_is_rejected(self):
        with self.assertRaises(ProviderConfigManagerError):
            self.manager.create("groq", self.definition())

    def test_invalid_provider_id_is_rejected(self):
        with self.assertRaises(ProviderConfigManagerError):
            self.manager.create("../bad", self.definition())

    def test_default_must_be_enabled(self):
        self.manager.create("example", self.definition())
        with self.assertRaises(ProviderConfigManagerError):
            self.manager.set_default("example")
        self.manager.set_enabled("example", True)
        self.assertEqual(self.manager.set_default("example")["default_provider"], "example")

    def test_disabling_default_clears_default(self):
        self.manager.set_enabled("groq", False)
        self.assertEqual(self.manager.read()["default_provider"], "")

    def test_builtin_provider_cannot_be_deleted(self):
        with self.assertRaises(ProviderConfigManagerError):
            self.manager.delete("groq")

    def test_delete_custom_default_clears_default(self):
        self.manager.create("example", self.definition(enabled=True))
        self.manager.set_default("example")
        self.manager.delete("example")
        self.assertEqual(self.manager.read()["default_provider"], "")

    def test_reject_local_and_non_https_urls(self):
        for url in ("http://api.example.com", "https://localhost/v1", "https://127.0.0.1/v1"):
            with self.subTest(url=url), self.assertRaises(ProviderConfigManagerError):
                self.manager.create("example", self.definition(base_url=url))

    def test_default_model_must_be_in_model_list(self):
        with self.assertRaises(ProviderConfigManagerError):
            self.manager.create("example", self.definition(model="missing"))

    def test_api_key_is_saved_separately_and_never_listed(self):
        self.manager.create("example", self.definition(api_key="secret-token"))
        settings_text = self.path.read_text(encoding="utf-8")
        secrets_text = self.secrets_path.read_text(encoding="utf-8")
        self.assertNotIn("secret-token", settings_text)
        self.assertIn("secret-token", secrets_text)
        listed = self.manager.list()
        item = next(x for x in listed["providers"] if x["provider"] == "example")
        self.assertTrue(item["has_api_key"])
        self.assertNotIn("api_key", item)

    def test_blank_api_key_does_not_overwrite_existing_key(self):
        self.manager.create("example", self.definition(api_key="keep-me"))
        self.manager.update("example", self.definition(api_key=""))
        self.assertIn("keep-me", self.secrets_path.read_text(encoding="utf-8"))

    def test_settings_are_written_as_valid_json(self):
        self.manager.create("example", self.definition())
        parsed = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertIn("example", parsed["providers"])


if __name__ == "__main__":
    unittest.main()

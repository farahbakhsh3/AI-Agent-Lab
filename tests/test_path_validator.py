
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

from app.core.path_validator import (
    PathValidationError,
    PathValidator,
)


class TestPathValidator(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp_dir.name) / "workspace"
        self.workspace.mkdir()

        self.validator = PathValidator(self.workspace)

        (self.workspace / "main.py").write_text(
            "print('Hello')",
            encoding="utf-8",
        )

        (self.workspace / "project").mkdir()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_valid_file_path(self) -> None:
        result = self.validator.resolve_path(
            "main.py",
            must_exist=True,
        )

        self.assertEqual(result, self.workspace / "main.py")

    def test_valid_directory_path(self) -> None:
        result = self.validator.resolve_path(
            "project",
            must_exist=True,
        )

        self.assertEqual(result, self.workspace / "project")

    def test_workspace_root(self) -> None:
        result = self.validator.resolve_path(
            "",
            allow_root=True,
        )

        self.assertEqual(result, self.workspace.resolve())

    def test_parent_directory_traversal(self) -> None:
        invalid_paths = [
            "../outside.txt",
            "project/../../outside.txt",
            "..\\outside.txt",
        ]

        for path in invalid_paths:
            with self.subTest(path=path):
                with self.assertRaises(PathValidationError):
                    self.validator.resolve_path(path)

    def test_absolute_paths_are_rejected(self) -> None:
        invalid_paths = [
            "C:\\Windows\\System32",
            "D:\\Users\\User\\Desktop\\file.txt",
            "\\\\server\\share\\file.txt",
            "/etc/passwd",
        ]

        for path in invalid_paths:
            with self.subTest(path=path):
                with self.assertRaises(PathValidationError):
                    self.validator.resolve_path(path)

    def test_windows_reserved_names(self) -> None:
        invalid_paths = [
            "CON",
            "NUL.txt",
            "COM1.log",
            "LPT9",
        ]

        for path in invalid_paths:
            with self.subTest(path=path):
                with self.assertRaises(PathValidationError):
                    self.validator.resolve_path(path)

    def test_invalid_path_components(self) -> None:
        invalid_paths = [
            "folder/./file.txt",
            "folder//file.txt",
            "folder/file.txt.",
            "folder/file.txt ",
            "folder/file:name.txt",
        ]

        for path in invalid_paths:
            with self.subTest(path=path):
                with self.assertRaises(PathValidationError):
                    self.validator.resolve_path(path)

    def test_empty_path_is_rejected_by_default(self) -> None:
        with self.assertRaises(PathValidationError):
            self.validator.resolve_path("")

    def test_missing_path(self) -> None:
        with self.assertRaises(PathValidationError):
            self.validator.resolve_path(
                "missing.txt",
                must_exist=True,
            )

    def test_null_byte_is_rejected(self) -> None:
        with self.assertRaises(PathValidationError):
            self.validator.resolve_path("file\x00.txt")

    def test_non_string_path_is_rejected(self) -> None:
        with self.assertRaises(PathValidationError):
            self.validator.resolve_path(None)

    def test_hidden_path_components_are_rejected(self) -> None:
        hidden_paths = [
            ".secret",
            "project/.config",
            "project/.config/settings.json",
        ]

        for path in hidden_paths:
            with self.subTest(path=path):
                with self.assertRaises(PathValidationError):
                    self.validator.resolve_path(path)

    def test_existing_hidden_file_is_rejected(self) -> None:
        hidden_file = self.workspace / ".secret"
        hidden_file.write_text("secret", encoding="utf-8")

        with self.assertRaises(PathValidationError):
            self.validator.resolve_path(".secret", must_exist=True)

    def test_windows_hidden_attribute_is_detected(self) -> None:
        fake_stat = SimpleNamespace(st_file_attributes=0x2)

        with patch.object(Path, "lstat", return_value=fake_stat):
            self.assertTrue(
                PathValidator.is_hidden(Path("ordinary-name.txt"))
            )

    def test_non_hidden_windows_attribute_is_not_detected(self) -> None:
        fake_stat = SimpleNamespace(st_file_attributes=0)

        with patch.object(Path, "lstat", return_value=fake_stat):
            self.assertFalse(
                PathValidator.is_hidden(Path("ordinary-name.txt"))
            )

    def test_symbolic_link_is_rejected(self) -> None:
        external_dir = Path(self.temp_dir.name) / "external"
        external_dir.mkdir()

        link = self.workspace / "external_link"

        try:
            link.symlink_to(external_dir, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symbolic link creation is unavailable.")

        with self.assertRaises(PathValidationError):
            self.validator.resolve_path("external_link")


if __name__ == "__main__":
    unittest.main()

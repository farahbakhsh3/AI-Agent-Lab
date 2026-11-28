
import tempfile
import unittest
from pathlib import Path

from app.core.path_validator import PathValidator
from app.core.filesystem_permissions import (
    PermissionManager,
    FilesystemPermission,
)
from app.core.filesystem_service import (
    FileSystemService,
    FileSystemError,
)


class TestFileSystemService(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()

        self.workspace = Path(self.temp_dir.name) / "workspace"
        self.workspace.mkdir()

        self.project = self.workspace / "project"
        self.project.mkdir()

        (self.workspace / "main.py").write_text(
            "print('Hello World')",
            encoding="utf-8",
        )

        (self.project / "config.py").write_text(
            "DEBUG = True",
            encoding="utf-8",
        )

        validator = PathValidator(self.workspace)

        permission_manager = PermissionManager()
        permission_manager.grant("TestAgent", FilesystemPermission.ALL)

        self.service = FileSystemService(
            validator=validator,
            permission_manager=permission_manager,
            max_read_size=1024,
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_list_root_directory(self) -> None:
        result = self.service.list_directory(agent_name="TestAgent")

        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["type"], "directory")
        self.assertEqual(result[1]["type"], "file")

    def test_list_subdirectory(self) -> None:
        result = self.service.list_directory("project", agent_name="TestAgent")

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["name"], "config.py")

    def test_read_file(self) -> None:
        result = self.service.read_file("main.py", agent_name="TestAgent")

        self.assertEqual(result, "print('Hello World')")

    def test_read_nested_file(self) -> None:
        result = self.service.read_file("project/config.py", agent_name="TestAgent")

        self.assertEqual(result, "DEBUG = True")

    def test_read_missing_file(self) -> None:
        with self.assertRaises(FileSystemError):
            self.service.read_file("missing.py", agent_name="TestAgent")

    def test_read_directory_as_file(self) -> None:
        with self.assertRaises(FileSystemError):
            self.service.read_file("project", agent_name="TestAgent")

    def test_read_binary_file(self) -> None:
        binary_file = self.workspace / "binary.dat"
        binary_file.write_bytes(b"\x00\x01\x02")

        with self.assertRaises(FileSystemError):
            self.service.read_file("binary.dat", agent_name="TestAgent")

    def test_read_invalid_utf8_file(self) -> None:
        invalid_file = self.workspace / "invalid.txt"
        invalid_file.write_bytes(b"\xff\xfe")

        with self.assertRaises(FileSystemError):
            self.service.read_file("invalid.txt", agent_name="TestAgent")

    def test_read_oversized_file(self) -> None:
        large_file = self.workspace / "large.txt"
        large_file.write_text(
            "A" * 2048,
            encoding="utf-8",
        )

        with self.assertRaises(FileSystemError):
            self.service.read_file("large.txt", agent_name="TestAgent")

    def test_directory_info(self) -> None:
        result = self.service.get_info("project", agent_name="TestAgent")

        self.assertEqual(result["type"], "directory")
        self.assertIsNone(result["size"])

    def test_file_info(self) -> None:
        result = self.service.get_info("main.py", agent_name="TestAgent")

        self.assertEqual(result["type"], "file")
        self.assertGreater(result["size"], 0)

    def test_invalid_path(self) -> None:
        with self.assertRaises(FileSystemError):
            self.service.list_directory("../outside", agent_name="TestAgent")

    def test_hidden_files_cannot_be_read_directly(self) -> None:
        hidden_file = self.workspace / ".secret"
        hidden_file.write_text("secret", encoding="utf-8")

        with self.assertRaises(FileSystemError):
            self.service.read_file(".secret", agent_name="TestAgent")

    def test_hidden_files_are_not_listed(self) -> None:
        hidden_file = self.workspace / ".secret"
        hidden_file.write_text("secret", encoding="utf-8")

        result = self.service.list_directory(agent_name="TestAgent")

        names = [item["name"] for item in result]

        self.assertNotIn(".secret", names)


if __name__ == "__main__":
    unittest.main()

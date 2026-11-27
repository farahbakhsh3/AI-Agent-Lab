
import hashlib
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


class TestFileSystemWrite(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()

        self.workspace = Path(self.temp_dir.name) / "workspace"
        self.workspace.mkdir()

        (self.workspace / "project").mkdir()

        self.existing_file = self.workspace / "main.py"
        self.existing_file.write_text(
            "print('Old')",
            encoding="utf-8",
        )

        validator = PathValidator(self.workspace)

        permission_manager = PermissionManager()
        permission_manager.grant("TestAgent", FilesystemPermission.ALL)

        self.service = FileSystemService(
            validator=validator,
            permission_manager=permission_manager,
            max_read_size=1024,
            max_write_size=1024,
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    @staticmethod
    def get_hash(content: str) -> str:
        return hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()

    def test_create_file(self) -> None:
        result = self.service.create_file(
            "new.py",
            "print('New')",
            agent_name="TestAgent",
            )

        self.assertEqual(result["status"], "created")
        self.assertTrue(
            (self.workspace / "new.py").exists()
        )

    def test_create_nested_file(self) -> None:
        result = self.service.create_file(
            "project/config.py",
            "DEBUG = True",
            agent_name="TestAgent",
            )

        self.assertEqual(result["status"], "created")

    def test_create_existing_file_is_rejected(self) -> None:
        with self.assertRaises(FileSystemError):
            self.service.create_file(
                "main.py",
                "New content",
                agent_name="TestAgent",
        )

        self.assertEqual(
            self.existing_file.read_text(encoding="utf-8"),
            "print('Old')",
        )

    def test_create_file_with_invalid_path(self) -> None:
        with self.assertRaises(FileSystemError):
            self.service.create_file(
                "../outside.py",
                "content",
                agent_name="TestAgent",
        )

    def test_create_file_with_oversized_content(self) -> None:
        with self.assertRaises(FileSystemError):
            self.service.create_file(
                "large.py",
                "A" * 2048,
                agent_name="TestAgent",
        )

    def test_write_file(self) -> None:
        old_content = "print('Old')"
        new_content = "print('Updated')"

        result = self.service.write_file(
            "main.py",
            new_content,
            self.get_hash(old_content),
            agent_name="TestAgent",
            )

        self.assertEqual(result["status"], "updated")
        self.assertEqual(
            self.existing_file.read_text(encoding="utf-8"),
            new_content,
        )

    def test_write_file_with_wrong_hash(self) -> None:
        with self.assertRaises(FileSystemError):
            self.service.write_file(
                "main.py",
                "New content",
                "0" * 64,
                agent_name="TestAgent",
        )

        self.assertEqual(
            self.existing_file.read_text(encoding="utf-8"),
            "print('Old')",
        )

    def test_write_file_requires_hash(self) -> None:
        with self.assertRaises(FileSystemError):
            self.service.write_file(
                "main.py",
                "New content",
                "",
                agent_name="TestAgent",
        )

    def test_write_missing_file(self) -> None:
        with self.assertRaises(FileSystemError):
            self.service.write_file(
                "missing.py",
                "New content",
                "0" * 64,
                agent_name="TestAgent",
        )

    def test_write_oversized_content(self) -> None:
        with self.assertRaises(FileSystemError):
            self.service.write_file(
                "main.py",
                "A" * 2048,
                self.get_hash("print('Old')"),
                agent_name="TestAgent",
        )

    def test_create_directory(self) -> None:
        result = self.service.create_directory(
            "new_directory",
            agent_name="TestAgent",
            )

        self.assertEqual(result["status"], "created")
        self.assertTrue(
            (self.workspace / "new_directory").is_dir()
        )

    def test_create_nested_directory(self) -> None:
        result = self.service.create_directory(
            "project/src",
            agent_name="TestAgent",
            )

        self.assertEqual(result["status"], "created")

    def test_create_existing_directory_is_rejected(self) -> None:
        with self.assertRaises(FileSystemError):
            self.service.create_directory("project", agent_name="TestAgent")

    def test_create_directory_with_invalid_path(self) -> None:
        with self.assertRaises(FileSystemError):
            self.service.create_directory("../outside", agent_name="TestAgent")


if __name__ == "__main__":
    unittest.main()

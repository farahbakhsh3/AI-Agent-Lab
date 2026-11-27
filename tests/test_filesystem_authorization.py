import hashlib
import tempfile
import unittest
from pathlib import Path

from app.core.filesystem_permissions import (
    FilesystemPermission,
    PermissionError as FilesystemPermissionError,
    PermissionManager,
)
from app.core.filesystem_service import FileSystemService
from app.core.path_validator import PathValidator


class TestFileSystemAuthorization(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp_dir.name) / "workspace"
        self.workspace.mkdir()

        self.existing_file = self.workspace / "main.py"
        self.existing_file.write_text("print('Original')", encoding="utf-8")

        self.permission_manager = PermissionManager()
        self.service = FileSystemService(
            validator=PathValidator(self.workspace),
            permission_manager=self.permission_manager,
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    @staticmethod
    def _hash(content: str) -> str:
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    def test_read_requires_read_permission(self) -> None:
        with self.assertRaises(FilesystemPermissionError):
            self.service.read_file("main.py", agent_name="Reader")

    def test_list_requires_read_permission(self) -> None:
        with self.assertRaises(FilesystemPermissionError):
            self.service.list_directory(agent_name="Reader")

    def test_get_info_requires_read_permission(self) -> None:
        with self.assertRaises(FilesystemPermissionError):
            self.service.get_info("main.py", agent_name="Reader")

    def test_create_file_requires_create_permission_and_has_no_side_effect(self) -> None:
        target = self.workspace / "new.py"

        with self.assertRaises(FilesystemPermissionError):
            self.service.create_file(
                "new.py",
                "print('New')",
                agent_name="Creator",
            )

        self.assertFalse(target.exists())

    def test_create_directory_requires_create_permission_and_has_no_side_effect(self) -> None:
        target = self.workspace / "new_directory"

        with self.assertRaises(FilesystemPermissionError):
            self.service.create_directory(
                "new_directory",
                agent_name="Creator",
            )

        self.assertFalse(target.exists())

    def test_write_requires_write_permission_and_preserves_original_file(self) -> None:
        original = self.existing_file.read_text(encoding="utf-8")

        with self.assertRaises(FilesystemPermissionError):
            self.service.write_file(
                "main.py",
                "print('Modified')",
                self._hash(original),
                agent_name="Writer",
            )

        self.assertEqual(
            self.existing_file.read_text(encoding="utf-8"),
            original,
        )

    def test_permissions_are_agent_specific(self) -> None:
        self.permission_manager.grant(
            "AuthorizedAgent",
            {FilesystemPermission.READ},
        )

        self.assertEqual(
            self.service.read_file("main.py", agent_name="AuthorizedAgent"),
            "print('Original')",
        )

        with self.assertRaises(FilesystemPermissionError):
            self.service.read_file("main.py", agent_name="OtherAgent")


    def test_read_permission_does_not_allow_file_creation(self) -> None:
        self.permission_manager.grant(
            "ReadOnly",
            {FilesystemPermission.READ},
        )

        with self.assertRaises(FilesystemPermissionError):
            self.service.create_file(
                "blocked.py",
                "content",
                agent_name="ReadOnly",
            )

        self.assertFalse((self.workspace / "blocked.py").exists())

    def test_create_permission_does_not_allow_file_updates(self) -> None:
        self.permission_manager.grant(
            "Creator",
            {FilesystemPermission.CREATE},
        )
        original = self.existing_file.read_text(encoding="utf-8")

        with self.assertRaises(FilesystemPermissionError):
            self.service.write_file(
                "main.py",
                "changed",
                self._hash(original),
                agent_name="Creator",
            )

        self.assertEqual(
            self.existing_file.read_text(encoding="utf-8"),
            original,
        )

    def test_write_permission_does_not_allow_file_creation(self) -> None:
        self.permission_manager.grant(
            "Writer",
            {FilesystemPermission.WRITE},
        )

        with self.assertRaises(FilesystemPermissionError):
            self.service.create_directory(
                "blocked_directory",
                agent_name="Writer",
            )

        self.assertFalse((self.workspace / "blocked_directory").exists())

    def test_permission_check_precedes_path_validation(self) -> None:
        with self.assertRaises(FilesystemPermissionError):
            self.service.read_file("../outside.txt", agent_name="Unprivileged")

if __name__ == "__main__":
    unittest.main()

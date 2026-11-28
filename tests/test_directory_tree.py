import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.core.filesystem_permissions import (
    FilesystemPermission,
    PermissionError as FilesystemPermissionError,
    PermissionManager,
)
from app.core.filesystem_service import FileSystemError, FileSystemService
from app.core.path_validator import PathValidator


class TestDirectoryTree(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp_dir.name) / "workspace"
        self.workspace.mkdir()

        self.permissions = PermissionManager()
        self.permissions.grant(
            "TreeReader",
            {FilesystemPermission.READ},
        )
        self.service = FileSystemService(
            validator=PathValidator(self.workspace),
            permission_manager=self.permissions,
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_returns_nested_directory_structure(self) -> None:
        (self.workspace / "src" / "core").mkdir(parents=True)
        (self.workspace / "src" / "main.py").write_text(
            "print('hello')",
            encoding="utf-8",
        )
        (self.workspace / "README.md").write_text(
            "# Project",
            encoding="utf-8",
        )
        (self.workspace / "src" / "core" / "engine.py").write_text(
            "pass",
            encoding="utf-8",
        )

        result = self.service.get_directory_tree(agent_name="TreeReader")

        self.assertEqual(result["entry_count"], 4)
        self.assertFalse(result["truncated"])

        root_children = result["tree"]["children"]
        self.assertEqual(
            [item["name"] for item in root_children],
            ["README.md", "src"],
        )

        src_node = root_children[1]
        self.assertEqual(
            [item["name"] for item in src_node["children"]],
            ["core", "main.py"],
        )
        self.assertEqual(
            src_node["children"][0]["children"][0]["name"],
            "engine.py",
        )

    def test_depth_limit_stops_recursion_and_marks_truncation(self) -> None:
        deep_dir = self.workspace / "level1" / "level2"
        deep_dir.mkdir(parents=True)
        (deep_dir / "inside.txt").write_text("data", encoding="utf-8")

        with patch("app.core.filesystem_service.MAX_TREE_DEPTH", 1):
            result = self.service.get_directory_tree(
                agent_name="TreeReader"
            )

        level1 = result["tree"]["children"][0]
        self.assertEqual(level1["name"], "level1")
        self.assertEqual(level1["children"], [])
        self.assertTrue(level1["children_truncated"])
        self.assertTrue(result["truncated"])
        self.assertEqual(result["max_depth"], 1)

    def test_empty_directory_at_depth_limit_is_not_marked_truncated(self) -> None:
        (self.workspace / "empty").mkdir()

        with patch("app.core.filesystem_service.MAX_TREE_DEPTH", 1):
            result = self.service.get_directory_tree(
                agent_name="TreeReader"
            )

        empty_node = result["tree"]["children"][0]
        self.assertEqual(empty_node["name"], "empty")
        self.assertFalse(empty_node["children"])
        self.assertFalse(empty_node["children_truncated"])
        self.assertFalse(result["truncated"])

    def test_global_entry_limit_is_enforced(self) -> None:
        for name in ("a.txt", "b.txt", "c.txt", "d.txt"):
            (self.workspace / name).write_text(name, encoding="utf-8")

        with patch("app.core.filesystem_service.MAX_TREE_ENTRIES", 2):
            result = self.service.get_directory_tree(
                agent_name="TreeReader"
            )

        self.assertEqual(result["entry_count"], 2)
        self.assertEqual(
            [item["name"] for item in result["tree"]["children"]],
            ["a.txt", "b.txt"],
        )
        self.assertTrue(result["tree"]["children_truncated"])
        self.assertTrue(result["truncated"])
        self.assertEqual(result["max_entries"], 2)

    def test_entry_limit_is_global_across_nested_directories(self) -> None:
        first = self.workspace / "a"
        first.mkdir()
        (first / "one.txt").write_text("1", encoding="utf-8")
        (first / "two.txt").write_text("2", encoding="utf-8")
        (self.workspace / "z.txt").write_text("z", encoding="utf-8")

        with patch("app.core.filesystem_service.MAX_TREE_ENTRIES", 2):
            result = self.service.get_directory_tree(
                agent_name="TreeReader"
            )

        self.assertEqual(result["entry_count"], 2)
        self.assertTrue(result["truncated"])
        self.assertEqual(result["tree"]["children"][0]["name"], "a")
        self.assertEqual(
            [item["name"] for item in result["tree"]["children"][0]["children"]],
            ["one.txt"],
        )

    def test_invalid_root_path_is_rejected(self) -> None:
        with self.assertRaises(FileSystemError):
            self.service.get_directory_tree(
                "../outside",
                agent_name="TreeReader",
            )

    def test_hidden_entries_are_excluded(self) -> None:
        (self.workspace / ".secret").write_text(
            "secret",
            encoding="utf-8",
        )
        (self.workspace / "visible.txt").write_text(
            "visible",
            encoding="utf-8",
        )

        result = self.service.get_directory_tree(agent_name="TreeReader")

        self.assertEqual(
            [item["name"] for item in result["tree"]["children"]],
            ["visible.txt"],
        )

    def test_non_directory_root_is_rejected(self) -> None:
        (self.workspace / "file.txt").write_text("data", encoding="utf-8")

        with self.assertRaises(FileSystemError):
            self.service.get_directory_tree(
                "file.txt",
                agent_name="TreeReader",
            )

    def test_read_permission_is_required(self) -> None:
        with self.assertRaises(FilesystemPermissionError):
            self.service.get_directory_tree(agent_name="Unprivileged")

    def test_relative_subdirectory_can_be_selected_as_root(self) -> None:
        selected = self.workspace / "selected"
        selected.mkdir()
        (selected / "item.txt").write_text("value", encoding="utf-8")

        result = self.service.get_directory_tree(
            "selected",
            agent_name="TreeReader",
        )

        self.assertEqual(result["tree"]["path"], "selected")
        self.assertEqual(
            result["tree"]["children"][0]["path"],
            "selected/item.txt",
        )


if __name__ == "__main__":
    unittest.main()

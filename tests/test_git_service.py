import subprocess
import tempfile
import unittest
from pathlib import Path

from app.core.git_service import GitService, GitServiceError


class GitServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        subprocess.run(["git", "init", str(self.root)], check=True, capture_output=True)
        (self.root / "workspace").mkdir()
        (self.root / "workspace" / "sample.txt").write_text("one\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.root), "add", "workspace"], check=True)
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-m", "initial"], check=True, capture_output=True)
        self.service = GitService(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_status_and_diff_are_scoped_to_workspace(self):
        (self.root / "workspace" / "sample.txt").write_text("two\n", encoding="utf-8")
        (self.root / "outside.txt").write_text("ignored", encoding="utf-8")
        self.assertEqual(self.service.status()["count"], 1)
        diff = self.service.diff()["diff"]
        self.assertIn("-one", diff)
        self.assertIn("+two", diff)
        self.assertNotIn("outside.txt", diff)

    def test_path_traversal_is_rejected(self):
        with self.assertRaises(GitServiceError):
            self.service.diff("../outside.txt")

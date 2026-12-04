import tempfile
import unittest
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.backup_service import BackupError, BackupService
from app.core.filesystem_permissions import FilesystemPermission, PermissionManager
from app.core.filesystem_service import FileSystemService
from app.core.path_validator import PathValidator
from app.database.db import Base
from app.database.models import BackupSnapshot


class BackupServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        (self.workspace / "sample.txt").write_text("version one", encoding="utf-8")
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        permissions = PermissionManager()
        permissions.grant("BackupService", {
            FilesystemPermission.READ, FilesystemPermission.CREATE, FilesystemPermission.WRITE
        })
        fs = FileSystemService(PathValidator(self.workspace), permissions)
        self.service = BackupService(fs, self.root / "backups")

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        self.temp.cleanup()

    def test_snapshot_restore_and_safety_snapshot(self):
        snap = self.service.create_snapshot(self.db, "sample.txt")
        self.service.filesystem.write_file(
            "sample.txt", "version two", self.service._hash(b"version one"),
            agent_name="BackupService"
        )
        with self.assertRaises(BackupError):
            self.service.restore(self.db, snap["id"], confirm=False)
        result = self.service.restore(self.db, snap["id"], confirm=True)
        self.assertEqual((self.workspace / "sample.txt").read_text(encoding="utf-8"), "version one")
        self.assertEqual(result["safety_snapshot"]["sha256"], self.service._hash(b"version two"))
        self.assertEqual(len(self.service.list_snapshots(self.db)), 2)

    def test_deleted_file_can_be_restored(self):
        snap = self.service.create_snapshot(self.db, "sample.txt")
        (self.workspace / "sample.txt").unlink()
        result = self.service.restore(self.db, snap["id"], confirm=True)
        self.assertIsNone(result["safety_snapshot"])
        self.assertEqual((self.workspace / "sample.txt").read_text(encoding="utf-8"), "version one")

    def test_tampered_snapshot_is_rejected(self):
        snap = self.service.create_snapshot(self.db, "sample.txt")
        record = self.db.get(BackupSnapshot, snap["id"])
        (self.service.backup_root / record.backup_path).write_text("tampered", encoding="utf-8")
        with self.assertRaises(BackupError):
            self.service.restore(self.db, snap["id"], confirm=True)

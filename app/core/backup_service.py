import hashlib
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import DATA_DIR
from app.core.filesystem_service import FileSystemError, FileSystemService
from app.core.path_validator import PathValidationError
from app.database.models import BackupSnapshot


class BackupError(ValueError):
    """Raised when a backup or restore operation is invalid."""


class BackupService:
    """Create immutable text-file snapshots and restore them with a safety copy."""

    def __init__(self, filesystem: FileSystemService, backup_root: Path | None = None) -> None:
        self.filesystem = filesystem
        self.backup_root = (backup_root or DATA_DIR / "backups").resolve()
        self.backup_root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _hash(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    def create_snapshot(self, db: Session, relative_path: str, *, reason: str = "manual") -> dict[str, Any]:
        try:
            content = self.filesystem.read_file(relative_path, agent_name="BackupService")
            target = self.filesystem.validator.resolve_path(relative_path, must_exist=True)
        except (FileSystemError, PathValidationError) as exc:
            raise BackupError(str(exc)) from exc
        data = content.encode("utf-8")
        digest = self._hash(data)
        snapshot_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        destination = self.backup_root / f"{snapshot_id}_{digest[:12]}.bak"
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(mode="wb", dir=self.backup_root, prefix=".tmp_", delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, destination)
            temporary = None
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        record = BackupSnapshot(
            relative_path=target.relative_to(self.filesystem.validator.workspace_root).as_posix(),
            backup_path=destination.name, sha256=digest, size=len(data), reason=reason[:200],
        )
        try:
            db.add(record)
            db.commit()
            db.refresh(record)
        except Exception:
            db.rollback()
            destination.unlink(missing_ok=True)
            raise
        return self._serialize(record)

    @staticmethod
    def _serialize(record: BackupSnapshot) -> dict[str, Any]:
        return {
            "id": record.id, "relative_path": record.relative_path,
            "sha256": record.sha256, "size": record.size,
            "reason": record.reason, "created_at": record.created_at,
        }

    def list_snapshots(self, db: Session, relative_path: str | None = None) -> list[dict[str, Any]]:
        query = db.query(BackupSnapshot)
        if relative_path:
            query = query.filter(BackupSnapshot.relative_path == relative_path)
        records = query.order_by(BackupSnapshot.id.desc()).limit(500).all()
        return [self._serialize(item) for item in records]

    def restore(self, db: Session, snapshot_id: int, *, confirm: bool) -> dict[str, Any]:
        if not confirm:
            raise BackupError("Explicit confirmation is required to restore a snapshot.")
        record = db.get(BackupSnapshot, snapshot_id)
        if record is None:
            raise BackupError("Backup snapshot not found.")
        source = (self.backup_root / record.backup_path).resolve()
        if source.parent != self.backup_root or not source.is_file():
            raise BackupError("Backup file is missing or has an invalid path.")
        data = source.read_bytes()
        if self._hash(data) != record.sha256:
            raise BackupError("Backup integrity verification failed.")
        try:
            content = data.decode("utf-8")
            target = self.filesystem.validator.resolve_path(record.relative_path)
            if target.exists():
                current = self.filesystem.read_file(record.relative_path, agent_name="BackupService")
                current_hash = self._hash(current.encode("utf-8"))
                safety = self.create_snapshot(db, record.relative_path, reason=f"pre-restore:{snapshot_id}")
                result = self.filesystem.write_file(
                    record.relative_path, content, current_hash, agent_name="BackupService"
                )
            else:
                safety = None
                result = self.filesystem.create_file(
                    record.relative_path, content, agent_name="BackupService"
                )
        except (UnicodeDecodeError, FileSystemError, PathValidationError) as exc:
            raise BackupError(str(exc)) from exc
        return {"restored_snapshot_id": snapshot_id, "safety_snapshot": safety, "file": result}

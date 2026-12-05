from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.backup_service import BackupError, BackupService
from app.core.audit_service import AuditService
from app.core.filesystem_permissions import FilesystemPermission, PermissionManager
from app.core.filesystem_service import FileSystemService
from app.core.git_service import GitService, GitServiceError
from app.core.path_validator import PathValidator
from app.config.filesystem_config import WORKSPACE_ROOT
from app.database.db import get_db

router = APIRouter()
permissions = PermissionManager()
permissions.grant("BackupService", {FilesystemPermission.READ, FilesystemPermission.CREATE, FilesystemPermission.WRITE})
filesystem = FileSystemService(PathValidator(WORKSPACE_ROOT), permissions)
backup_service = BackupService(filesystem)
git_service = GitService()


class SnapshotRequest(BaseModel):
    relative_path: str = Field(min_length=1, max_length=500)
    reason: str = Field(default="manual", max_length=200)


class RestoreRequest(BaseModel):
    confirm: bool = False


@router.post("/backups", status_code=201)
def create_backup(request: SnapshotRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        result = backup_service.create_snapshot(db, request.relative_path, reason=request.reason)
        AuditService.record(db, event_type="backup.created", entity_type="backup_snapshot", entity_id=result["id"], details={"path": result["relative_path"], "sha256": result["sha256"], "size": result["size"]})
        return result
    except BackupError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/backups")
def list_backups(relative_path: str | None = Query(default=None, max_length=500), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return backup_service.list_snapshots(db, relative_path)


@router.post("/backups/{snapshot_id}/restore")
def restore_backup(snapshot_id: int, request: RestoreRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        result = backup_service.restore(db, snapshot_id, confirm=request.confirm)
        AuditService.record(db, event_type="backup.restored", entity_type="backup_snapshot", entity_id=snapshot_id, details={"path": result["file"].get("path", ""), "safety_snapshot_id": (result.get("safety_snapshot") or {}).get("id")})
        return result
    except BackupError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/git/status")
def git_status() -> dict[str, Any]:
    try:
        return git_service.status()
    except GitServiceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/git/diff")
def git_diff(path: str | None = Query(default=None, max_length=500)) -> dict[str, Any]:
    try:
        return git_service.diff(path)
    except GitServiceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

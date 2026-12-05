from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.code_artifact_service import CodeArtifactError, CodeArtifactService
from app.core.audit_service import AuditService
from app.core.execution_policy import ExecutionPolicy
from app.database.db import get_db

router = APIRouter()
artifact_service = CodeArtifactService.create_default()
execution_policy = ExecutionPolicy()


class ArtifactActionRequest(BaseModel):
    confirm: bool = False


class CodeArtifactCreate(BaseModel):
    relative_path: str = Field(min_length=1, max_length=500)
    content: str = Field(min_length=1, max_length=2 * 1024 * 1024)
    language: str = Field(default='text', min_length=1, max_length=40)
    task_id: int | None = Field(default=None, gt=0)


def _raise_artifact_error(exc: CodeArtifactError) -> None:
    status_code = 404 if 'not found' in str(exc).lower() else 409
    raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@router.post('/code-artifacts', status_code=201)
def create_code_artifact(request: CodeArtifactCreate, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        result = artifact_service.create_draft(db, relative_path=request.relative_path, content=request.content, language=request.language, task_id=request.task_id)
        AuditService.record(db, event_type="artifact.created", entity_type="code_artifact", entity_id=result["id"], details={"path": result["relative_path"], "sha256": result["sha256"]})
        return result
    except CodeArtifactError as exc:
        _raise_artifact_error(exc)


@router.post('/code-artifacts/import-task/{task_id}')
def import_task_code_artifacts(task_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        result = artifact_service.import_task_response(db, task_id)
        AuditService.record(db, event_type="artifact.imported", entity_type="task", entity_id=task_id, details={"count": result["count"], "artifact_ids": [item["id"] for item in result["artifacts"]]})
        return result
    except CodeArtifactError as exc:
        _raise_artifact_error(exc)


@router.get('/code-artifacts')
def list_code_artifacts(status: str | None = Query(default=None, pattern='^(draft|approved|saved|rejected)$'), task_id: int | None = Query(default=None, gt=0), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return artifact_service.list_artifacts(db, status=status, task_id=task_id)


@router.get('/code-artifacts/{artifact_id}')
def get_code_artifact(artifact_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        return artifact_service.get_artifact(db, artifact_id)
    except CodeArtifactError as exc:
        _raise_artifact_error(exc)


@router.post('/code-artifacts/{artifact_id}/approve')
def approve_code_artifact(artifact_id: int, request: ArtifactActionRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    if not request.confirm:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required to approve an artifact.")
    try:
        result = artifact_service.approve(db, artifact_id)
        AuditService.record(db, event_type="artifact.approved", entity_type="code_artifact", entity_id=artifact_id, details={"path": result["relative_path"], "sha256": result["sha256"]})
        return result
    except CodeArtifactError as exc:
        _raise_artifact_error(exc)


@router.post('/code-artifacts/{artifact_id}/reject')
def reject_code_artifact(artifact_id: int, request: ArtifactActionRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    if not request.confirm:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required to reject an artifact.")
    try:
        result = artifact_service.reject(db, artifact_id)
        AuditService.record(db, event_type="artifact.rejected", entity_type="code_artifact", entity_id=artifact_id)
        return result
    except CodeArtifactError as exc:
        _raise_artifact_error(exc)


@router.post('/code-artifacts/{artifact_id}/save')
def save_code_artifact(artifact_id: int, request: ArtifactActionRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    if not request.confirm:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required to save an artifact.")
    try:
        result = artifact_service.save(db, artifact_id)
        AuditService.record(db, event_type="artifact.saved", entity_type="code_artifact", entity_id=artifact_id, details={"path": result["relative_path"], "sha256": result["sha256"]})
        return result
    except CodeArtifactError as exc:
        _raise_artifact_error(exc)


@router.get('/execution/capabilities')
def get_execution_capabilities() -> dict[str, object]:
    return execution_policy.capabilities()

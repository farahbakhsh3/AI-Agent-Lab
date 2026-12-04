import hashlib
import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.config.filesystem_config import WORKSPACE_ROOT, MAX_WRITE_SIZE
from app.core.filesystem_permissions import FilesystemPermission, PermissionManager
from app.core.filesystem_service import FileSystemError, FileSystemService
from app.core.path_validator import PathValidationError, PathValidator
from app.database.models import CodeArtifact, Task, TaskExecution

ARTIFACT_SERVICE_AGENT = 'CodeArtifactService'


class CodeArtifactError(ValueError):
    '''Raised when a code artifact violates its lifecycle rules.'''


class CodeArtifactService:
    '''Manage code drafts, explicit approval, and safe workspace creation.'''

    def __init__(self, filesystem: FileSystemService, max_content_size: int = MAX_WRITE_SIZE) -> None:
        self.filesystem = filesystem
        self.max_content_size = max_content_size

    @classmethod
    def create_default(cls) -> 'CodeArtifactService':
        WORKSPACE_ROOT.mkdir(parents=True, exist_ok=True)
        validator = PathValidator(WORKSPACE_ROOT)
        permissions = PermissionManager()
        permissions.grant(ARTIFACT_SERVICE_AGENT, {FilesystemPermission.CREATE, FilesystemPermission.READ})
        return cls(FileSystemService(validator, permissions))

    @staticmethod
    def _digest(content: str) -> str:
        return hashlib.sha256(content.encode('utf-8')).hexdigest()

    @staticmethod
    def _serialize(artifact: CodeArtifact, include_content: bool = True) -> dict[str, Any]:
        result = {
            'id': artifact.id, 'task_id': artifact.task_id,
            'relative_path': artifact.relative_path, 'language': artifact.language,
            'sha256': artifact.sha256, 'status': artifact.status,
            'created_at': artifact.created_at, 'approved_at': artifact.approved_at,
            'saved_at': artifact.saved_at,
        }
        if include_content:
            result['content'] = artifact.content
        return result

    def create_draft(self, db: Session, *, relative_path: str, content: str, language: str = 'text', task_id: int | None = None) -> dict[str, Any]:
        if not isinstance(content, str) or not content:
            raise CodeArtifactError('Artifact content must not be empty.')
        if chr(0) in content:
            raise CodeArtifactError('Binary content is not supported.')
        if len(content.encode('utf-8')) > self.max_content_size:
            raise CodeArtifactError('Artifact exceeds the maximum allowed size.')
        if not isinstance(language, str) or not language.strip() or len(language) > 40:
            raise CodeArtifactError('Language must contain 1 to 40 characters.')
        try:
            self.filesystem.validator.resolve_path(relative_path)
        except PathValidationError as exc:
            raise CodeArtifactError(f'Invalid workspace path: {exc}') from exc
        if task_id is not None and db.get(Task, task_id) is None:
            raise CodeArtifactError('Task not found.')
        artifact = CodeArtifact(task_id=task_id, relative_path=relative_path,
                                language=language.strip().lower(), content=content,
                                sha256=self._digest(content), status='draft')
        db.add(artifact)
        db.commit()
        db.refresh(artifact)
        return self._serialize(artifact)

    def import_task_response(self, db: Session, task_id: int) -> dict[str, Any]:
        task = db.get(Task, task_id)
        if task is None:
            raise CodeArtifactError('Task not found.')
        execution = db.query(TaskExecution).filter(TaskExecution.task_id == task_id).first()
        if execution is None or not execution.result:
            raise CodeArtifactError('The task has no submitted response to import.')
        if db.query(CodeArtifact).filter(CodeArtifact.task_id == task_id).first() is not None:
            raise CodeArtifactError('Code artifacts have already been imported for this task.')
        pattern = re.compile(
            r"^FILE:[ \t]*(?P<path>[^\r\n]+)[ \t]*\r?\n" +
            r"\x60\x60\x60(?P<language>[^\r\n]*)\r?\n(?P<content>.*?)\r?\n\x60\x60\x60",
            flags=re.MULTILINE | re.DOTALL,
        )
        matches = list(pattern.finditer(execution.result))
        if not matches:
            raise CodeArtifactError('No FILE/path plus fenced-code blocks were found in the task response.')
        prepared: list[CodeArtifact] = []
        seen_paths: set[str] = set()
        for match in matches:
            relative_path = match.group('path').strip()
            content = match.group('content')
            language = match.group('language').strip() or 'text'
            if not content or chr(0) in content:
                raise CodeArtifactError(f'Empty or binary code block for {relative_path}.')
            if len(content.encode('utf-8')) > self.max_content_size:
                raise CodeArtifactError(f'Artifact exceeds the maximum size: {relative_path}.')
            try:
                validated = self.filesystem.validator.resolve_path(relative_path)
            except PathValidationError as exc:
                raise CodeArtifactError(f'Invalid path in response ({relative_path}): {exc}') from exc
            normalized_path = validated.relative_to(self.filesystem.validator.workspace_root).as_posix()
            key = normalized_path.casefold()
            if key in seen_paths:
                raise CodeArtifactError(f'Duplicate file path in response: {relative_path}.')
            seen_paths.add(key)
            prepared.append(CodeArtifact(
                task_id=task_id, relative_path=normalized_path, language=language[:40].lower(),
                content=content, sha256=self._digest(content), status='draft',
            ))
        for artifact in prepared:
            db.add(artifact)
        db.commit()
        for artifact in prepared:
            db.refresh(artifact)
        return {'task_id': task_id, 'count': len(prepared), 'artifacts': [self._serialize(item) for item in prepared]}
    def list_artifacts(self, db: Session, *, status: str | None = None, task_id: int | None = None) -> list[dict[str, Any]]:
        query = db.query(CodeArtifact)
        if status:
            query = query.filter(CodeArtifact.status == status)
        if task_id is not None:
            query = query.filter(CodeArtifact.task_id == task_id)
        items = query.order_by(CodeArtifact.id.desc()).limit(200).all()
        return [self._serialize(item, include_content=False) for item in items]

    def get_artifact(self, db: Session, artifact_id: int) -> dict[str, Any]:
        artifact = db.get(CodeArtifact, artifact_id)
        if artifact is None:
            raise CodeArtifactError('Code artifact not found.')
        return self._serialize(artifact)

    def approve(self, db: Session, artifact_id: int) -> dict[str, Any]:
        artifact = db.get(CodeArtifact, artifact_id)
        if artifact is None:
            raise CodeArtifactError('Code artifact not found.')
        if artifact.status != 'draft':
            raise CodeArtifactError('Only draft artifacts can be approved.')
        if self._digest(artifact.content) != artifact.sha256:
            raise CodeArtifactError('Artifact content integrity check failed.')
        artifact.status = 'approved'
        artifact.approved_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(artifact)
        return self._serialize(artifact)

    def reject(self, db: Session, artifact_id: int) -> dict[str, Any]:
        artifact = db.get(CodeArtifact, artifact_id)
        if artifact is None:
            raise CodeArtifactError('Code artifact not found.')
        if artifact.status not in {'draft', 'approved'}:
            raise CodeArtifactError('This artifact can no longer be rejected.')
        artifact.status = 'rejected'
        db.commit()
        db.refresh(artifact)
        return self._serialize(artifact, include_content=False)

    def _ensure_parent_directories(self, relative_path: str) -> None:
        parts = relative_path.replace(chr(92), '/').split('/')[:-1]
        current_parts: list[str] = []
        for part in parts:
            current_parts.append(part)
            directory_path = '/'.join(current_parts)
            try:
                self.filesystem.validator.resolve_path(directory_path, must_exist=True)
            except PathValidationError:
                try:
                    self.filesystem.create_directory(directory_path, agent_name=ARTIFACT_SERVICE_AGENT)
                except FileSystemError as exc:
                    raise CodeArtifactError(str(exc)) from exc

    def save(self, db: Session, artifact_id: int) -> dict[str, Any]:
        artifact = db.get(CodeArtifact, artifact_id)
        if artifact is None:
            raise CodeArtifactError('Code artifact not found.')
        if artifact.status != 'approved':
            raise CodeArtifactError('Explicit approval is required before saving.')
        if self._digest(artifact.content) != artifact.sha256:
            raise CodeArtifactError('Artifact content integrity check failed.')
        try:
            self._ensure_parent_directories(artifact.relative_path)
            try:
                result = self.filesystem.create_file(artifact.relative_path, artifact.content, agent_name=ARTIFACT_SERVICE_AGENT)
            except FileSystemError as create_error:
                # A retry after a database commit failure is safe only if bytes match exactly.
                try:
                    existing = self.filesystem.read_file(artifact.relative_path, agent_name=ARTIFACT_SERVICE_AGENT)
                except FileSystemError:
                    raise create_error
                if existing != artifact.content:
                    raise CodeArtifactError('A different file already exists at this path; it was not overwritten.') from create_error
                result = {'path': artifact.relative_path, 'status': 'already_exists_identical', 'sha256': artifact.sha256}
        except FileSystemError as exc:
            raise CodeArtifactError(str(exc)) from exc
        artifact.status = 'saved'
        artifact.saved_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(artifact)
        response = self._serialize(artifact, include_content=False)
        response['file'] = result
        return response

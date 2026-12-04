import tempfile
import unittest
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.code_artifact_service import CodeArtifactError, CodeArtifactService, ARTIFACT_SERVICE_AGENT
from app.core.filesystem_permissions import FilesystemPermission, PermissionManager
from app.core.filesystem_service import FileSystemService
from app.core.path_validator import PathValidator
from app.database.db import Base
from app.database.models import Task, TaskExecution


class CodeArtifactServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp_dir.name) / 'workspace'
        self.workspace.mkdir()
        self.engine = create_engine('sqlite:///:memory:')
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        permissions = PermissionManager()
        permissions.grant(ARTIFACT_SERVICE_AGENT, {FilesystemPermission.CREATE, FilesystemPermission.READ})
        filesystem = FileSystemService(PathValidator(self.workspace), permissions)
        self.service = CodeArtifactService(filesystem)
        self.db = self.Session()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        self.temp_dir.cleanup()

    def test_draft_is_not_written_until_approved_and_saved(self):
        draft = self.service.create_draft(self.db, relative_path='src/main.py', content='print(42)', language='python')
        self.assertEqual(draft['status'], 'draft')
        self.assertFalse((self.workspace / 'src' / 'main.py').exists())
        with self.assertRaises(CodeArtifactError):
            self.service.save(self.db, draft['id'])
        self.service.approve(self.db, draft['id'])
        saved = self.service.save(self.db, draft['id'])
        self.assertEqual(saved['status'], 'saved')
        self.assertEqual((self.workspace / 'src' / 'main.py').read_text(encoding='utf-8'), 'print(42)')

    def test_existing_different_file_is_never_overwritten(self):
        (self.workspace / 'main.py').write_text('safe = True', encoding='utf-8')
        draft = self.service.create_draft(self.db, relative_path='main.py', content='unsafe = True', language='python')
        self.service.approve(self.db, draft['id'])
        with self.assertRaises(CodeArtifactError):
            self.service.save(self.db, draft['id'])
        self.assertEqual((self.workspace / 'main.py').read_text(encoding='utf-8'), 'safe = True')

    def test_invalid_workspace_path_is_rejected(self):
        with self.assertRaises(CodeArtifactError):
            self.service.create_draft(self.db, relative_path='../outside.py', content='x = 1')

    def test_rejected_artifact_cannot_be_saved(self):
        draft = self.service.create_draft(self.db, relative_path='reject.py', content='x = 1')
        self.service.reject(self.db, draft['id'])
        with self.assertRaises(CodeArtifactError):
            self.service.save(self.db, draft['id'])

    def test_identical_existing_file_is_idempotent(self):
        (self.workspace / 'same.py').write_text('x = 1', encoding='utf-8')
        draft = self.service.create_draft(self.db, relative_path='same.py', content='x = 1')
        self.service.approve(self.db, draft['id'])
        saved = self.service.save(self.db, draft['id'])
        self.assertEqual(saved['file']['status'], 'already_exists_identical')

    def test_import_structured_files_from_task_response(self):
        task = Task(title='Generate files', description='', status='completed')
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        response = """Here are the files.

FILE: src/main.py
```python
print('hello')
```

FILE: README.md
```markdown
# Demo
```
"""
        self.db.add(TaskExecution(task_id=task.id, result=response))
        self.db.commit()

        imported = self.service.import_task_response(self.db, task.id)

        self.assertEqual(imported['count'], 2)
        self.assertEqual(imported['artifacts'][0]['status'], 'draft')
        self.assertEqual(imported['artifacts'][0]['relative_path'], 'src/main.py')
        self.assertFalse((self.workspace / 'src' / 'main.py').exists())

    def test_import_rejects_unsafe_file_path_without_partial_artifacts(self):
        task = Task(title='Unsafe files', description='', status='completed')
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        response = """FILE: safe.py
```python
print('safe')
```
FILE: ../outside.py
```python
print('unsafe')
```
"""
        self.db.add(TaskExecution(task_id=task.id, result=response))
        self.db.commit()

        with self.assertRaises(CodeArtifactError):
            self.service.import_task_response(self.db, task.id)

        self.assertEqual(self.service.list_artifacts(self.db), [])

    def test_task_response_cannot_be_imported_twice(self):
        task = Task(title='Import once', description='', status='completed')
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        response = """FILE: main.py
```python
print('once')
```
"""
        self.db.add(TaskExecution(task_id=task.id, result=response))
        self.db.commit()

        self.service.import_task_response(self.db, task.id)
        with self.assertRaises(CodeArtifactError):
            self.service.import_task_response(self.db, task.id)

    def test_binary_content_is_rejected(self):
        with self.assertRaises(CodeArtifactError):
            self.service.create_draft(self.db, relative_path='binary.bin', content='text' + chr(0) + 'binary')

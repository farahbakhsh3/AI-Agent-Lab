# Workspace Snapshots, Restore, and Git Inspection

## Scope

This phase adds:
- Immutable UTF-8 text-file snapshots stored under `data/backups/`, outside the workspace.
- SHA-256 integrity verification before restore.
- A safety snapshot of the current file before an overwrite restore.
- Restore of a deleted file when its parent directory still exists.
- Read-only Git status and diff inspection, scoped to `workspace/`.
- UI access through the "نسخه‌ها و Git" section.

## API

- `POST /api/v1/backups` — create a snapshot. JSON: `{"relative_path":"src/main.py","reason":"before-edit"}`
- `GET /api/v1/backups` — list recent snapshots. Optional `relative_path` query.
- `POST /api/v1/backups/{snapshot_id}/restore` — restore only with JSON `{"confirm":true}`.
- `GET /api/v1/git/status` — branch and workspace-only porcelain status.
- `GET /api/v1/git/diff` — diff of tracked workspace files against HEAD.
- `GET /api/v1/git/diff?path=src/main.py` — diff for one workspace-relative path.

## Safety boundaries

- Snapshot and restore accept only paths validated by the existing workspace PathValidator.
- Restore verifies the snapshot hash before using its contents.
- Existing file contents are captured in a new safety snapshot before restore.
- Git integration exposes only fixed, read-only status and diff commands. It does not expose arbitrary Git arguments, shell commands, commits, checkout, reset, clean, or push.
- Git diff does not include untracked files. They appear in status; stage them through normal Git tooling before their diff can be displayed.
- Git output is capped at 200 KB.
- Keep the FastAPI server bound to `127.0.0.1`. The application has no authentication; do not expose these endpoints to a network.

## Manual test

1. Start the application and open the "نسخه‌ها و Git" section.
2. Create a text file inside Workspace and create a Snapshot for it.
3. Change the file using a text editor.
4. Refresh the Git status and display its Diff. Confirm the changed lines appear.
5. Restore the earlier Snapshot and confirm the file content returns to its earlier version.
6. Confirm a new safety Snapshot was created for the content that existed immediately before restore.
7. Create a Snapshot, delete the file (but leave its parent directory), then restore it. Confirm the file is recreated.
8. Try a path such as `../outside.txt`; the API must reject it.
9. Tamper with a backup file under `data/backups/` in a disposable test environment. Restore must fail the SHA-256 check.
10. Confirm Git UI cannot perform any write operation.

## Automated tests

Run on Windows from the project root:

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

Git integration tests require Git for Windows to be installed and available on PATH.

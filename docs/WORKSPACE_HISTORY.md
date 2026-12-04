# Workspace History, Backups, and Restore

## Scope
- Git integration is read-only: branch name, workspace status, and tracked-file diff.
- Git commands are fixed argument lists. No shell is used and no arbitrary Git command is accepted.
- Snapshots store UTF-8 text file bytes outside the workspace under the application data directory.
- Snapshot metadata is stored in SQLite with SHA-256 and size.
- Restore requires explicit confirmation, verifies the snapshot hash, creates a safety snapshot of the current file, and then performs a compare-and-swap write using the current file hash.

## API
- `GET /api/v1/git/status`
- `GET /api/v1/git/diff?path=relative/file.py`
- `POST /api/v1/backups` with `relative_path` and optional `reason`
- `GET /api/v1/backups`
- `POST /api/v1/backups/{snapshot_id}/restore` with `{"confirm": true}`

## Limitations
- Diff currently reports changes to tracked files; untracked file contents are not represented in Git diff.
- Restore only replaces an existing UTF-8 text file. It does not recreate deleted files or remove files.
- There is no retention/rotation policy yet. The listing endpoint returns the newest 500 snapshots.
- The application has no authentication. Bind the server to 127.0.0.1 and do not expose these endpoints to a network.
- This is not a full Git commit/branch/checkout workflow. It does not stage, commit, reset, checkout, or push.

# Workspace History, Backups, and Restore

## Scope
- Git integration is read-only: branch name, workspace status, and tracked-file diff against HEAD.
- Git commands use fixed argument lists, no shell, and no caller-supplied command or option strings.
- Snapshots store UTF-8 text file bytes outside the workspace under `data/backups/`.
- Snapshot metadata is stored in SQLite with SHA-256 and size.
- Restore requires explicit confirmation and verifies the snapshot hash.
- When the target exists, restore first creates a safety snapshot and then uses the current file hash for compare-and-swap writing.
- When the target file has been deleted but its parent directory still exists, restore recreates it from the verified snapshot.

## API
- `GET /api/v1/git/status`
- `GET /api/v1/git/diff?path=relative/file.py`
- `POST /api/v1/backups` with `relative_path` and optional `reason`
- `GET /api/v1/backups`
- `POST /api/v1/backups/{snapshot_id}/restore` with `{"confirm": true}`

## Limitations
- Diff reports tracked files only. Untracked files appear in status but are not included in Git diff until staged.
- Restore recreates a deleted file only when its parent directory still exists.
- Only UTF-8 text files supported by the existing FileSystemService can be snapshotted.
- There is no retention/rotation policy yet. The listing endpoint returns the newest 500 snapshots.
- The application has no authentication. Bind the server to 127.0.0.1 and do not expose these endpoints to a network.
- This is not a full Git commit/branch/checkout workflow. It does not stage, commit, reset, checkout, clean, or push.

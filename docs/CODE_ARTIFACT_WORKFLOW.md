# Stage 8-A: Code artifact workflow

## Workflow

1. Create a task and select the Developer agent.
2. Copy the generated prompt into the Manual Cloud Bridge.
3. The Developer response must label each complete file with a FILE: relative/path line followed by a fenced code block.
4. Submit the complete response to the task.
5. Open the Code and Files section and enter the task ID in the import control.
6. Inspect each imported draft and its SHA-256 digest. Imported files are not written to Workspace.
7. Approve or reject each file individually.
8. Save an approved file. Parent directories are created inside Workspace as needed. Existing files are never overwritten.

## Artifact lifecycle

- draft: stored in SQLite only; not written to Workspace.
- approved: explicitly approved by the user; still not written to Workspace.
- saved: written to Workspace through FileSystemService.
- rejected: cannot be saved.

Code execution is separate and remains disabled. Saving source code does not execute it.

## Current limitations

- The application currently has no user authentication. The approval controls are explicit UI actions, not a security boundary against another process or person who can call the local API.
- Keep the development server bound to 127.0.0.1. Do not expose the API to a network until authentication and CSRF protections exist.
- File-level diffs, backup, rollback, and editing saved artifacts are deferred to the Git/Diff/Backup stage.
- The manual response importer accepts only the documented FILE/path plus fenced-code-block format.

# Audit Log and Security Notes

## Scope

Stage 10 introduces an append-only audit event store for selected successful, security-relevant operations:

- Code artifact creation and task-response import
- Code artifact approval, rejection, and save
- Workspace snapshot creation and restore

The API exposes read-only access through GET /api/v1/audit-events.

## Query parameters

- limit: 1–500; default 100
- offset: non-negative; default 0
- event_type: optional exact event name, for example artifact.approved
- entity_type: optional exact entity name, for example code_artifact

Events are returned newest first. The API does not expose update or delete operations.

## Event data

Each event contains an event ID, event type, entity type and ID, actor label, JSON details, and timestamp. Details are deliberately limited to operational metadata such as a workspace-relative path, SHA-256 digest, byte count, and related record IDs. Source code, task prompts, model responses, credentials, and file contents must not be copied into audit details.

The current actor label is local_user_unverified. This is intentionally not presented as an authenticated identity: the application does not yet have user login or session authentication. A local API caller could also invoke these endpoints directly.

## Integrity and limitations

- The application provides no audit update/delete endpoint, but this is not tamper-proof storage against a user who can directly modify the SQLite database or application files.
- Audit events are recorded after the underlying service operation succeeds. A database failure while writing the audit event can therefore occur after the business action has already completed.
- Failed operations and general API access are not comprehensively logged yet.
- The audit log is not a replacement for authentication, authorization, OS-level file protection, or secure remote deployment.
- Keep the server bound to 127.0.0.1 and do not expose it to a network.

## Manual checks

1. Approve a draft artifact and query /api/v1/audit-events?event_type=artifact.approved.
2. Reject a draft and query /api/v1/audit-events?entity_type=code_artifact.
3. Create a workspace snapshot and query /api/v1/audit-events?event_type=backup.created.
4. Verify that event details contain metadata only, not the file content.
5. Verify that unsupported methods such as DELETE /api/v1/audit-events are not registered.
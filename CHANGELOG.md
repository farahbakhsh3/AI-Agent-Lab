# Changelog

All notable project changes are recorded here. This file tracks implementation milestones and user-visible changes; it does not imply that every feature described in an open pull request is already available on the default branch.

The project is under active development and does not yet follow a formal semantic-versioning release process. The application currently reports version `0.1.0`.

## [Unreleased]

### Added in merged PR #5

- Added persistent snapshots for supported UTF-8 text files in the workspace.
- Added SHA-256 integrity verification for stored snapshots.
- Added explicit-confirmation restore workflow.
- Added automatic safety snapshot of the current file before restore.
- Added restore support for a deleted file when its parent directory still exists.
- Added SQLite metadata for backup path, size, reason, digest, and creation time.
- Added read-only Git branch and workspace status inspection.
- Added tracked-file Git diff inspection scoped to `workspace/`.
- Restricted Git invocation to fixed arguments, disabled shell execution, added a timeout and bounded diff output.
- Added a web UI section for snapshot creation/listing/restoration and Git status/diff.
- Added automated tests for snapshot creation, restore confirmation, safety snapshots, integrity checks, deleted-file restore, Git diff scoping, and path validation.
- Added detailed workspace backup and Git documentation.

**PR #5 validation status:** tests were added, but passing results have not been confirmed in the target Windows environment.

### Previously implemented

- Added code-artifact lifecycle: draft, approved, saved, and rejected.
- Added import of Developer output using the `FILE: relative/path` plus fenced-code-block format.
- Added artifact preview, explicit approval/rejection, and save to Workspace.
- Prevented silent overwrite of existing files during artifact save.
- Added a fail-closed execution capability policy. Generated code execution remains disabled.
- Added documentation for code artifact review and Windows-native execution security requirements.
- Added workspace filesystem management with path validation, hidden-file restrictions, text-only handling, bounded file sizes, directory-tree limits, and agent-level permissions.
- Added hash-checked file updates to reduce accidental overwrites of concurrent changes.
- Added global, project, and agent-scoped memory records with task-context retrieval.
- Added basic agent registry and task orchestration.
- Added the Manual Cloud Bridge for preparing prompts and receiving user-submitted cloud AI responses.
- Added the FastAPI application, SQLite persistence, and browser-based interface.

## Added in merged PR #6 — Stage 10

- Added persistent audit events for successful artifact creation/import/approval/rejection/save and backup creation/restore.
- Added a read-only, paginated audit-event API.
- Added bounded JSON metadata; audit records omit source contents and secret values by design.
- Removed the local SQLite database from version control and added ignore rules for runtime databases and backup snapshots.
- Audit actor attribution remains `local_user_unverified` until real user authentication exists.

## Added in merged PR #7 — Stage 11

- Added persistent workflow and ordered step records.
- Added sequential manual handoffs across 2–8 registered agents.
- Each agent receives a role-specific prompt and previous agents' responses as untrusted context.
- Added API endpoints to create, inspect, and advance workflows.
- Added a Persian web UI for workflow creation, prompt copying, response submission, and progress display.
- No external model API calls, paid fallback, local LLM, or code execution were added.
- Added service tests for sequencing, context propagation, invalid agents, duplicate workflows, and response validation.

## Added in merged PR #8 — Stage 12A (Groq provider adapter)

- Added an optional Groq chat-completions adapter using the provider's OpenAI-compatible endpoint.
- Restricted selectable models to `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, and `qwen/qwen3.8-27b`.
- Added provider status and generation endpoints.
- Added a workflow UI action that fills the current response editor; users must review and explicitly submit the response to advance the workflow.
- Provider settings and API keys are loaded from separate JSON files; the real secrets file is git-ignored and keys are not stored in SQLite or returned.
- No automatic retries, model switching, provider fallback, or paid fallback are performed. HTTP 429 is surfaced to the user.
- Added mocked adapter and JSON configuration tests. The full suite must be rerun on the latest merged revision in the target Windows environment.
- The application cannot verify the account billing tier; the user must keep the provider account on its Free plan to meet the zero-spend requirement.

## Development milestones

The following milestones summarize the project's implementation sequence. They are not separate versioned releases.

| Milestone | Scope | Status |
|---|---|---|
| 1 | Python environment and project skeleton | Completed |
| 2 | FastAPI, database, and application core | Completed |
| 3 | Basic agent registry and orchestrator foundation | Completed |
| 4 | Planner, Architect, and Developer role definitions | Basic foundation completed |
| 5 | Web UI and manual task interaction | Completed for current scope |
| 6 | Persistent memory foundation | Completed for current scope |
| 7 | Workspace File System Manager and permissions | Completed |
| 8-A | Code artifact generation/import, review, approval, and save | Completed |
| 8-B | Windows-native execution security foundation and fail-closed policy | Foundation/documentation completed; sandbox not implemented |
| 9 | Git inspection, snapshots, backup, and restore | Merged in PR #5 |
| 10 | Stronger approval, audit, and security controls | Merged in PR #6 |
| 11 | Sequential manual multi-agent orchestration | Merged in PR #7 |
| 12A | Initial free cloud model adapter (Groq) | Merged in PR #8; latest full-suite Windows validation pending |
| 12B | Additional free providers and unified model selection | Implemented on development branch; validation and merge pending |
| 13 | Tools, skills, plugins, and MCP integrations | Planned |

## Added in development branch — Stage 12B (unified free providers)\n\n- Added a provider catalog and generic generation endpoint for explicit provider selection.\n- Added a Google Gemini adapter restricted to the documented free-tier model `gemini-3.8-flash`.\n- Added separate provider configuration and secret entries in JSON.\n- Added a UI selector for provider and model; Manual Cloud Bridge remains available.\n- No automatic retry, provider failover, or paid fallback is performed.\n- Added mocked Gemini adapter tests; they have not yet been run in the target Windows environment.\n- Free-tier availability and quota remain controlled by the provider account and can change.\n\n## Important behavior and compatibility notes

- No local language model is required by the core workflow.
- The Manual Cloud Bridge does not make API calls to a model provider.
- No paid API fallback is intended.
- Generated code is not executed by the application.
- Docker and WSL2 are not required by the current design.
- The application should remain bound to `127.0.0.1` until user authentication and network security controls are implemented.
- The default database is `data/ai_agent_lab.db`; backup metadata is stored in SQLite and snapshot contents are stored separately under `data/backups/` in PR #5.

## How to maintain this file

For each meaningful change, add an entry under `[Unreleased]` or create a dated/versioned section when an actual release is made. Record:
- Added capabilities.
- Changed behavior or API contracts.
- Fixed defects.
- Security-relevant changes and limitations.
- Migration or compatibility notes.
- Test status, distinguishing tests added from tests actually executed and passed.

Do not record a feature as released merely because code has been committed to a development branch or an open pull request.

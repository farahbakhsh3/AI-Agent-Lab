# AI Agent Lab

A modular, self-hosted AI-agent workspace built with **Python 3.12, FastAPI, SQLAlchemy, SQLite, and a lightweight HTML/CSS/JavaScript frontend**.

AI Agent Lab is designed to manage agent definitions, prepare tasks, preserve reusable project knowledge, review AI-generated files, and manage workspace changes. Its primary operating mode is a **Manual Cloud Bridge**: the application prepares a structured prompt, the user sends it to a cloud AI service (for example, ChatGPT Free) outside the application, and then pastes the response back. This keeps the core workflow independent of paid API access and avoids requiring a local language model.

> **Project status:** Active development. The repository includes the workspace backup/Git-inspection work (PR [#5](https://github.com/farahbakhsh3/AI-Agent-Lab/pull/5)), audit/security hardening (PR [#6](https://github.com/farahbakhsh3/AI-Agent-Lab/pull/6)), and sequential multi-agent workflows (PR [#7](https://github.com/farahbakhsh3/AI-Agent-Lab/pull/7)). The current development branch adds unified optional Groq and Gemini provider support; see [CHANGELOG.md](CHANGELOG.md). Read [CHANGELOG.md](CHANGELOG.md) for the implementation history and current roadmap.

---

## Contents

- [Project goals](#project-goals)
- [Design principles](#design-principles)
- [Current capabilities](#current-capabilities)
- [Architecture](#architecture)
- [Repository layout](#repository-layout)
- [Requirements](#requirements)
- [Installation](#installation)
- [Run the application](#run-the-application)
- [Manual Cloud Bridge workflow](#manual-cloud-bridge-workflow)
- [API overview](#api-overview)
- [Workspace and filesystem boundaries](#workspace-and-filesystem-boundaries)
- [Code review and execution safety](#code-review-and-execution-safety)
- [Backups, restore, and Git inspection](#backups-restore-and-git-inspection)
- [Database and application data](#database-and-application-data)
- [Testing](#testing)
- [Security notes](#security-notes)
- [Known limitations](#known-limitations)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

## Project goals

The project aims to provide a controlled environment in which AI agents can help with software and project work while the user retains control over external AI access and changes to local files.

Long-term goals:

1. Provide a modular agent architecture with clear responsibilities.
2. Support free cloud AI workflows without requiring a paid API or local LLM.
3. Preserve reusable knowledge at global, project, and agent scopes.
4. Let agents propose complete files without writing them directly to the workspace.
5. Require explicit review and approval before generated files are saved.
6. Restrict filesystem access to a dedicated workspace.
7. Provide file snapshots, change inspection, and recoverable updates.
8. Add a Windows-native isolated execution backend only after its security boundary is verified.
9. Extend the system with model adapters, tools, skills, plugins, and MCP integrations in later phases.

The zero-cost objective applies to the core workflow: Manual Cloud Bridge does not call a model API. Optional future provider integrations must remain disabled unless explicitly configured and must stop when a free quota is exhausted. No paid fallback should occur automatically.

## Design principles

- **Human approval:** generated content is a proposal, not an instruction to modify the user's project.
- **Fail closed:** code execution remains unavailable unless a real operating-system isolation boundary has been implemented and validated.
- **Workspace confinement:** filesystem operations are restricted to the configured workspace.
- **No silent overwrite:** file creation refuses to replace an existing file; updates use a SHA-256 compare-and-swap check.
- **Explicit capabilities:** permissions and supported operations are defined rather than inferred from an agent's role.
- **Small, testable modules:** API routes, services, agents, providers, persistence, and UI are separated.
- **No Docker or WSL2 dependency:** the planned execution isolation is Windows-native. This does not mean an execution sandbox already exists.

## Current capabilities

The table describes the repository state represented by this branch. Items marked as development work are not part of the default branch until their pull request is merged.

| Area | Current status | Details |
|---|---|---|
| FastAPI application | Implemented | API under `/api/v1`, Swagger/OpenAPI documentation, health endpoint |
| Agent registry | Foundation implemented | Registers and describes agent objects; not a distributed or autonomous multi-agent runtime |
| Agent roles | Basic definitions | Planner, Architect, and Developer agent classes |
| Task workflow | Implemented | Prepare a task prompt, wait for an external response, store the response |
| Manual Cloud Bridge | Implemented | Copy prompt to an external cloud assistant and paste the answer back |
| Memory | Implemented foundation | Global, project, and agent-scoped records with simple token-overlap retrieval |
| Filesystem manager | Implemented | Workspace-confined text file and directory operations with path validation and permissions |
| Code artifact workflow | Implemented | Import, preview, approve/reject, and save generated files |
| Code execution | **Disabled** | Fail-closed capability policy; no generated code is launched |
| Git status and diff | Implemented | Read-only workspace-scoped inspection |
| Snapshot backup and restore | Implemented | UTF-8 text snapshots, hash verification, safety snapshot before restore |
| Audit log | Stage 10 | Append-only event records for selected artifact and backup actions; actor is not authenticated |
| Full Git workflow | Not implemented | No application-driven stage, commit, branch, checkout, reset, or push |
| Windows execution sandbox | Planned | Requires OS-level isolation and adversarial validation |
| Model/API adapters | Implemented on this branch | Groq and Gemini adapters with explicit model allowlists, JSON configuration, and no automatic fallback |
| Skills, tools, plugins, MCP | Planned | Extension architecture is a future milestone |

## Architecture

The application follows a layered structure:

1. **Frontend:** static HTML, CSS, and JavaScript. It communicates with the backend over HTTP.
2. **API layer:** FastAPI routers validate requests and expose task, memory, artifact, filesystem-related, backup, and Git-inspection operations.
3. **Core services:** orchestration, agent registry, memory retrieval, filesystem access, artifact lifecycle, backup management, Git inspection, and execution policy.
4. **Agent layer:** role-specific agent definitions provide metadata and responsibilities.
5. **Provider layer:** Manual Cloud Bridge remains available. Optional Groq and Gemini adapters can send the current multi-agent step prompt to an explicitly selected provider; the user reviews the response before submitting it to the workflow.
6. **Persistence:** SQLAlchemy models backed by SQLite store tasks, task executions, memories, code artifacts, and backup metadata.
7. **Workspace:** a dedicated directory for files that the application is permitted to manage.

### Request flow

```text
User
 |
 v
Web UI
 |
 v
FastAPI routes
 |
 v
Orchestrator ---- Agent Registry
 |                      |
 |                      v
 |                 Agent definition
 v
Manual Cloud Provider
 |
 v
Prompt shown to user
 |
 |  User copies prompt to an external AI service
 |  User pastes the external response back
 v
Task response stored in SQLite
 |
 v
Code Artifact Importer (Developer output)
 |
 v
Draft -> Review -> Approve / Reject -> Save
 |
 v
Workspace File System Manager
```

The backup and Git-inspection services are separate from the task-generation path. Git integration is read-only. Snapshot restore is an explicit user action and uses the filesystem service to update a workspace file.

## Repository layout

```text
AI-Agent-Lab/
├── app/
│   ├── agents/          # Base agent and role-specific agent definitions
│   ├── api/             # FastAPI route modules
│   ├── config/          # Workspace and filesystem configuration
│   ├── core/            # Orchestration and application services
│   ├── database/        # SQLAlchemy models, DB setup, migrations
│   ├── providers/       # Manual Cloud Bridge prompt provider
│   ├── main.py          # FastAPI application and router registration
│   └── requirements.txt
├── data/                # SQLite database and backup data
├── docs/                # Detailed workflow and security documentation
├── frontend/            # Static web interface
├── tests/               # Unit and service tests
├── workspace/           # Managed project files (created/used at runtime)
├── README.md
├── CHANGELOG.md
└── LICENSE
```

Important documentation:

- [Code artifact workflow](docs/CODE_ARTIFACT_WORKFLOW.md)
- [Windows execution security plan](docs/WINDOWS_EXECUTION_SECURITY.md)
- [Workspace backup and Git inspection](docs/WORKSPACE_BACKUP_GIT.md)
- [Workspace history](docs/WORKSPACE_HISTORY.md)
- [Audit log and security notes](docs/AUDIT_LOG_SECURITY.md)
- [Multi-agent workflows](docs/MULTI_AGENT_WORKFLOWS.md)

## Requirements

- Windows is the primary target environment for the current development workflow.
- Python 3.12.
- Git for Windows, available on `PATH`, for Git status/diff features and Git integration tests.
- Internet access is needed only for the user's chosen external cloud AI service or to install Python dependencies.
- No local LLM is required.
- Docker and WSL2 are not required.
- A virtual environment is recommended.

Python packages are listed in [app/requirements.txt](app/requirements.txt), including FastAPI, Uvicorn, Pydantic, SQLAlchemy, pytest, and HTTPX.

## Installation

Open PowerShell in the repository root:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r app/requirements.txt
```

If PowerShell blocks activation, use the Python executable inside the environment directly:

```powershell
.venv\Scripts\python.exe -m pip install -r app/requirements.txt
```

## Run the application

From the repository root:

```powershell
.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open:

- Web UI: http://127.0.0.1:8000/
- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI schema: http://127.0.0.1:8000/openapi.json
- Health check: http://127.0.0.1:8000/health

The application creates the SQLite database directory and tables during startup. Keep the server bound to `127.0.0.1`; do not expose it to a LAN or the public internet because authentication and CSRF protections are not implemented.

## Manual Cloud Bridge workflow

1. Start the application and open the web UI.
2. Create a task and choose an available agent (Planner, Architect, or Developer).
3. Copy the generated prompt.
4. Open a cloud AI service separately. Paste the prompt and request the response there.
5. Copy the complete response back into the task response field in AI Agent Lab.
6. Submit the response. The application stores it and marks the task completed.
7. For Developer responses, import files using the documented `FILE: relative/path` followed immediately by a fenced code block format.
8. Review each imported file. Approve or reject it explicitly.
9. Save only approved files to the workspace.

AI Agent Lab does not automatically access the external chat session, does not send prompts to the provider, and does not verify claims made by the external model. The user controls that interaction.

### Optional free cloud providers

The multi-agent workflow can use the Manual Cloud Bridge or an explicitly configured API provider. The current development increment adds a unified provider/model selector for Groq and Google Gemini. Both API adapters are optional; the manual copy/paste path remains available without API credentials.

Configure providers in the repository-root `config/providers.json`. Store API keys separately in the local, git-ignored `config/secrets.json` file by copying `config/secrets.example.json`. Never commit or share the real secrets file. Restart the application after changing either JSON file.

Example `config/providers.json`:

```json
{
  "default_provider": "groq",
  "providers": {
    "groq": {"enabled": true, "model": "openai/gpt-oss-20b", "timeout_seconds": 60},
    "gemini": {"enabled": false, "model": "gemini-3.8-flash", "timeout_seconds": 60}
  }
}
```

Example `config/secrets.json`:

```json
{
  "providers": {
    "groq": {"api_key": "your-groq-api-key"},
    "gemini": {"api_key": "your-google-ai-studio-api-key"}
  }
}
```

The API exposes `GET /api/v1/providers` to list enabled/configured providers and their allowlisted models, plus `POST /api/v1/providers/{provider_name}/generate` for one-shot generation. Legacy Groq routes remain available. Provider/model selection is explicit; there is no automatic failover, retry, or paid fallback. HTTP 429 is returned without changing the multi-agent workflow state.

Current model allowlists:
- Groq: `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`.
- Google Gemini: `gemini-3.8-flash`.

**Zero-spend requirement:** a model allowlist does not prove that the user's provider account is on a free billing tier. Use only a provider's documented free tier, do not upgrade or attach billing, and verify the current account quota before enabling a provider. The application cannot enforce account billing status. Provider quotas and model availability can change. Gemini's free-tier API use may be subject to Google's data-use terms; review them before sending private source code or confidential data. The workflow UI places generated text in the response editor and never advances a step until the user reviews and submits it.

## API overview

The API prefix is `/api/v1`. Swagger at `/docs` is the authoritative live schema for the running version.

### Agents and tasks

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/agents` | List registered agents |
| GET | `/api/v1/agents/{agent_name}` | Get agent information |
| POST | `/api/v1/tasks` | Create a task and prepare a manual prompt |
| GET | `/api/v1/tasks` | List tasks |
| GET | `/api/v1/tasks/{task_id}` | Get task and execution details |
| POST | `/api/v1/tasks/{task_id}/response` | Submit the external AI response |

### Cloud provider

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/providers` | List providers, configuration status, and allowlisted models |
| POST | `/api/v1/providers/{provider_name}/generate` | Generate one response using the selected provider and allowlisted model |
| GET | `/api/v1/providers/groq/status` | Backward-compatible Groq status endpoint |
| POST | `/api/v1/providers/groq/generate` | Backward-compatible Groq generation endpoint |

### Memory

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/memory` | Create a memory record |
| GET | `/api/v1/memory` | List/search memories; supports scope and filters |
| PUT | `/api/v1/memory/{memory_id}` | Update a memory |
| DELETE | `/api/v1/memory/{memory_id}` | Delete a memory |

Memory scopes: `global`, `project`, and `agent`. Retrieval is currently a simple token-overlap ranking method, not embedding-based semantic search.

### Code artifacts and execution policy

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/code-artifacts` | Create a draft artifact |
| POST | `/api/v1/code-artifacts/import-task/{task_id}` | Import Developer files from a stored task response |
| GET | `/api/v1/code-artifacts` | List artifacts |
| GET | `/api/v1/code-artifacts/{artifact_id}` | Get an artifact |
| POST | `/api/v1/code-artifacts/{artifact_id}/approve` | Approve a draft |
| POST | `/api/v1/code-artifacts/{artifact_id}/reject` | Reject a draft |
| POST | `/api/v1/code-artifacts/{artifact_id}/save` | Save an approved artifact to Workspace |
| GET | `/api/v1/execution/capabilities` | Report execution availability (currently disabled) |

### Backups and Git inspection

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/backups` | Create a workspace text-file snapshot |
| GET | `/api/v1/backups` | List recent snapshots |
| POST | `/api/v1/backups/{snapshot_id}/restore` | Restore a snapshot with explicit confirmation |
| GET | `/api/v1/git/status` | Read-only branch and workspace status |
| GET | `/api/v1/git/diff` | Read-only diff for tracked workspace files |

### Audit log (Stage 10)

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/audit-events` | Read audit events; supports bounded pagination and event/entity filters |

### Multi-agent workflows (Stage 11)

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/workflows` | Start a sequential workflow for an existing task with 2–8 unique registered agents |
| GET | `/api/v1/workflows/{workflow_id}` | Retrieve workflow state, ordered steps, prompts, and submitted responses |
| POST | `/api/v1/workflows/{workflow_id}/response` | Submit the current agent response and prepare the next agent prompt |

The workflow uses the Manual Cloud Bridge. It does not call external model APIs or run agents autonomously. Each response is supplied by the user after using a cloud assistant. Previous step outputs are included as untrusted context for the next agent.

The audit log records successful code-artifact create/import/approve/reject/save actions and backup create/restore actions. Records are append-only through the exposed API; no update/delete endpoint is provided. Event details intentionally omit source contents and secrets. Because user authentication is not implemented, the actor field is `local_user_unverified`: it identifies the local UI/API context, **not a verified human identity**.

## Workspace and filesystem boundaries

The File System Manager is designed to confine managed file operations to the configured `workspace/` directory.

Current configured limits include:

- Maximum read size: 2 MiB.
- Maximum write size: 2 MiB.
- Maximum directory-tree depth: 8.
- Maximum directory-tree entries: 1,000.
- Hidden files: disallowed.
- Binary files: disallowed.
- File execution: disallowed.
- Path validation is used to reject paths outside the workspace and unsafe path forms.
- Operations require explicit agent permissions. Permissions are maintained by the current in-process permission manager.

The filesystem service supports controlled directory listing/tree inspection, file reads and metadata, directory creation, file creation, and hash-checked updates. File creation does not overwrite an existing file. Updating an existing file requires the caller to provide its expected SHA-256 digest.

These controls reduce accidental access and modification; they are not a complete security boundary against a hostile local process running as the same Windows user.

## Code review and execution safety

Generated source code is treated as untrusted input.

The artifact lifecycle is:

`draft -> approved -> saved`

or

`draft -> rejected`

- Importing creates a database draft; it does not write the file to Workspace.
- Approval is an explicit user action.
- Rejected artifacts cannot be saved.
- Saving requires approval and uses the filesystem service.
- Existing files are not silently overwritten.
- Saving a source file does not run it.

### Execution is intentionally disabled

The current execution policy is fail-closed. No generated code is run through Python `eval`, `exec`, PowerShell, CMD, or a process launcher. A timeout by itself is not a sandbox.

Before execution can be enabled, the project requires a Windows-native OS-level isolation design, including a restricted execution identity or AppContainer, restrictive ACLs, default-deny networking, Job Object resource limits, process-tree termination, disposable run directories, and adversarial security tests. If those controls cannot be reliably established, execution must remain disabled.

The design does not require Docker or WSL2.

## Backups, restore, and Git inspection

The merged PR #5 implementation provides:

- Snapshots of supported UTF-8 text files stored outside Workspace under `data/backups/`.
- SQLite metadata including path, size, reason, timestamp, and SHA-256.
- Hash verification before restoring a snapshot.
- Explicit confirmation before restore.
- A safety snapshot of the current file before it is replaced.
- Restore of a deleted file when its parent directory still exists.
- Read-only Git branch/status and tracked-file diff inspection scoped to `workspace/`.
- Fixed Git arguments, no shell, a timeout, output limits, and no exposed mutating Git commands.

Important limits:

- Git diff does not show untracked file contents. Untracked files appear in status; stage them using normal Git tooling if you need Git to include them in a diff.
- Restore supports the text-file constraints of the filesystem service.
- Snapshot retention/rotation is not yet implemented; the list endpoint returns at most the newest 500 records.
- This is not a complete Git client. The application does not stage, commit, branch, checkout, reset, clean, or push.

See [docs/WORKSPACE_BACKUP_GIT.md](docs/WORKSPACE_BACKUP_GIT.md) for API examples and manual checks.

## Database and application data

The default SQLite database is:

`data/ai_agent_lab.db`

It stores application records such as tasks, task executions, memories, code artifacts, and backup metadata. Snapshot file contents are stored separately under `data/backups/`.

Back up the database and backup directory together if you need to preserve the application's task history and restore points. Do not commit private project content, credentials, API tokens, or personal data into the repository.

Database schema creation and the currently defined additive migration are performed during application startup. For production use, a formal migration system and tested backup/restore procedure are still recommended.

## Testing

Run the complete unittest suite from the repository root:

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

Some Git integration tests require Git for Windows on `PATH`. Tests should be run on the target Windows environment before merging a pull request. Do not interpret the existence of test files as proof that the tests have passed.

## Security notes

- Bind the development server to `127.0.0.1`.
- Do not expose the current API to a network: authentication, authorization for human users, and CSRF protections are not implemented.
- Do not place secrets in memory entries, task prompts, generated artifacts, or the workspace unless you understand the storage and access implications.
- Treat all external model output as untrusted.
- Keep generated-code execution disabled.
- Review every proposed file before approval and save.
- Back up `data/ai_agent_lab.db` and `data/backups/` together.
- The current filesystem permission manager is application-level control, not a Windows security sandbox.

## Known limitations

1. The Manual Cloud Bridge requires the user to copy prompts and paste responses manually.
2. The current agent registry and role definitions are not yet a full autonomous multi-agent execution engine.
3. Provider selection is explicit. Dynamic model routing, automatic delegation, and multi-provider failover are not implemented.
4. Memory retrieval uses token overlap, not vector embeddings or a dedicated semantic search engine.
5. There is no human-user authentication or network-safe deployment configuration.
6. Generated code cannot be executed by the application.
7. Git support is read-only and limited to status and diff.
8. Backup support is limited to UTF-8 text files and has no automatic retention policy.
9. The filesystem layer does not provide a complete defense against all local same-user or time-of-check/time-of-use attacks.
10. Windows-native sandboxing, adversarial validation, and controlled execution are not complete.

## Roadmap

The roadmap is intentionally incremental:

- [x] Core FastAPI, SQLite, and SQLAlchemy foundation.
- [x] Basic agent registry and task orchestration.
- [x] Manual Cloud Bridge prompt/response workflow.
- [x] Basic web UI.
- [x] Persistent memory foundation with global, project, and agent scopes.
- [x] Workspace-confined filesystem manager and permission checks.
- [x] Code artifact import, review, approval, rejection, and save workflow.
- [x] Fail-closed execution policy (execution remains disabled).
- [x] Merge workspace Git inspection, snapshots, and restore (PR #5).
- [ ] Improve Git diff support for untracked files without exposing unsafe Git operations.
- [ ] Add backup retention, cleanup, and operational recovery controls.
- [ ] Implement and adversarially validate Windows-native execution isolation; only then consider enabling execution.
- [x] Add optional Groq and Gemini adapters with fixed model allowlists, one-shot requests, JSON secrets/settings, and no retry/provider/paid fallback. Provider billing-tier enforcement remains outside the application's control.
- [ ] Add dynamic planning, delegation, and multi-model orchestration beyond the current sequential manual workflow.
- [ ] Add tools, skills, plugins, and MCP integrations.
- [ ] Add stronger user authentication, authorization, and deployment hardening.
- [ ] Expand audit coverage to all sensitive operations and failure events.

Roadmap checkboxes describe current project status, not promises or release dates.

## Contributing

Contributions should preserve the project's safety model:

1. Keep changes modular and add tests for new behavior.
2. Do not add a paid API dependency or automatic paid fallback.
3. Do not introduce a local LLM requirement.
4. Do not enable generated-code execution without the documented Windows isolation gates.
5. Do not expose arbitrary shell or Git command execution through the API.
6. Keep filesystem operations workspace-confined and validate paths at the service boundary.
7. Update this README and [CHANGELOG.md](CHANGELOG.md) when user-visible capabilities, API behavior, safety boundaries, or project status change.
8. Run the test suite on Windows and report actual results; never claim tests passed without running them.

## License

This project is distributed under the license in [LICENSE](LICENSE).

## Provider credentials and model selection

Provider management lets you enter an API key while creating or editing a provider. Keys are stored separately in the ignored local file `config/secrets.json`; the provider-management API returns only a `has_api_key` flag and never returns the key itself. This is local plaintext storage, not Windows Credential Manager. Do not share the file or commit it. The dedicated Windows credential-store integration remains a later security task.

The provider form offers a curated set of free-tier model suggestions. The list is deliberately conservative and can change as vendors update model availability and quotas. Current suggestions are based on provider documentation:
- Groq: `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `openai/gpt-oss-safeguard-20b`, and `qwen/qwen3.8-27b`.
- Gemini: built-in native adapter currently exposes `gemini-3.8-flash` and `gemini-3.1-flash-lite`.

Free-tier access is not a guarantee of unlimited usage. Keep each account on its free tier, do not add a payment method or upgrade to a paid plan, and stop using a provider if its free allowance is unavailable. The application does not implement paid fallback. Groq publishes the model list and rate-limit details at https://console.groq.com/docs/models and https://console.groq.com/docs/rate-limits. Google publishes Gemini model-specific free-tier pricing at https://ai.google.dev/gemini-api/docs/pricing.

Cerebras is intentionally not listed as a permanently free provider: its current developer trial is promotional credit and requires a payment method, so it does not meet the project's no-payment requirement.

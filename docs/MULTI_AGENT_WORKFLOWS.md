# Sequential Manual Multi-Agent Workflows

## Purpose

This feature provides a sequential multi-agent workflow without requiring a paid API, local LLM, or autonomous execution.

Each workflow is attached to one existing task and contains between 2 and 8 unique registered agents. Agents run in the order selected by the user. For every step, the application creates a role-specific prompt. The user sends that prompt to a cloud assistant manually and submits the response back to the application.

## Default sequence

Planner → Architect → Developer

The sequence is configurable. Agent names must exactly match registered agent names.

## Workflow states

- `pending`: step has not started.
- `awaiting_input`: prompt is ready and the user must submit the cloud assistant response.
- `completed`: response was recorded and the step finished.
- Workflow status is `awaiting_input` while a step is active and `completed` after the final response.

## API

### Create

`POST /api/v1/workflows`

Request:
```json
{
  "task_id": 12,
  "agent_names": ["Planner", "Architect", "Developer"]
}
```

The task must already exist. Only one workflow can be created for a task.

### Inspect

`GET /api/v1/workflows/{workflow_id}`

Returns ordered steps, status, prompts, and submitted responses.

### Submit current response

`POST /api/v1/workflows/{workflow_id}/response`

Request:
```json
{
  "response": "The complete response from the cloud assistant."
}
```

The service records the response, completes the current step, and prepares the next agent prompt. When the last step completes, the workflow and task are marked completed.

## Context passed between agents

Each subsequent agent receives prior step outputs in its prompt context. These outputs are explicitly labeled as untrusted context. The next agent is instructed to verify them rather than treating them as unquestionable instructions.

Relevant saved memory is also retrieved for the current agent.

## Optional direct provider handoff

The workflow screen can send the current step prompt to Groq when enabled and configured in the local JSON files. The generated response is placed in the response editor; the user must review it and explicitly submit it before the workflow advances.

Configure the repository-root JSON files before starting the application:

- Enable the chosen provider and select its model in `config/providers.json`.
- Copy `config/secrets.example.json` to `config/secrets.json` and set the matching `providers.<name>.api_key` value.
- Supported providers on this branch: Groq and Google Gemini. Gemini's current allowlist is `gemini-3.8-flash`.
- The real `config/secrets.json` is excluded from Git. Never commit or share it.
- Restart the application after changing either file; settings are loaded at startup.

The Groq adapter accepts only `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, and `qwen/qwen3.8-27b`. The Gemini adapter accepts only `gemini-3.8-flash`, which Google's pricing page currently lists with free-tier input and output. A model allowlist is not a guarantee that a provider account has not been upgraded to a billable tier. Keep the account on the provider's Free plan and do not add a payment method or upgrade it if zero spend is mandatory.

Adapters make one request only. They do not retry, switch models, or fall back to another provider. A 429 quota response is returned as an error and the workflow remains waiting for the user. The API key is read from the git-ignored local JSON secrets file and is never stored in SQLite or returned by the status endpoint.

## Limits and safety

- 2–8 agents per workflow.
- Each agent may appear only once in a workflow.
- Maximum response size: 100,000 characters.
- Responses must not be empty.
- No direct external provider calls are made.
- No paid API or paid fallback exists.
- No local model is used.
- Agent steps do not execute code or apply file changes. Code artifacts remain subject to the existing review and approval process.
- The workflow is sequential, not parallel. It is not yet a planner that dynamically creates tasks or delegates based on model output.
- Authentication is not implemented. Keep the application bound to localhost.

## Manual test

1. Create a task in the dashboard and note its task ID.
2. Open the multi-agent workflow section.
3. Enter the task ID and use `Planner,Architect,Developer`.
4. Create the workflow and copy the Planner prompt.
5. Submit the Planner response.
6. Confirm the Architect prompt includes the Planner response as prior context.
7. Submit the Architect response and confirm the Developer prompt includes both earlier responses.
8. Submit the Developer response and confirm the workflow status becomes completed.

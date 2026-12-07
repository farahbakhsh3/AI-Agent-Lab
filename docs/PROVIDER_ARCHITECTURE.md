# Provider Core and Registry

## Purpose

The provider registry separates provider selection from the Orchestrator and agent workflow. Agents request a provider by its configured ID; they do not contain vendor-specific branching.

## Configuration

Provider settings are stored in config/providers.json; credentials remain in the git-ignored config/secrets.json.

A custom OpenAI Chat Completions-compatible provider can be added under providers:

```json
{
  "default_provider": "deepseek",
  "providers": {
    "deepseek": {
      "enabled": false,
      "protocol": "openai_chat_completions",
      "base_url": "https://api.deepseek.com",
      "model": "deepseek-chat",
      "models": ["deepseek-chat", "deepseek-reasoner"],
      "timeout_seconds": 60
    }
  }
}
```

Its credential is stored separately:

```json
{
  "providers": {
    "deepseek": { "api_key": "YOUR_KEY" }
  }
}
```

The example is a configuration shape, not a claim that the listed models or account quota are free. The user must verify provider pricing and account billing independently. The application does not create paid fallbacks.

## Supported protocols in this increment

- openai_chat_completions: generic adapter for compatible endpoints.
- gemini_native: existing Gemini adapter.
- Built-in Groq retains its dedicated adapter and fixed model allowlist.

The registry returns provider ID, enabled/configured state, protocol, model allowlist, and default model. It never returns API keys.

## API behavior

- GET /api/v1/providers lists configured providers.
- POST /api/v1/providers/{provider_id}/generate sends one request to the explicitly selected provider.
- No retry, model switching, automatic provider fallback, or paid fallback occurs.
- HTTP 429 is returned as a quota/rate-limit error. The workflow is not advanced automatically.

## Custom endpoint safety

Custom endpoints must use HTTPS, a hostname, and the default HTTPS port. URLs containing user credentials, query strings, or fragments are rejected. Localhost, .local hostnames, and non-public literal IP addresses are rejected. Redirect following is disabled for custom requests.

This is defense-in-depth, not a complete SSRF boundary: hostname resolution and DNS rebinding are not fully controlled in this increment. Keep the application bound to 127.0.0.1, configure only endpoints you trust, and do not expose this API to untrusted users. A later security increment must add stronger destination validation before any untrusted custom-provider management is exposed in the UI.

## Limitations

- This increment supports text generation through Chat Completions-compatible APIs. It does not claim uniform support for tools, vision, streaming, JSON mode, or provider-specific reasoning parameters.
- Models are explicitly configured; automatic model discovery is not implemented.
- The provider registry is configuration-driven, but provider editing UI and encrypted credential storage are future increments.
- Manual Cloud Bridge remains available independently of API providers.

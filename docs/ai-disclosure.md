# AI tools and model disclosure

## Coding assistance

GitHub Copilot in VS Code was used as an AI coding assistant during
implementation and validation. The exact underlying model for the coding
session was not surfaced to the repository, so this document does not guess
or attribute a specific model.

## Runtime model use

The backend uses Groq as the primary LLM provider when `LLM_API_KEY` is
configured. Provider errors or invalid structured output trigger a local
Ollama fallback using `LLM_OLLAMA_MODEL` (default `qwen4:latest`). Without a
Groq key, the local fallback is used directly. Ollama must be installed with
the selected model and running on the configured endpoint.

`LLM_MODEL`, `LLM_API_KEY`, and `LLM_BASE_URL` configure Groq. The Ollama model,
endpoint, timeout, and context length are configurable with
`LLM_OLLAMA_MODEL`, `LLM_OLLAMA_URL`, `LLM_OLLAMA_TIMEOUT_SECONDS`, and
`LLM_OLLAMA_CONTEXT_LENGTH`. The default context length is 8192; operators
should account for local hardware memory when choosing a value. The repository
includes model defaults, but no API credential is committed.

The models used for a particular deployment should be disclosed by that
operator alongside the demo. No live LLM-backed research run was performed
during this implementation and documentation pass. Automated orchestration
and agent tests use mocked providers.

## Human review

AI-generated research, verification, and forecasts require human review.
Schema-valid output is not proof of factual accuracy, source authenticity, or
investment suitability. See [known limitations](known-limitations.md).


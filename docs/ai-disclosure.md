# AI tools and model disclosure

## Coding assistance

GitHub Copilot in VS Code was used as an AI coding assistant during
implementation and validation. The exact underlying model for the coding
session was not surfaced to the repository, so this document does not guess
or attribute a specific model.

## Runtime model use

The backend has a provider abstraction with implementations selected by
`LLM_PROVIDER`:

- `openai` uses the OpenAI API.
- `openai_compatible` uses a configured OpenAI-compatible base URL.

`LLM_MODEL`, `LLM_API_KEY`, and, for compatible services, `LLM_BASE_URL` are
provided by the operator at runtime. No specific runtime model or API
credential is committed in the repository. Compatible services must support
the structured JSON Schema response format required by the adapter; ordinary
chat compatibility alone is insufficient.

The runtime model used for a particular deployment is therefore
operator-configured and should be disclosed by that operator alongside the
demo. No live LLM-backed research run was performed during this implementation
and documentation pass. Automated orchestration and agent tests use mocked
providers.

## Human review

AI-generated research, verification, and forecasts require human review.
Schema-valid output is not proof of factual accuracy, source authenticity, or
investment suitability. See [known limitations](known-limitations.md).


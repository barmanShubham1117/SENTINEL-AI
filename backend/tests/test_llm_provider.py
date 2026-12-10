import asyncio
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from openai import APIConnectionError, RateLimitError
from pydantic import BaseModel, Field, SecretStr

from app.llm.config import LLMSettings
from app.llm.errors import (
    LLMConfigurationError,
    LLMInvalidResponseError,
    LLMProviderError,
    LLMQuotaExceededError,
)
from app.llm.providers.failover import FailoverProvider
from app.llm.providers.factory import create_llm_provider
from app.llm.providers.openai import OpenAIProvider


class UserInput(BaseModel):
    company: str
    task: str


class AgentOutput(BaseModel):
    summary: str
    score: int = Field(ge=0, le=10)


def completion(
    content: str,
    *,
    usage: Any | None = None,
    refusal: str | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=content, refusal=refusal),
                finish_reason="stop",
            )
        ],
        model="mock-model-returned",
        usage=usage
        or SimpleNamespace(prompt_tokens=18, completion_tokens=7, total_tokens=25),
    )


class FakeCompletions:
    def __init__(self, outcomes: list[Any]) -> None:
        self.outcomes = list(outcomes)
        self.requests: list[dict[str, Any]] = []

    async def create(self, **request: Any) -> Any:
        self.requests.append(request)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def make_client(outcomes: list[Any]) -> tuple[SimpleNamespace, FakeCompletions]:
    completions = FakeCompletions(outcomes)
    client = SimpleNamespace(
        chat=SimpleNamespace(completions=completions),
    )
    return client, completions


def settings(**overrides: Any) -> LLMSettings:
    values: dict[str, Any] = {
        "provider": "openai",
        "model": "configured-model",
        "api_key": SecretStr("mock-not-a-real-key"),
        "max_retries": 1,
        "retry_base_delay_seconds": 0.25,
    }
    values.update(overrides)
    return LLMSettings(**values)


def test_openai_provider_validates_structured_output_and_records_usage() -> None:
    client, completions = make_client(
        [
            completion(
                '{"summary":"Evidence supports the claim.","score":8}',
            )
        ]
    )
    provider = OpenAIProvider(settings(), client=client)

    result = asyncio.run(
        provider.generate_structured(
            system_prompt="Return a concise research assessment.",
            user_input=UserInput(company="Example Ltd", task="Assess the supplied evidence."),
            output_schema=AgentOutput,
        )
    )

    assert isinstance(result.output, AgentOutput)
    assert result.output.score == 8
    assert result.metadata.provider == "openai"
    assert result.metadata.model == "mock-model-returned"
    assert result.metadata.latency_ms >= 0
    assert result.metadata.token_usage is not None
    assert result.metadata.token_usage.input_tokens == 18
    assert result.metadata.token_usage.output_tokens == 7
    request = completions.requests[0]
    assert request["model"] == "configured-model"
    assert request["max_completion_tokens"] == 2000
    assert request["messages"][1]["content"] == (
        '{"company": "Example Ltd", "task": "Assess the supplied evidence."}'
    )
    response_format = request["response_format"]
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["strict"] is True
    assert response_format["json_schema"]["schema"]["additionalProperties"] is False


def test_invalid_schema_response_retries_once_and_aggregates_usage() -> None:
    client, completions = make_client(
        [
            completion(
                '{"summary":"missing score"}',
                usage=SimpleNamespace(
                    prompt_tokens=10,
                    completion_tokens=4,
                    total_tokens=14,
                ),
            ),
            completion(
                '{"summary":"Recovered with a valid schema.","score":7}',
                usage=SimpleNamespace(
                    prompt_tokens=12,
                    completion_tokens=6,
                    total_tokens=18,
                ),
            ),
        ]
    )
    provider = OpenAIProvider(settings(), client=client)

    result = asyncio.run(
        provider.generate_structured(
            system_prompt="Return a structured assessment.",
            user_input=UserInput(company="Example Ltd", task="Review."),
            output_schema=AgentOutput,
        )
    )

    assert result.output.score == 7
    assert len(completions.requests) == 2
    assert "did not satisfy the required schema" in (
        completions.requests[1]["messages"][0]["content"]
    )
    assert result.metadata.token_usage is not None
    assert result.metadata.token_usage.input_tokens == 22
    assert result.metadata.token_usage.output_tokens == 10
    assert result.metadata.token_usage.total_tokens == 32


def test_invalid_schema_output_after_retry_fails_safely() -> None:
    client, completions = make_client(
        [
            completion('{"summary":"missing score"}'),
            completion('{"summary":"still missing score"}'),
        ]
    )
    provider = OpenAIProvider(settings(), client=client)

    with pytest.raises(LLMInvalidResponseError, match="did not match AgentOutput"):
        asyncio.run(
            provider.generate_structured(
                system_prompt="Return a structured assessment.",
                user_input=UserInput(company="Example Ltd", task="Review."),
                output_schema=AgentOutput,
            )
        )
    assert len(completions.requests) == 2


def test_refusal_is_reported_as_invalid_structured_response() -> None:
    client, _ = make_client(
        [completion("", refusal="The request cannot be completed.")]
    )
    provider = OpenAIProvider(settings(), client=client)

    with pytest.raises(LLMInvalidResponseError, match="refused"):
        asyncio.run(
            provider.generate_structured(
                system_prompt="Return a structured assessment.",
                user_input=UserInput(company="Example Ltd", task="Review."),
                output_schema=AgentOutput,
            )
        )


def test_transient_connection_error_retries_with_exponential_delay() -> None:
    request = httpx.Request("POST", "https://api.example.test/v1/chat/completions")
    client, completions = make_client(
        [
            APIConnectionError(request=request),
            completion('{"summary":"Recovered.","score":6}'),
        ]
    )
    delays: list[float] = []

    async def fake_sleep(delay: float) -> None:
        delays.append(delay)

    provider = OpenAIProvider(settings(), client=client, sleep=fake_sleep)
    result = asyncio.run(
        provider.generate_structured(
            system_prompt="Return a structured assessment.",
            user_input=UserInput(company="Example Ltd", task="Review."),
            output_schema=AgentOutput,
        )
    )

    assert result.output.score == 6
    assert len(completions.requests) == 2
    assert delays == [0.25]


def test_quota_exhaustion_fails_immediately_without_retry() -> None:
    request = httpx.Request("POST", "https://api.example.test/v1/chat/completions")
    response = httpx.Response(429, request=request)
    quota_error = RateLimitError(
        "Quota exhausted.",
        response=response,
        body={"error": {"code": "insufficient_quota"}},
    )
    client, completions = make_client([quota_error])
    delays: list[float] = []

    async def fake_sleep(delay: float) -> None:
        delays.append(delay)

    provider = OpenAIProvider(settings(max_retries=3), client=client, sleep=fake_sleep)

    with pytest.raises(LLMQuotaExceededError, match="quota is exhausted"):
        asyncio.run(
            provider.generate_structured(
                system_prompt="Return a structured assessment.",
                user_input=UserInput(company="Example Ltd", task="Review."),
                output_schema=AgentOutput,
            )
        )

    assert len(completions.requests) == 1
    assert delays == []


def test_retry_limit_returns_provider_error() -> None:
    request = httpx.Request("POST", "https://api.example.test/v1/chat/completions")
    client, completions = make_client(
        [
            APIConnectionError(request=request),
            APIConnectionError(request=request),
        ]
    )
    delays: list[float] = []

    async def fake_sleep(delay: float) -> None:
        delays.append(delay)

    provider = OpenAIProvider(settings(max_retries=1), client=client, sleep=fake_sleep)

    with pytest.raises(LLMProviderError, match="failed after 2 attempts"):
        asyncio.run(
            provider.generate_structured(
                system_prompt="Return a structured assessment.",
                user_input=UserInput(company="Example Ltd", task="Review."),
                output_schema=AgentOutput,
            )
        )

    assert len(completions.requests) == 2
    assert delays == [0.25]


def test_provider_configuration_is_loaded_from_environment(monkeypatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("LLM_MODEL", "hosted-model")
    monkeypatch.setenv("LLM_API_KEY", "mock-not-a-real-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://provider.example.test/v1")
    monkeypatch.setenv("LLM_OLLAMA_MODEL", "qwen4:latest")
    monkeypatch.setenv(
        "LLM_OLLAMA_URL",
        "http://localhost:11434/api/chat",
    )
    monkeypatch.setenv("LLM_OLLAMA_TIMEOUT_SECONDS", "90")
    monkeypatch.setenv("LLM_OLLAMA_CONTEXT_LENGTH", "6144")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "12")
    monkeypatch.setenv("LLM_MAX_RETRIES", "4")
    monkeypatch.setenv("LLM_MAX_OUTPUT_TOKENS", "600")

    config = LLMSettings.from_env()

    assert config.provider == "openai_compatible"
    assert config.model == "hosted-model"
    assert config.api_key is not None
    assert config.api_key.get_secret_value() == "mock-not-a-real-key"
    assert str(config.base_url) == "https://provider.example.test/v1"
    assert config.ollama_model == "qwen4:latest"
    assert str(config.ollama_url) == "http://localhost:11434/api/chat"
    assert config.ollama_timeout_seconds == 90
    assert config.ollama_context_length == 6144
    assert config.timeout_seconds == 12
    assert config.max_retries == 4
    assert config.max_output_tokens == 600


def test_ollama_context_length_defaults_to_8192() -> None:
    assert settings().ollama_context_length == 8192


def test_provider_factory_creates_groq_with_ollama_fallback() -> None:
    provider = create_llm_provider(
        settings(
            provider="groq",
            base_url="https://api.groq.com/openai/v1",
        )
    )

    assert isinstance(provider, FailoverProvider)


def test_missing_api_key_and_compatible_base_url_fail_at_configuration_time() -> None:
    with pytest.raises(LLMConfigurationError, match="LLM_API_KEY is required"):
        OpenAIProvider(settings(api_key=None), client=object())

    with pytest.raises(LLMConfigurationError, match="LLM_BASE_URL is required"):
        OpenAIProvider(
            settings(provider="openai_compatible", base_url=None),
            client=object(),
        )

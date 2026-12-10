import asyncio
import json
import logging
from typing import Any

import httpx
import pytest
from pydantic import BaseModel, Field

from app.llm.errors import LLMInvalidResponseError, LLMProviderError
from app.llm.models import LLMMetadata, LLMResult, OutputT
from app.llm.providers.base import LLMProvider
from app.llm.providers.failover import FailoverProvider
from app.llm.providers.ollama import OllamaProvider


class UserInput(BaseModel):
    task: str


class AgentOutput(BaseModel):
    summary: str
    score: int = Field(ge=0, le=10)


class StubProvider(LLMProvider):
    def __init__(
        self,
        *,
        result: LLMResult[Any] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.result = result
        self.error = error
        self.calls = 0

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_input: BaseModel,
        output_schema: type[OutputT],
    ) -> LLMResult[OutputT]:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.result


def test_ollama_provider_sends_schema_and_validates_response() -> None:
    requests: list[dict[str, Any]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "model": "qwen4:latest",
                "message": {
                    "role": "assistant",
                    "content": '{"summary":"Structured output","score":8}',
                },
                "done_reason": "stop",
                "prompt_eval_count": 20,
                "eval_count": 8,
            },
        )

    async def run() -> LLMResult[AgentOutput]:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(respond)
        ) as client:
            provider = OllamaProvider(
                model="qwen4:latest",
                url="http://localhost:11434/api/chat",
                timeout_seconds=30,
                context_length=8192,
                max_output_tokens=700,
                client=client,
            )
            return await provider.generate_structured(
                system_prompt="Return the requested analysis.",
                user_input=UserInput(task="Review the evidence."),
                output_schema=AgentOutput,
            )

    result = asyncio.run(run())

    assert result.output.score == 8
    assert result.metadata.provider == "ollama"
    assert result.metadata.model == "qwen4:latest"
    assert result.metadata.token_usage is not None
    assert result.metadata.token_usage.total_tokens == 28
    assert requests[0]["model"] == "qwen4:latest"
    assert requests[0]["format"] == AgentOutput.model_json_schema()
    assert requests[0]["options"]["num_ctx"] == 8192
    assert requests[0]["options"]["num_predict"] == 700


def test_ollama_logs_error_response_payload(caplog) -> None:
    async def run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    400,
                    json={"error": "invalid structured schema"},
                )
            )
        ) as client:
            provider = OllamaProvider(
                model="qwen4:latest",
                url="http://localhost:11434/api/chat",
                timeout_seconds=30,
                context_length=8192,
                max_output_tokens=700,
                client=client,
            )
            await provider.generate_structured(
                system_prompt="Return the requested analysis.",
                user_input=UserInput(task="Review the evidence."),
                output_schema=AgentOutput,
            )

    with caplog.at_level(
        logging.DEBUG,
        logger="app.llm.providers.ollama",
    ):
        with pytest.raises(LLMProviderError, match="Ollama fallback request failed"):
            asyncio.run(run())

    assert "Ollama API error response payload" in caplog.text
    assert "invalid structured schema" in caplog.text


def test_ollama_reports_length_stop_before_empty_content() -> None:
    async def run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    200,
                    json={
                        "done_reason": "length",
                        "message": {"content": ""},
                    },
                )
            )
        ) as client:
            provider = OllamaProvider(
                model="qwen4:latest",
                url="http://localhost:11434/api/chat",
                timeout_seconds=30,
                context_length=8192,
                max_output_tokens=700,
                client=client,
            )
            await provider.generate_structured(
                system_prompt="Return the requested analysis.",
                user_input=UserInput(task="Review the evidence."),
                output_schema=AgentOutput,
            )

    with pytest.raises(LLMInvalidResponseError, match="response was truncated"):
        asyncio.run(run())


def test_failover_uses_ollama_after_primary_provider_error() -> None:
    primary = StubProvider(error=LLMProviderError("Groq is unavailable."))

    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "model": "qwen4:latest",
                "message": {
                    "role": "assistant",
                    "content": '{"summary":"Fallback succeeded","score":6}',
                },
                "done_reason": "stop",
            },
        )

    async def run() -> LLMResult[AgentOutput]:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(respond)
        ) as client:
            fallback = OllamaProvider(
                model="qwen4:latest",
                url="http://localhost:11434/api/chat",
                timeout_seconds=30,
                context_length=8192,
                max_output_tokens=700,
                client=client,
            )
            provider = FailoverProvider(primary=primary, fallback=fallback)
            return await provider.generate_structured(
                system_prompt="Return the requested analysis.",
                user_input=UserInput(task="Review the evidence."),
                output_schema=AgentOutput,
            )

    result = asyncio.run(run())

    assert primary.calls == 1
    assert result.output.score == 6
    assert result.metadata.provider == "ollama"


def test_failover_does_not_call_fallback_after_primary_success() -> None:
    primary = StubProvider(
        result=LLMResult(
            output=AgentOutput(summary="Groq succeeded", score=9),
            metadata=LLMMetadata(
                provider="groq",
                model="primary-model",
                latency_ms=1,
            ),
        )
    )
    fallback = StubProvider(
        result=LLMResult(
            output=AgentOutput(summary="Fallback", score=1),
            metadata=LLMMetadata(
                provider="ollama",
                model="qwen4:latest",
                latency_ms=1,
            ),
        )
    )
    provider = FailoverProvider(primary=primary, fallback=fallback)

    result = asyncio.run(
        provider.generate_structured(
            system_prompt="Return the requested analysis.",
            user_input=UserInput(task="Review the evidence."),
            output_schema=AgentOutput,
        )
    )

    assert result.output.score == 9
    assert primary.calls == 1
    assert fallback.calls == 0


def test_failover_uses_ollama_when_groq_key_is_missing() -> None:
    fallback = StubProvider(
        result=LLMResult(
            output=AgentOutput(summary="Local fallback", score=5),
            metadata=LLMMetadata(
                provider="ollama",
                model="qwen4:latest",
                latency_ms=1,
            ),
        )
    )
    provider = FailoverProvider(primary=None, fallback=fallback)

    result = asyncio.run(
        provider.generate_structured(
            system_prompt="Return the requested analysis.",
            user_input=UserInput(task="Review the evidence."),
            output_schema=AgentOutput,
        )
    )

    assert result.output.score == 5
    assert fallback.calls == 1

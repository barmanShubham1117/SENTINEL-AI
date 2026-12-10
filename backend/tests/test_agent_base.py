import asyncio
from typing import Any

import pytest
from pydantic import BaseModel

from app.agents.base import BaseAgent
from app.agents.errors import AgentInputValidationError, AgentOutputValidationError
from app.llm.models import LLMMetadata, LLMResult, TokenUsage
from app.llm.providers.base import LLMProvider


class ResearchInput(BaseModel):
    company: str
    task: str


class ResearchOutput(BaseModel):
    summary: str
    claims: list[str]


class FakeProvider(LLMProvider):
    def __init__(self, output: Any) -> None:
        self.output = output
        self.calls: list[dict[str, Any]] = []

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_input: BaseModel,
        output_schema: type[BaseModel],
    ) -> LLMResult[Any]:
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "user_input": user_input,
                "output_schema": output_schema,
            }
        )
        return LLMResult(
            output=self.output,
            metadata=LLMMetadata(
                provider="mock",
                model="mock-agent-model",
                latency_ms=3.0,
                token_usage=TokenUsage(input_tokens=20, output_tokens=10, total_tokens=30),
            ),
        )


class ResearchAgent(BaseAgent[ResearchInput, ResearchOutput]):
    @property
    def system_prompt(self) -> str:
        return "Summarize only the supplied research evidence."

    @property
    def input_schema(self) -> type[ResearchInput]:
        return ResearchInput

    @property
    def output_schema(self) -> type[ResearchOutput]:
        return ResearchOutput


def test_agent_validates_input_calls_provider_and_returns_typed_output() -> None:
    provider = FakeProvider(
        ResearchOutput(
            summary="The supplied evidence is mixed.",
            claims=["Revenue increased in the reported period."],
        )
    )
    agent = ResearchAgent(provider)

    result = asyncio.run(
        agent.run(
            {
                "company": "Example Ltd",
                "task": "Summarize the supplied evidence.",
            }
        )
    )

    assert isinstance(result.output, ResearchOutput)
    assert result.output.summary == "The supplied evidence is mixed."
    assert result.metadata.model == "mock-agent-model"
    assert provider.calls[0]["system_prompt"] == agent.system_prompt
    assert provider.calls[0]["user_input"] == ResearchInput(
        company="Example Ltd",
        task="Summarize the supplied evidence.",
    )
    assert provider.calls[0]["output_schema"] is ResearchOutput


def test_invalid_agent_input_fails_before_provider_call() -> None:
    provider = FakeProvider(
        ResearchOutput(summary="No data.", claims=[]),
    )
    agent = ResearchAgent(provider)

    with pytest.raises(AgentInputValidationError, match="ResearchInput"):
        asyncio.run(agent.run({"company": "Example Ltd"}))

    assert provider.calls == []


def test_agent_revalidates_output_from_custom_provider() -> None:
    provider = FakeProvider({"summary": "Missing claims."})
    agent = ResearchAgent(provider)

    with pytest.raises(AgentOutputValidationError, match="ResearchOutput"):
        asyncio.run(
            agent.run(
                {
                    "company": "Example Ltd",
                    "task": "Summarize the supplied evidence.",
                }
            )
        )

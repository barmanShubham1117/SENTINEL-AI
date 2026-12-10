import asyncio
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from app.agents.errors import AgentOutputValidationError
from app.agents.research import ResearchAgent
from app.llm.models import LLMMetadata, LLMResult
from app.llm.providers.base import LLMProvider
from app.schemas.research import (
    EquityResearchOutput,
    ResearchAgentInput,
    ResearchOutputBase,
    ResearchStatement,
)


class FakeProvider(LLMProvider):
    def __init__(self, output: Any) -> None:
        self.output = output

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_input: BaseModel,
        output_schema: type[BaseModel],
    ) -> LLMResult[Any]:
        return LLMResult(
            output=self.output,
            metadata=LLMMetadata(
                provider="mock",
                model="mock",
                latency_ms=1,
            ),
        )


class ContractTestAgent(ResearchAgent[ResearchOutputBase]):
    @property
    def system_prompt(self) -> str:
        return "Use only cited evidence."

    @property
    def output_schema(self) -> type[ResearchOutputBase]:
        return ResearchOutputBase


def unknown_output() -> ResearchOutputBase:
    return ResearchOutputBase(
        summary=ResearchStatement(
            kind="unknown",
            text="There is not enough evidence to assess the subject.",
            evidence_ids=[],
        ),
        unknowns=["No evidence was supplied."],
        warnings=[],
    )


def test_research_agent_requires_unknowns_when_evidence_is_missing() -> None:
    output = unknown_output()
    output.unknowns = []
    agent = ContractTestAgent(FakeProvider(output))

    with pytest.raises(AgentOutputValidationError, match="evidence limitations"):
        asyncio.run(
            agent.run(
                ResearchAgentInput(subject="Example Ltd", task="Assess the company.")
            )
        )


def test_research_agent_rejects_citations_missing_from_input_packet() -> None:
    output = ResearchOutputBase(
        summary=ResearchStatement(
            kind="fact",
            text="Revenue increased.",
            evidence_ids=["E999"],
        ),
        unknowns=[],
        warnings=[],
    )
    agent = ContractTestAgent(FakeProvider(output))

    with pytest.raises(AgentOutputValidationError, match="E999"):
        asyncio.run(
            agent.run(
                {
                    "subject": "Example Ltd",
                    "task": "Assess the company.",
                    "evidence": [
                        {
                            "evidence_id": "E001",
                            "source_name": "Exchange filing",
                            "source_type": "public_filing",
                            "content": "The supplied filing contains no revenue figures.",
                            "verification_status": "verified",
                        }
                    ],
                }
            )
        )


def test_research_agent_rejects_facts_based_on_pending_evidence() -> None:
    output = ResearchOutputBase(
        summary=ResearchStatement(
            kind="fact",
            text="Revenue increased.",
            evidence_ids=["E001"],
        ),
        unknowns=["The evidence has not been verified."],
        warnings=[],
    )
    agent = ContractTestAgent(FakeProvider(output))

    with pytest.raises(AgentOutputValidationError, match="verified evidence"):
        asyncio.run(
            agent.run(
                {
                    "subject": "Example Ltd",
                    "task": "Assess the company.",
                    "evidence": [
                        {
                            "evidence_id": "E001",
                            "source_name": "Unreviewed source",
                            "source_type": "public_filing",
                            "content": "Revenue increased.",
                        }
                    ],
                }
            )
        )


def test_research_statements_require_citations_unless_marked_unknown() -> None:
    with pytest.raises(ValidationError, match="require at least one evidence ID"):
        ResearchStatement(
            kind="fact",
            text="Revenue increased.",
            evidence_ids=[],
        )

    assert ResearchStatement(
        kind="unknown",
        text="Revenue trend is unavailable.",
        evidence_ids=[],
    )


def test_research_outputs_bound_statement_text_and_section_size() -> None:
    with pytest.raises(ValidationError):
        ResearchStatement(
            kind="unknown",
            text="x" * 401,
            evidence_ids=[],
        )

    statement = ResearchStatement(
        kind="unknown",
        text="No evidence is available.",
        evidence_ids=[],
    )
    with pytest.raises(ValidationError):
        EquityResearchOutput(
            summary=statement,
            unknowns=[],
            warnings=[],
            fundamentals=[statement, statement, statement, statement],
            revenue_profit_trends=[],
            financial_ratios=[],
            public_filings=[],
            company_news=[],
        )


def test_input_rejects_duplicate_and_unresolvable_evidence_ids() -> None:
    with pytest.raises(ValidationError, match="must be unique"):
        ResearchAgentInput(
            subject="Example Ltd",
            task="Assess the company.",
            evidence=[
                {
                    "evidence_id": "E001",
                    "source_name": "Filing",
                    "source_type": "public_filing",
                    "content": "First excerpt.",
                },
                {
                    "evidence_id": "E001",
                    "source_name": "News",
                    "source_type": "company_news",
                    "content": "Second excerpt.",
                },
            ],
        )

    with pytest.raises(ValidationError, match="not in the packet"):
        ResearchAgentInput(
            subject="Example Ltd",
            task="Assess the company.",
            prior_research=[
                {
                    "agent_name": "equity_research",
                    "content": "Prior finding.",
                    "evidence_ids": ["E404"],
                }
            ],
        )

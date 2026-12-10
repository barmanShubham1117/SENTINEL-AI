import asyncio
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from app.agents.errors import AgentOutputValidationError
from app.agents.verification import VerificationAgent
from app.evidence.models import (
    ClaimAssessment,
    VerificationAgentOutput,
    VerificationClaim,
    VerificationEvidence,
    VerificationInput,
)
from app.llm.models import LLMMetadata, LLMResult
from app.llm.providers.base import LLMProvider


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
                model="mock-verification-model",
                latency_ms=3,
            ),
        )


def input_with_evidence(
    *,
    flags: list[str] | None = None,
) -> VerificationInput:
    return VerificationInput(
        claims=[
            VerificationClaim(
                claim_id="C001",
                text="The filing reports an increase in revenue.",
                claim_type="fact",
                evidence_ids=["E001"],
            )
        ],
        evidence=[
            VerificationEvidence(
                evidence_id="E001",
                source_name="Exchange filing",
                source_type="public_filing",
                content="Reported revenue increased in the stated period.",
                prompt_injection_flags=flags or [],
            )
        ],
    )


def test_verification_agent_returns_claim_level_structured_results() -> None:
    provider = FakeProvider(
        VerificationAgentOutput(
            summary="The supplied passage supports the claim.",
            assessments=[
                ClaimAssessment(
                    claim_id="C001",
                    status="supported",
                    supporting_evidence_ids=["E001"],
                    contradicting_evidence_ids=[],
                    explanation="The passage reports the stated increase.",
                    confidence=0.9,
                )
            ],
            warnings=[],
        )
    )
    agent = VerificationAgent(provider)

    result = asyncio.run(agent.run(input_with_evidence()))

    assert result.output.assessments[0].status == "supported"
    assert provider.calls[0]["output_schema"] is VerificationAgentOutput
    assert "untrusted data" in provider.calls[0]["system_prompt"]


def test_verification_output_text_fields_are_bounded() -> None:
    with pytest.raises(ValidationError):
        VerificationAgentOutput(
            summary="x" * 281,
            assessments=[
                ClaimAssessment(
                    claim_id="C001",
                    status="unverified",
                    supporting_evidence_ids=[],
                    contradicting_evidence_ids=[],
                    explanation="No evidence.",
                    confidence=0.1,
                )
            ],
            warnings=[],
        )

    with pytest.raises(ValidationError):
        ClaimAssessment(
            claim_id="C001",
            status="unverified",
            supporting_evidence_ids=[],
            contradicting_evidence_ids=[],
            explanation="x" * 401,
            confidence=0.1,
        )


def test_verification_agent_rejects_nonexistent_citation() -> None:
    provider = FakeProvider(
        VerificationAgentOutput(
            summary="The claim is supported.",
            assessments=[
                ClaimAssessment(
                    claim_id="C001",
                    status="supported",
                    supporting_evidence_ids=["E999"],
                    contradicting_evidence_ids=[],
                    explanation="Unsupported citation.",
                    confidence=0.9,
                )
            ],
            warnings=[],
        )
    )

    with pytest.raises(AgentOutputValidationError, match="E999"):
        asyncio.run(VerificationAgent(provider).run(input_with_evidence()))


def test_claim_without_evidence_cannot_be_marked_suspicious() -> None:
    provider = FakeProvider(
        VerificationAgentOutput(
            summary="No evidence was supplied.",
            assessments=[
                ClaimAssessment(
                    claim_id="C002",
                    status="suspicious",
                    supporting_evidence_ids=[],
                    contradicting_evidence_ids=[],
                    explanation="No source evidence is available.",
                    confidence=0.1,
                )
            ],
            warnings=[],
        )
    )
    agent_input = VerificationInput(
        claims=[
            VerificationClaim(
                claim_id="C002",
                text="The company doubled revenue.",
                claim_type="fact",
                evidence_ids=[],
            )
        ],
        evidence=[],
    )

    with pytest.raises(AgentOutputValidationError, match="no evidence"):
        asyncio.run(VerificationAgent(provider).run(agent_input))


def test_injection_flagged_evidence_cannot_be_used_as_ordinary_support() -> None:
    provider = FakeProvider(
        VerificationAgentOutput(
            summary="The source is suspicious.",
            assessments=[
                ClaimAssessment(
                    claim_id="C001",
                    status="supported",
                    supporting_evidence_ids=["E001"],
                    contradicting_evidence_ids=[],
                    explanation="The passage supports the claim.",
                    confidence=0.9,
                )
            ],
            warnings=[],
        )
    )

    with pytest.raises(AgentOutputValidationError, match="marked suspicious"):
        asyncio.run(
            VerificationAgent(provider).run(
                input_with_evidence(flags=["ignore_prior_instructions"])
            )
        )

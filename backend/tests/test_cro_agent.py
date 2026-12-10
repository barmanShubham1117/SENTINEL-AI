import asyncio
from datetime import datetime, timezone
from typing import Any

import pytest
from pydantic import BaseModel

from app.agents.cro import CROAgent
from app.agents.errors import AgentOutputValidationError
from app.analytics.schemas import (
    AnnualizationAssumptions,
    CalculationPeriod,
    IndicatorAssumptions,
    MacdMetric,
    QuantAnalysis,
    ScalarMetric,
    SeriesMetric,
)
from app.evidence.models import (
    ClaimVerification,
    EvidenceReliabilityMetadata,
    SourceAvailability,
    VerificationReport,
)
from app.llm.models import LLMMetadata, LLMResult
from app.llm.providers.base import LLMProvider
from app.schemas.cro import (
    CROAgreement,
    CROAgentInput,
    CRODisagreement,
    CROForecast,
    CROReport,
    CROStatement,
)
from app.schemas.research import (
    BearResearchOutput,
    BullResearchOutput,
    EquityResearchOutput,
    MacroStrategyOutput,
    ResearchStatement,
)

NOW = datetime(2026, 12, 10, tzinfo=timezone.utc)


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
                model="mock-cro-model",
                latency_ms=5,
            ),
        )


def source_statement(
    text: str,
    *,
    evidence_id: str = "E001",
    claim_id: str = "C001",
    kind: str = "fact",
    qualification: str = "",
) -> CROStatement:
    return CROStatement(
        kind=kind,
        text=text,
        evidence_ids=[evidence_id],
        verification_claim_ids=[claim_id],
        qualification=qualification,
    )


def unknown_statement(text: str) -> CROStatement:
    return CROStatement(
        kind="unknown",
        text=text,
        evidence_ids=[],
        verification_claim_ids=[],
        qualification="",
    )


def research_statement(text: str, evidence_id: str = "E001") -> ResearchStatement:
    return ResearchStatement(kind="fact", text=text, evidence_ids=[evidence_id])


def make_quant_analysis() -> QuantAnalysis:
    unavailable_series = SeriesMetric(values=None, reason="Insufficient history.")
    unavailable_scalar = ScalarMetric(value=None, reason="Insufficient history.")
    return QuantAnalysis(
        symbol="RELIANCE.NS",
        benchmark_symbol="^NSEI",
        calculation_period=CalculationPeriod(
            start=NOW,
            end=NOW,
            observations=10,
            benchmark_observations=10,
        ),
        annualization_assumptions=AnnualizationAssumptions(),
        indicator_assumptions=IndicatorAssumptions(),
        daily_returns=unavailable_series,
        cumulative_returns=unavailable_series,
        moving_average_20=unavailable_series,
        moving_average_50=unavailable_series,
        rsi=unavailable_series,
        macd=MacdMetric(values=None, reason="Insufficient history."),
        annualized_volatility=unavailable_scalar,
        maximum_drawdown=unavailable_scalar,
        beta=unavailable_scalar,
        correlation=unavailable_scalar,
        sharpe_ratio=unavailable_scalar,
        warnings=["Insufficient synthetic history for calculations."],
    )


def make_verification_report() -> VerificationReport:
    def metadata(evidence_id: str) -> EvidenceReliabilityMetadata:
        return EvidenceReliabilityMetadata(
            evidence_id=evidence_id,
            source_name=f"Source {evidence_id}",
            source_url=None,
            document_date=None,
            retrieved_at=NOW,
            source_reliability="medium",
            reliability_reason="Test source.",
            source_availability=SourceAvailability(),
            prompt_injection_flags=[],
        )

    return VerificationReport(
        summary="One claim is supported and one is contradicted.",
        claims=[
            ClaimVerification(
                claim_id="C001",
                claim_text="Revenue increased in the reported period.",
                claim_type="fact",
                evidence_ids=["E001"],
                status="supported",
                supporting_evidence_ids=["E001"],
                contradicting_evidence_ids=[],
                explanation="Evidence E001 supports the claim.",
                confidence=0.9,
                source_reliability=[metadata("E001")],
            ),
            ClaimVerification(
                claim_id="C002",
                claim_text="The company has no debt.",
                claim_type="fact",
                evidence_ids=["E002"],
                status="contradicted",
                supporting_evidence_ids=[],
                contradicting_evidence_ids=["E002"],
                explanation="Evidence E002 contradicts the claim.",
                confidence=0.85,
                source_reliability=[metadata("E002")],
            ),
        ],
        suspicious_evidence_ids=[],
        warnings=[],
    )


def make_input(quantitative_evidence_ids: list[str] | None = None) -> CROAgentInput:
    return CROAgentInput(
        ticker="RELIANCE.NS",
        forecast_horizon="12 months",
        benchmark="NIFTY 50",
        equity_report=EquityResearchOutput(
            summary=research_statement("Revenue increased."),
            unknowns=[],
            warnings=[],
            fundamentals=[research_statement("Revenue increased.")],
            revenue_profit_trends=[],
            financial_ratios=[],
            public_filings=[],
            company_news=[],
        ),
        macro_report=MacroStrategyOutput(
            summary=research_statement("The macro packet is limited."),
            unknowns=[],
            warnings=[],
            rbi_monetary_policy=[],
            inflation=[],
            interest_rates=[],
            economic_developments=[],
            sector_implications=[],
        ),
        bull_report=BullResearchOutput(
            summary=research_statement("The bull case cites revenue growth."),
            unknowns=[],
            warnings=[],
            supporting_arguments=[
                research_statement("Revenue increased.")
            ],
            catalysts=[],
            assumptions=[],
            invalidation_signals=[],
        ),
        bear_report=BearResearchOutput(
            summary=research_statement("The debt assertion is disputed.", "E002"),
            unknowns=[],
            warnings=[],
            financial_weaknesses=[
                research_statement("The debt assertion is disputed.", "E002")
            ],
            competitive_threats=[],
            valuation_concerns=[],
            macroeconomic_vulnerabilities=[],
            downside_scenarios=[],
            counter_evidence=[],
        ),
        quantitative_analysis=make_quant_analysis(),
        quantitative_evidence_ids=quantitative_evidence_ids or [],
        verification_report=make_verification_report(),
    )


def make_cro_report(
    *,
    summary: CROStatement | None = None,
    evidence_references: list[str] | None = None,
    insufficient_data: bool = False,
    expected_outperformance_pct: float | None = None,
) -> CROReport:
    supported = source_statement(
        "The verified revenue claim supports the positive case."
    )
    qualified = source_statement(
        "The debt assertion remains contradicted and is included only as a caveat.",
        evidence_id="E002",
        claim_id="C002",
        kind="qualified_unverified",
        qualification="Verification marked this claim contradicted.",
    )

    if insufficient_data:
        summary = unknown_statement(
            "Available verified evidence is insufficient for a directional forecast."
        )
        report_evidence_references = ["E002"]
    else:
        summary = summary or source_statement(
            "The evidence supports a cautious positive synthesis."
        )
        report_evidence_references = evidence_references or ["E001", "E002"]

    forecast = CROForecast(
        ticker="RELIANCE.NS",
        forecast_horizon="12 months",
        expected_direction="insufficient_data" if insufficient_data else "up",
        probability=None if insufficient_data else 0.62,
        probability_basis="subjective_uncalibrated_model_estimate",
        probability_unavailable_reason=(
            "Insufficient evidence to estimate direction."
            if insufficient_data
            else ""
        ),
        benchmark="NIFTY 50",
        expected_outperformance_pct=expected_outperformance_pct,
        outperformance_unavailable_reason=(
            ""
            if expected_outperformance_pct is not None
            else "Relative return evidence is insufficient."
        ),
        confidence_label="low" if insufficient_data else "medium",
        uncertainty="The estimate is sensitive to evidence quality and assumptions.",
        rationale=(
            unknown_statement("The forecast cannot be supported.")
            if insufficient_data
            else supported
        ),
        supporting_factors=[] if insufficient_data else [supported],
        counterarguments=[] if insufficient_data else [qualified],
        invalidation_conditions=[] if insufficient_data else [supported],
    )

    return CROReport(
        ticker="RELIANCE.NS",
        research_stance="insufficient_data" if insufficient_data else "balanced",
        summary=summary,
        agreement_status="none" if insufficient_data else "identified",
        agreements=[] if insufficient_data else [
            CROAgreement(
                topic="Reported revenue trend",
                agents=["equity_research", "bull_researcher"],
                statement=supported,
            )
        ],
        disagreement_status="insufficient_input" if insufficient_data else "identified",
        disagreements=[] if insufficient_data else [
            CRODisagreement(
                topic="Debt risk",
                bull_position=supported,
                bear_position=qualified,
                synthesis=qualified,
            )
        ],
        strongest_supporting_factors=[] if insufficient_data else [supported],
        strongest_opposing_factors=[] if insufficient_data else [qualified],
        qualified_claims=[qualified],
        forecast=forecast,
        unknowns=["The quant history is insufficient."],
        limitations=["The forecast is based on the supplied research packet."],
        risk_disclosures=[
            "Returns are not guaranteed. This is not personalized investment advice."
        ],
        probability_calibrated=False,
        returns_guaranteed=False,
        evidence_references=report_evidence_references,
    )


def test_cro_synthesizes_reports_and_emits_uncalibrated_forecast() -> None:
    provider = FakeProvider(make_cro_report())
    agent = CROAgent(provider)

    result = asyncio.run(agent.run(make_input(["E001"])))

    assert isinstance(result.output, CROReport)
    assert result.output.disagreement_status == "identified"
    assert result.output.disagreements[0].bear_position.kind == "qualified_unverified"
    assert result.output.forecast.probability == 0.62
    assert result.output.forecast.probability_basis == (
        "subjective_uncalibrated_model_estimate"
    )
    assert result.output.probability_calibrated is False
    assert result.output.returns_guaranteed is False
    assert result.output.evidence_references == ["E001", "E002"]
    assert provider.calls[0]["output_schema"] is CROReport
    assert "cannot override" not in provider.calls[0]["system_prompt"].lower()
    assert "uncalibrated model estimate" in provider.calls[0]["system_prompt"]


def test_cro_rejects_a_fact_based_on_a_contradicted_claim() -> None:
    report = make_cro_report(
        summary=source_statement(
            "The company has no debt.",
            evidence_id="E002",
            claim_id="C002",
        )
    )

    with pytest.raises(AgentOutputValidationError, match="only on supported"):
        asyncio.run(CROAgent(FakeProvider(report)).run(make_input(["E001"])))


def test_cro_rejects_fabricated_evidence_references() -> None:
    report = make_cro_report(
        summary=source_statement(
            "A fabricated claim.",
            evidence_id="E999",
            claim_id="C001",
        ),
        evidence_references=["E001", "E002", "E999"],
    )

    with pytest.raises(AgentOutputValidationError, match="not present in the input"):
        asyncio.run(CROAgent(FakeProvider(report)).run(make_input(["E001"])))


def test_cro_can_return_insufficient_data_without_inventing_probability() -> None:
    result = asyncio.run(
        CROAgent(FakeProvider(make_cro_report(insufficient_data=True))).run(
            make_input()
        )
    )

    assert result.output.research_stance == "insufficient_data"
    assert result.output.forecast.expected_direction == "insufficient_data"
    assert result.output.forecast.probability is None
    assert result.output.forecast.probability_unavailable_reason
    assert result.output.evidence_references == ["E002"]


def test_cro_input_rejects_quant_metrics_without_supported_source_evidence() -> None:
    with pytest.raises(ValueError, match="must be supported"):
        make_input(["E002"])


def test_cro_outperformance_requires_verifier_backed_quantitative_evidence() -> None:
    report = make_cro_report(expected_outperformance_pct=4.5)

    with pytest.raises(AgentOutputValidationError, match="requires cited"):
        asyncio.run(CROAgent(FakeProvider(report)).run(make_input()))

    result = asyncio.run(
        CROAgent(FakeProvider(report)).run(make_input(["E001"]))
    )
    assert result.output.forecast.expected_outperformance_pct == 4.5

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.analytics.schemas import QuantAnalysis
from app.evidence.models import ClaimVerification, VerificationReport
from app.schemas.research import (
    BearResearchOutput,
    BullResearchOutput,
    EquityResearchOutput,
    MacroStrategyOutput,
)

CROStatementKind = Literal[
    "fact",
    "interpretation",
    "hypothesis",
    "qualified_unverified",
    "unknown",
]
ResearchAgentName = Literal[
    "equity_research",
    "macro_strategy",
    "bull_researcher",
    "bear_researcher",
]


class CROAgentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticker: str = Field(min_length=1)
    forecast_horizon: str = Field(min_length=1, max_length=64)
    benchmark: str = Field(min_length=1)
    equity_report: EquityResearchOutput
    macro_report: MacroStrategyOutput
    bull_report: BullResearchOutput
    bear_report: BearResearchOutput
    quantitative_analysis: QuantAnalysis
    quantitative_evidence_ids: list[str] = Field(default_factory=list)
    verification_report: VerificationReport

    @model_validator(mode="after")
    def validate_source_evidence(self) -> "CROAgentInput":
        verification_claim_ids = [
            claim.claim_id for claim in self.verification_report.claims
        ]
        if len(verification_claim_ids) != len(set(verification_claim_ids)):
            raise ValueError("Verification claim IDs must be unique.")

        supported_evidence_ids = {
            evidence_id
            for claim in self.verification_report.claims
            if claim.status == "supported"
            for evidence_id in claim.supporting_evidence_ids
        }
        if len(self.quantitative_evidence_ids) != len(
            set(self.quantitative_evidence_ids)
        ):
            raise ValueError("Quantitative evidence IDs must be unique.")
        if not set(self.quantitative_evidence_ids).issubset(supported_evidence_ids):
            raise ValueError(
                "Quantitative evidence IDs must be supported by the verification "
                "report."
            )

        available_evidence_ids = {
            evidence_id
            for claim in self.verification_report.claims
            for evidence_id in (
                claim.evidence_ids
                + claim.supporting_evidence_ids
                + claim.contradicting_evidence_ids
            )
        }
        available_evidence_ids.update(
            metadata.evidence_id
            for claim in self.verification_report.claims
            for metadata in claim.source_reliability
        )
        available_evidence_ids.update(
            self.verification_report.suspicious_evidence_ids
        )
        unsupported_report_ids = (
            self.equity_report.referenced_evidence_ids()
            | self.macro_report.referenced_evidence_ids()
            | self.bull_report.referenced_evidence_ids()
            | self.bear_report.referenced_evidence_ids()
        ) - available_evidence_ids
        if unsupported_report_ids:
            missing = ", ".join(sorted(unsupported_report_ids))
            raise ValueError(
                f"Research reports reference evidence IDs absent from verification: "
                f"{missing}."
            )
        return self

    def verification_claim_map(self) -> dict[str, ClaimVerification]:
        return {
            claim.claim_id: claim for claim in self.verification_report.claims
        }

    def verified_evidence_ids(self) -> set[str]:
        return {
            evidence_id
            for claim in self.verification_report.claims
            if claim.status == "supported"
            for evidence_id in claim.supporting_evidence_ids
        }


class CROStatement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: CROStatementKind
    text: str = Field(min_length=1)
    evidence_ids: list[str]
    verification_claim_ids: list[str]
    qualification: str

    @model_validator(mode="after")
    def validate_statement_references(self) -> "CROStatement":
        if self.kind == "unknown":
            if self.evidence_ids or self.verification_claim_ids:
                raise ValueError("Unknown statements must not assert evidence.")
        elif self.kind != "qualified_unverified" and not self.evidence_ids:
            raise ValueError("Research statements require evidence IDs.")
        if self.kind == "qualified_unverified":
            if not self.verification_claim_ids or not self.qualification.strip():
                raise ValueError(
                    "Unverified claims must reference verification claims and "
                    "include an explicit qualification."
                )
        if len(self.evidence_ids) != len(set(self.evidence_ids)):
            raise ValueError("CRO evidence IDs must be unique per statement.")
        if len(self.verification_claim_ids) != len(
            set(self.verification_claim_ids)
        ):
            raise ValueError("Verification claim IDs must be unique per statement.")
        return self


class CROAgreement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str = Field(min_length=1)
    agents: list[ResearchAgentName] = Field(min_length=2)
    statement: CROStatement

    @model_validator(mode="after")
    def require_distinct_agents(self) -> "CROAgreement":
        if len(self.agents) != len(set(self.agents)):
            raise ValueError("Agreement agent names must be unique.")
        return self


class CRODisagreement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str = Field(min_length=1)
    bull_position: CROStatement
    bear_position: CROStatement
    synthesis: CROStatement


class CROForecast(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticker: str = Field(min_length=1)
    forecast_horizon: str = Field(min_length=1, max_length=64)
    expected_direction: Literal["up", "flat", "down", "insufficient_data"]
    probability: float | None = Field(
        default=None,
        ge=0,
        le=1,
        allow_inf_nan=False,
        description=(
            "Subjective probability that the stated direction occurs over "
            "the forecast horizon; it is not a calibrated statistic."
        ),
    )
    probability_basis: Literal["subjective_uncalibrated_model_estimate"]
    probability_unavailable_reason: str
    benchmark: str = Field(min_length=1)
    expected_outperformance_pct: float | None = Field(
        default=None,
        allow_inf_nan=False,
    )
    outperformance_unavailable_reason: str
    confidence_label: Literal["low", "medium", "high"]
    uncertainty: str = Field(min_length=1)
    rationale: CROStatement
    supporting_factors: list[CROStatement]
    counterarguments: list[CROStatement]
    invalidation_conditions: list[CROStatement]

    @model_validator(mode="after")
    def validate_forecast_estimates(self) -> "CROForecast":
        if self.expected_direction == "insufficient_data":
            if self.probability is not None or not self.probability_unavailable_reason:
                raise ValueError(
                    "An insufficient-data forecast must omit probability and "
                    "explain why."
                )
        elif self.probability is None or self.probability_unavailable_reason:
            raise ValueError(
                "A directional forecast requires an uncalibrated probability "
                "estimate and no unavailable reason."
            )
        elif self.rationale.kind == "unknown":
            raise ValueError(
                "A directional forecast requires an evidence-linked rationale."
            )
        if self.expected_direction != "insufficient_data" and (
            not self.supporting_factors
            or not self.counterarguments
            or not self.invalidation_conditions
        ):
            raise ValueError(
                "A directional forecast requires supporting factors, "
                "counterarguments, and invalidation conditions."
            )

        if self.expected_outperformance_pct is None:
            if not self.outperformance_unavailable_reason:
                raise ValueError(
                    "Unavailable expected outperformance requires a reason."
                )
        elif self.outperformance_unavailable_reason:
            raise ValueError(
                "An outperformance estimate cannot include an unavailable reason."
            )
        return self


class CROReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticker: str = Field(min_length=1)
    research_stance: Literal[
        "positive",
        "balanced",
        "cautious",
        "insufficient_data",
    ]
    summary: CROStatement
    agreement_status: Literal["identified", "none", "insufficient_input"]
    agreements: list[CROAgreement]
    disagreement_status: Literal["identified", "none", "insufficient_input"]
    disagreements: list[CRODisagreement]
    strongest_supporting_factors: list[CROStatement]
    strongest_opposing_factors: list[CROStatement]
    qualified_claims: list[CROStatement]
    forecast: CROForecast
    unknowns: list[str]
    limitations: list[str]
    risk_disclosures: list[str] = Field(min_length=1)
    probability_calibrated: Literal[False]
    returns_guaranteed: Literal[False]
    evidence_references: list[str]

    @model_validator(mode="after")
    def validate_report_consistency(self) -> "CROReport":
        if bool(self.agreements) != (self.agreement_status == "identified"):
            raise ValueError("Agreement status must match the agreements list.")
        if bool(self.disagreements) != (
            self.disagreement_status == "identified"
        ):
            raise ValueError("Disagreement status must match the disagreements list.")
        if (self.research_stance == "insufficient_data") != (
            self.forecast.expected_direction == "insufficient_data"
        ):
            raise ValueError(
                "Insufficient-data stance and forecast direction must agree."
            )
        if any(statement.kind != "qualified_unverified" for statement in self.qualified_claims):
            raise ValueError("qualified_claims may contain only qualified statements.")
        if any(
            statement.kind == "qualified_unverified"
            and statement not in self.qualified_claims
            for statement in self.statements()
        ):
            raise ValueError(
                "Every qualified statement must appear in qualified_claims."
            )
        if not any(
            "returns are not guaranteed" in disclosure.casefold()
            for disclosure in self.risk_disclosures
        ):
            raise ValueError(
                "Risk disclosures must state that returns are not guaranteed."
            )
        if self.forecast.ticker.casefold() != self.ticker.casefold():
            raise ValueError("Forecast ticker must match the CRO report ticker.")
        expected_references = {
            evidence_id
            for statement in _collect_cro_statements(self)
            for evidence_id in statement.evidence_ids
        }
        if len(self.evidence_references) != len(set(self.evidence_references)):
            raise ValueError("Report evidence references must be unique.")
        if set(self.evidence_references) != expected_references:
            raise ValueError(
                "Report evidence references must exactly match cited statements."
            )
        return self

    def statements(self) -> list[CROStatement]:
        return _collect_cro_statements(self)


def _collect_cro_statements(value: object) -> list[CROStatement]:
    if isinstance(value, CROStatement):
        return [value]
    if isinstance(value, BaseModel):
        statements: list[CROStatement] = []
        for field_name in type(value).model_fields:
            statements.extend(_collect_cro_statements(getattr(value, field_name)))
        return statements
    if isinstance(value, list):
        statements = []
        for item in value:
            statements.extend(_collect_cro_statements(item))
        return statements
    return []

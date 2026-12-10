from datetime import datetime
from typing import Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, model_validator

ResearchStatementKind = Literal[
    "fact",
    "interpretation",
    "assumption",
    "hypothesis",
    "unknown",
]


class ResearchEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(min_length=1)
    source_name: str = Field(min_length=1)
    source_type: str = Field(min_length=1)
    source_url: AnyHttpUrl | None = None
    published_at: datetime | None = None
    retrieved_at: datetime | None = None
    title: str | None = None
    content: str = Field(min_length=1)
    verification_status: Literal["pending", "verified", "flagged"] = "pending"


class PriorResearch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_name: str = Field(min_length=1)
    content: str = Field(min_length=1)
    evidence_ids: list[str] = Field(default_factory=list)


class ResearchAgentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: str = Field(min_length=1)
    ticker: str | None = None
    sector: str | None = None
    task: str = Field(min_length=1)
    evidence: list[ResearchEvidence] = Field(default_factory=list)
    prior_research: list[PriorResearch] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_evidence_references(self) -> "ResearchAgentInput":
        evidence_ids = [item.evidence_id for item in self.evidence]
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("Evidence IDs must be unique within an input packet.")

        known_ids = set(evidence_ids)
        unknown_references = {
            evidence_id
            for research in self.prior_research
            for evidence_id in research.evidence_ids
            if evidence_id not in known_ids
        }
        if unknown_references:
            missing = ", ".join(sorted(unknown_references))
            raise ValueError(
                f"Prior research references evidence IDs not in the packet: {missing}."
            )
        return self


class ResearchStatement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: ResearchStatementKind
    text: str = Field(min_length=1)
    evidence_ids: list[str]

    @model_validator(mode="after")
    def require_evidence_for_assertions(self) -> "ResearchStatement":
        if self.kind != "unknown" and not self.evidence_ids:
            raise ValueError(
                "Facts, interpretations, assumptions, and hypotheses require "
                "at least one evidence ID."
            )
        return self


class ResearchOutputBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: ResearchStatement
    unknowns: list[str]
    warnings: list[str]

    def referenced_evidence_ids(self) -> set[str]:
        return {
            evidence_id
            for statement in self.statements()
            for evidence_id in statement.evidence_ids
        }

    def statements(self) -> list[ResearchStatement]:
        return _collect_statements(self)


class EquityResearchOutput(ResearchOutputBase):
    fundamentals: list[ResearchStatement]
    revenue_profit_trends: list[ResearchStatement]
    financial_ratios: list[ResearchStatement]
    public_filings: list[ResearchStatement]
    company_news: list[ResearchStatement]


class MacroStrategyOutput(ResearchOutputBase):
    rbi_monetary_policy: list[ResearchStatement]
    inflation: list[ResearchStatement]
    interest_rates: list[ResearchStatement]
    economic_developments: list[ResearchStatement]
    sector_implications: list[ResearchStatement]


class BullResearchOutput(ResearchOutputBase):
    supporting_arguments: list[ResearchStatement]
    catalysts: list[ResearchStatement]
    assumptions: list[ResearchStatement]
    invalidation_signals: list[ResearchStatement]


class BearResearchOutput(ResearchOutputBase):
    financial_weaknesses: list[ResearchStatement]
    competitive_threats: list[ResearchStatement]
    valuation_concerns: list[ResearchStatement]
    macroeconomic_vulnerabilities: list[ResearchStatement]
    downside_scenarios: list[ResearchStatement]
    counter_evidence: list[ResearchStatement]


def _collect_statements(value: object) -> list[ResearchStatement]:
    if isinstance(value, ResearchStatement):
        return [value]
    if isinstance(value, BaseModel):
        statements: list[ResearchStatement] = []
        for field_name in type(value).model_fields:
            statements.extend(_collect_statements(getattr(value, field_name)))
        return statements
    if isinstance(value, list):
        statements = []
        for item in value:
            statements.extend(_collect_statements(item))
        return statements
    return []

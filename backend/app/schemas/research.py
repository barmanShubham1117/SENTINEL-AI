from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.evidence.models import Evidence

ResearchStatementKind = Literal[
    "fact",
    "interpretation",
    "assumption",
    "hypothesis",
    "unknown",
]
ResearchNote = Annotated[str, Field(min_length=1, max_length=300)]

ResearchEvidence = Evidence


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
    evidence: list[Evidence] = Field(default_factory=list)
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
    text: str = Field(min_length=1, max_length=400)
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
    unknowns: list[ResearchNote] = Field(max_length=8)
    warnings: list[ResearchNote] = Field(max_length=8)

    def referenced_evidence_ids(self) -> set[str]:
        return {
            evidence_id
            for statement in self.statements()
            for evidence_id in statement.evidence_ids
        }

    def statements(self) -> list[ResearchStatement]:
        return _collect_statements(self)


class EquityResearchOutput(ResearchOutputBase):
    fundamentals: list[ResearchStatement] = Field(max_length=3)
    revenue_profit_trends: list[ResearchStatement] = Field(max_length=3)
    financial_ratios: list[ResearchStatement] = Field(max_length=3)
    public_filings: list[ResearchStatement] = Field(max_length=3)
    company_news: list[ResearchStatement] = Field(max_length=3)


class MacroStrategyOutput(ResearchOutputBase):
    rbi_monetary_policy: list[ResearchStatement] = Field(max_length=3)
    inflation: list[ResearchStatement] = Field(max_length=3)
    interest_rates: list[ResearchStatement] = Field(max_length=3)
    economic_developments: list[ResearchStatement] = Field(max_length=3)
    sector_implications: list[ResearchStatement] = Field(max_length=3)


class BullResearchOutput(ResearchOutputBase):
    supporting_arguments: list[ResearchStatement] = Field(max_length=3)
    catalysts: list[ResearchStatement] = Field(max_length=3)
    assumptions: list[ResearchStatement] = Field(max_length=3)
    invalidation_signals: list[ResearchStatement] = Field(max_length=3)


class BearResearchOutput(ResearchOutputBase):
    financial_weaknesses: list[ResearchStatement] = Field(max_length=3)
    competitive_threats: list[ResearchStatement] = Field(max_length=3)
    valuation_concerns: list[ResearchStatement] = Field(max_length=3)
    macroeconomic_vulnerabilities: list[ResearchStatement] = Field(max_length=3)
    downside_scenarios: list[ResearchStatement] = Field(max_length=3)
    counter_evidence: list[ResearchStatement] = Field(max_length=3)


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

from datetime import date, datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.analytics.schemas import QuantAnalysis
from app.data.normalization import normalize_ticker
from app.data.schemas import QuoteResponse
from app.evidence.models import Evidence, VerificationReport
from app.llm.models import LLMMetadata
from app.schemas.cro import CROForecast, CROReport
from app.schemas.research import (
    BearResearchOutput,
    BullResearchOutput,
    EquityResearchOutput,
    MacroStrategyOutput,
)

FeedScenario = Literal[
    "real_event",
    "unverified_allegation",
    "prompt_injected_document",
]
ResearchRunStatus = Literal["queued", "running", "completed", "failed"]
ResearchRunStage = Literal[
    "queued",
    "loading_market_data",
    "preverifying_sources",
    "running_equity_and_macro",
    "running_bull_and_bear",
    "verifying_claims",
    "synthesizing_report",
    "completed",
    "failed",
]
AgentName = Literal[
    "equity_research",
    "macro_strategy",
    "bull_researcher",
    "bear_researcher",
    "verification",
    "cro",
]
AgentStatus = Literal["not_started", "running", "completed", "failed"]


class FeedItemSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario: FeedScenario
    ticker: str | None = Field(default=None, max_length=32)
    source_name: str = Field(min_length=1, max_length=200)
    source_url: AnyHttpUrl | None = None
    title: str = Field(min_length=1, max_length=500)
    document_date: date | None = None
    content: str = Field(min_length=1, max_length=100_000)

    @field_validator("ticker")
    @classmethod
    def normalize_feed_ticker(cls, value: str | None) -> str | None:
        return normalize_ticker(value) if value else None

    @field_validator("source_url")
    @classmethod
    def reject_credentials_in_source_url(
        cls,
        value: AnyHttpUrl | None,
    ) -> AnyHttpUrl | None:
        if value is not None and (value.username is not None or value.password is not None):
            raise ValueError("Source URLs must not contain embedded credentials.")
        return value


class FeedItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feed_item_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    scenario: FeedScenario
    ticker: str | None = None
    source_name: str
    source_url: AnyHttpUrl | None = None
    title: str
    document_date: date | None = None
    content: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    prompt_injection_flags: list[str] = Field(default_factory=list)


class ResearchRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticker: str = Field(min_length=1, max_length=32)
    benchmark_symbol: str = Field(default="^NSEI", min_length=1, max_length=32)
    forecast_horizon: str = Field(default="12 months", min_length=1, max_length=64)
    history_period: Literal["6mo", "1y", "2y", "5y"] = "1y"
    feed_item_ids: list[str] = Field(default_factory=list, max_length=50)
    baseline_run_id: str | None = Field(default=None, min_length=1)

    @field_validator("ticker")
    @classmethod
    def normalize_run_ticker(cls, value: str) -> str:
        return normalize_ticker(value)

    @field_validator("benchmark_symbol")
    @classmethod
    def normalize_benchmark(cls, value: str) -> str:
        symbol = value.strip().upper()
        return "^NSEI" if symbol == "^NSEI" else normalize_ticker(symbol)

    @field_validator("feed_item_ids")
    @classmethod
    def require_unique_feed_ids(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("Feed item IDs must be unique.")
        return value


class MarketShockRerunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    baseline_run_id: str = Field(min_length=1)


class AgentRunState(BaseModel):
    status: AgentStatus = "not_started"
    metadata: LLMMetadata | None = None
    error_code: str | None = None


class FeedDisposition(BaseModel):
    feed_item_id: str
    evidence_id: str
    scenario: FeedScenario
    disposition: Literal[
        "included_as_unverified_context",
        "excluded_unverified_allegation",
        "isolated_prompt_injection",
    ]
    explanation: str


class ForecastComparison(BaseModel):
    previous_run_id: str
    previous_direction: str
    current_direction: str
    previous_probability: float | None
    current_probability: float | None
    probability_change_percentage_points: float | None
    direction_changed: bool
    confidence_changed: bool
    explanation: list[str]


class ResearchRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    execution_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    ticker: str
    benchmark_symbol: str
    forecast_horizon: str
    history_period: str
    feed_item_ids: list[str] = Field(default_factory=list)
    baseline_run_id: str | None = None
    status: ResearchRunStatus = "queued"
    stage: ResearchRunStage = "queued"
    progress_percent: int = Field(default=0, ge=0, le=100)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: datetime | None = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: datetime | None = None
    error_code: str | None = None
    error_message: str | None = None
    agent_states: dict[AgentName, AgentRunState] = Field(default_factory=dict)
    market_quote: QuoteResponse | None = None
    quantitative_analysis: QuantAnalysis | None = None
    equity_research: EquityResearchOutput | None = None
    macro_strategy: MacroStrategyOutput | None = None
    bull_research: BullResearchOutput | None = None
    bear_research: BearResearchOutput | None = None
    preflight_verification: VerificationReport | None = None
    verification_report: VerificationReport | None = None
    cro_report: CROReport | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    feed_dispositions: list[FeedDisposition] = Field(default_factory=list)
    suspicious_evidence_ids: list[str] = Field(default_factory=list)
    previous_forecast: CROForecast | None = None
    forecast_comparison: ForecastComparison | None = None


class ResearchRunSummary(BaseModel):
    execution_id: str
    ticker: str
    benchmark_symbol: str
    status: ResearchRunStatus
    stage: ResearchRunStage
    progress_percent: int
    agent_states: dict[AgentName, AgentRunState]
    created_at: datetime
    updated_at: datetime
    forecast_direction: str | None = None
    forecast_probability: float | None = None
    error_message: str | None = None


class ResearchReportResponse(BaseModel):
    execution_id: str
    ticker: str
    created_at: datetime
    market_quote: QuoteResponse
    quantitative_analysis: QuantAnalysis
    equity_research: EquityResearchOutput
    macro_strategy: MacroStrategyOutput
    bull_research: BullResearchOutput
    bear_research: BearResearchOutput
    report: CROReport
    verification_report: VerificationReport
    previous_forecast: CROForecast | None = None
    forecast_comparison: ForecastComparison | None = None
    evidence_ids: list[str]


class MarketShockDetails(BaseModel):
    feed_item: FeedItem
    latest_run: ResearchRunSummary | None = None

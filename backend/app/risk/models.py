from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ShockPercentage = Annotated[
    float,
    Field(ge=-100, le=100, allow_inf_nan=False),
]


class RiskLimits(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    max_single_stock_allocation_pct: float = Field(default=10.0, gt=0, le=100)
    max_sector_allocation_pct: float = Field(default=25.0, gt=0, le=100)
    max_portfolio_drawdown_pct: float = Field(default=10.0, ge=0, le=100)
    max_positions: int = Field(default=10, ge=1)


class PriceObservation(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    timestamp: datetime
    close: float = Field(
        gt=0,
        description="User-supplied historical mark; not fetched as a live quote.",
    )


class PortfolioValueObservation(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    timestamp: datetime
    value: float = Field(
        gt=0,
        description="User-supplied portfolio valuation at the stated timestamp.",
    )


class PaperPosition(BaseModel):
    model_config = ConfigDict(
        allow_inf_nan=False,
        extra="forbid",
        revalidate_instances="always",
    )

    ticker: str = Field(min_length=1, max_length=32)
    sector: str = Field(min_length=1, max_length=128)
    quantity: int = Field(gt=0)
    average_cost: float = Field(gt=0)
    current_price: float = Field(
        gt=0,
        description="User-supplied paper valuation mark, not a live quote.",
    )
    price_history: list[PriceObservation] = Field(default_factory=list)

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Ticker must not be empty.")
        return normalized.upper()

    @field_validator("sector")
    @classmethod
    def normalize_sector(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Sector must not be empty.")
        return normalized


class PaperPortfolio(BaseModel):
    model_config = ConfigDict(
        allow_inf_nan=False,
        extra="forbid",
        validate_assignment=True,
        revalidate_instances="always",
    )

    portfolio_id: str = Field(default="default", min_length=1, max_length=128)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    paper_trading_only: Literal[True] = True
    cash_balance: float = Field(ge=0)
    positions: list[PaperPosition] = Field(default_factory=list)
    history: list[PortfolioValueObservation] = Field(default_factory=list)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @field_validator("portfolio_id")
    @classmethod
    def normalize_portfolio_id(cls, value: str) -> str:
        return _normalize_portfolio_id(value)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()

    @model_validator(mode="after")
    def validate_positions(self) -> "PaperPortfolio":
        tickers = [position.ticker.casefold() for position in self.positions]
        if len(tickers) != len(set(tickers)):
            raise ValueError("A portfolio may contain only one position per ticker.")
        portfolio_value = self.cash_balance + sum(
            position.quantity * position.current_price
            for position in self.positions
        )
        if portfolio_value <= 0:
            raise ValueError("Portfolio value must be greater than zero.")
        return self


class PortfolioCreateRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    portfolio_id: str = Field(default="default", min_length=1, max_length=128)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    cash_balance: float = Field(ge=0)
    positions: list[PaperPosition] = Field(default_factory=list)
    history: list[PortfolioValueObservation] = Field(default_factory=list)

    @field_validator("portfolio_id")
    @classmethod
    def normalize_create_portfolio_id(cls, value: str) -> str:
        return _normalize_portfolio_id(value)

    @model_validator(mode="after")
    def require_positive_portfolio_value(self) -> "PortfolioCreateRequest":
        portfolio_value = self.cash_balance + sum(
            position.quantity * position.current_price
            for position in self.positions
        )
        if portfolio_value <= 0:
            raise ValueError("Portfolio value must be greater than zero.")
        return self


class PositionUpsertRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    portfolio_id: str = Field(default="default", min_length=1, max_length=128)
    ticker: str = Field(min_length=1, max_length=32)
    sector: str = Field(min_length=1, max_length=128)
    quantity: int = Field(gt=0)
    current_price: float = Field(
        gt=0,
        description="User-supplied paper valuation mark; no order is submitted.",
    )
    price_history: list[PriceObservation] | None = None

    @field_validator("portfolio_id")
    @classmethod
    def normalize_position_portfolio_id(cls, value: str) -> str:
        return _normalize_portfolio_id(value)

    @field_validator("ticker")
    @classmethod
    def normalize_position_ticker(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Ticker must not be empty.")
        return normalized.upper()

    @field_validator("sector")
    @classmethod
    def normalize_position_sector(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Sector must not be empty.")
        return normalized


class PositionSizeRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    portfolio_id: str = Field(default="default", min_length=1, max_length=128)
    ticker: str = Field(min_length=1, max_length=32)
    sector: str = Field(min_length=1, max_length=128)
    price: float = Field(gt=0)
    requested_allocation_pct: float = Field(gt=0, le=100)

    @field_validator("portfolio_id")
    @classmethod
    def normalize_size_portfolio_id(cls, value: str) -> str:
        return _normalize_portfolio_id(value)

    @field_validator("ticker")
    @classmethod
    def normalize_size_ticker(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Ticker must not be empty.")
        return normalized.upper()

    @field_validator("sector")
    @classmethod
    def normalize_request_sector(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Sector must not be empty.")
        return normalized


class StressScenario(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    name: str = Field(min_length=1, max_length=128)
    description: str = Field(min_length=1, max_length=1000)
    ticker_shocks_pct: dict[str, ShockPercentage] = Field(default_factory=dict)
    sector_shocks_pct: dict[str, ShockPercentage] = Field(default_factory=dict)
    default_shock_pct: ShockPercentage | None = None

    @model_validator(mode="after")
    def require_shock(self) -> "StressScenario":
        if (
            not self.ticker_shocks_pct
            and not self.sector_shocks_pct
            and self.default_shock_pct is None
        ):
            raise ValueError("A stress scenario must define at least one shock.")
        return self


class RiskAnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    portfolio_id: str = Field(default="default", min_length=1, max_length=128)
    scenarios: list[StressScenario] = Field(default_factory=list)

    @field_validator("portfolio_id")
    @classmethod
    def normalize_analysis_portfolio_id(cls, value: str) -> str:
        return _normalize_portfolio_id(value)


class PortfolioHistoryUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    portfolio_id: str = Field(default="default", min_length=1, max_length=128)
    observations: list[PortfolioValueObservation] = Field(min_length=1)

    @field_validator("portfolio_id")
    @classmethod
    def normalize_history_portfolio_id(cls, value: str) -> str:
        return _normalize_portfolio_id(value)


class RiskMetric(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    value: float | None
    reason: str | None = None

    @model_validator(mode="after")
    def validate_result(self) -> "RiskMetric":
        if self.value is None and not self.reason:
            raise ValueError("An unavailable risk metric must include a reason.")
        if self.value is not None and self.reason is not None:
            raise ValueError("A calculated risk metric cannot include a reason.")
        return self


class PositionExposure(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    ticker: str
    sector: str
    quantity: int
    current_price: float
    market_value: float
    allocation_pct: float
    cost_basis: float
    unrealized_pnl: float
    unrealized_pnl_pct: float


class SectorExposure(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    sector: str
    market_value: float
    allocation_pct: float
    position_count: int


class PortfolioConcentration(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    hhi: float | None
    effective_position_count: float | None
    reason: str | None = None


class HistoricalValuePoint(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    timestamp: datetime
    value: float
    drawdown_pct: float


class CorrelationPair(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    ticker_a: str
    ticker_b: str
    correlation: float = Field(ge=-1, le=1)


class CorrelationRisk(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    average_absolute_correlation: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )
    maximum_absolute_correlation: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )
    pairs: list[CorrelationPair] = Field(default_factory=list)
    reason: str | None = None


class StressPositionImpact(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    ticker: str
    shock_pct: float
    pnl: float
    value_after: float


class StressScenarioResult(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    name: str
    description: str
    position_impacts: list[StressPositionImpact]
    portfolio_pnl: float
    loss_amount: float
    loss_pct: float
    portfolio_value_after: float


class RiskLimitViolation(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    code: str
    message: str
    actual_pct: float | None = None
    limit_pct: float | None = None


class PositionSizeProposal(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    ticker: str
    sector: str
    requested_allocation_pct: float
    price: float
    shares_to_add: int
    notional_value: float
    resulting_position_allocation_pct: float
    resulting_sector_allocation_pct: float
    remaining_cash: float


class PortfolioRiskReport(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    portfolio_id: str
    currency: str
    paper_trading_only: Literal[True] = True
    as_of: datetime
    portfolio_value: float
    invested_market_value: float
    cash_balance: float
    position_exposures: list[PositionExposure]
    sector_exposures: list[SectorExposure]
    concentration: PortfolioConcentration
    annualized_volatility_pct: RiskMetric
    maximum_drawdown_pct: RiskMetric
    historical_values: list[HistoricalValuePoint]
    correlation_risk: CorrelationRisk
    stress_scenarios: list[StressScenarioResult]
    risk_limits: RiskLimits
    limit_violations: list[RiskLimitViolation]
    warnings: list[str] = Field(default_factory=list)


class PortfolioView(BaseModel):
    portfolio: PaperPortfolio
    risk: PortfolioRiskReport


def _normalize_portfolio_id(value: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise ValueError("Portfolio ID must not be empty.")
    if normalized.casefold() == "default":
        return "default"
    return normalized.upper()

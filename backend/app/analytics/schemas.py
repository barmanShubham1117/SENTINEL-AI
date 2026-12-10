from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SeriesPoint(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    timestamp: datetime
    value: float


class SeriesMetric(BaseModel):
    values: list[SeriesPoint] | None
    reason: str | None = None

    @model_validator(mode="after")
    def validate_result(self) -> "SeriesMetric":
        if self.values is None and not self.reason:
            raise ValueError("An unavailable metric must include a reason")
        if self.values is not None and (not self.values or self.reason is not None):
            raise ValueError("A calculated metric must include values and no reason")
        return self


class MacdPoint(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    timestamp: datetime
    macd: float
    signal: float
    histogram: float


class MacdMetric(BaseModel):
    values: list[MacdPoint] | None
    reason: str | None = None

    @model_validator(mode="after")
    def validate_result(self) -> "MacdMetric":
        if self.values is None and not self.reason:
            raise ValueError("An unavailable metric must include a reason")
        if self.values is not None and (not self.values or self.reason is not None):
            raise ValueError("A calculated metric must include values and no reason")
        return self


class ScalarMetric(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    value: float | None
    reason: str | None = None

    @model_validator(mode="after")
    def validate_result(self) -> "ScalarMetric":
        if self.value is None and not self.reason:
            raise ValueError("An unavailable metric must include a reason")
        if self.value is not None and self.reason is not None:
            raise ValueError("A calculated metric cannot include an unavailable reason")
        return self


class CalculationPeriod(BaseModel):
    start: datetime
    end: datetime
    observations: int = Field(ge=1)
    benchmark_observations: int = Field(ge=0)


class AnnualizationAssumptions(BaseModel):
    trading_days_per_year: int = Field(default=252, gt=0)
    risk_free_rate: float = Field(default=0.0, allow_inf_nan=False)


class IndicatorAssumptions(BaseModel):
    return_method: str = "simple"
    moving_average_windows: tuple[int, int] = (20, 50)
    rsi_period: int = Field(default=14, gt=0)
    macd_fast_period: int = Field(default=12, gt=0)
    macd_slow_period: int = Field(default=26, gt=0)
    macd_signal_period: int = Field(default=9, gt=0)


class QuantAnalysis(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    symbol: str
    benchmark_symbol: str | None
    calculation_period: CalculationPeriod
    annualization_assumptions: AnnualizationAssumptions
    indicator_assumptions: IndicatorAssumptions
    daily_returns: SeriesMetric
    cumulative_returns: SeriesMetric
    moving_average_20: SeriesMetric
    moving_average_50: SeriesMetric
    rsi: SeriesMetric
    macd: MacdMetric
    annualized_volatility: ScalarMetric
    maximum_drawdown: ScalarMetric
    beta: ScalarMetric
    correlation: ScalarMetric
    sharpe_ratio: ScalarMetric
    warnings: list[str] = Field(default_factory=list)

from collections.abc import Sequence
from typing import Any

import numpy as np
import pandas as pd
from pydantic import ValidationError

from app.analytics.schemas import (
    AnnualizationAssumptions,
    CalculationPeriod,
    IndicatorAssumptions,
    MacdMetric,
    MacdPoint,
    QuantAnalysis,
    ScalarMetric,
    SeriesMetric,
    SeriesPoint,
)
from app.data.schemas import OHLCVBar
from app.logging_config import get_logger

logger = get_logger(__name__)
_TRADING_DAYS_PER_YEAR = 252
_RISK_FREE_RATE = 0.0
_RSI_PERIOD = 14
_MACD_FAST_PERIOD = 12
_MACD_SLOW_PERIOD = 26
_MACD_SIGNAL_PERIOD = 9


class QuantAnalyticsEngine:
    def analyze(
        self,
        prices: Sequence[OHLCVBar],
        benchmark_prices: Sequence[OHLCVBar] | None = None,
        *,
        symbol: str,
        benchmark_symbol: str | None = "^NSEI",
    ) -> QuantAnalysis:
        close, warnings = self._validated_close_series(prices, "asset")
        benchmark_close = pd.Series(dtype=float, name="benchmark")
        if benchmark_prices:
            benchmark_close, benchmark_warnings = self._validated_close_series(
                benchmark_prices,
                "benchmark",
            )
            warnings.extend(benchmark_warnings)
        else:
            warnings.append("Benchmark price data is unavailable or empty.")

        returns = close.pct_change(fill_method=None).dropna()
        benchmark_returns = benchmark_close.pct_change(fill_method=None).dropna()

        daily_returns = self._series_metric(
            returns,
            "At least two daily closes are required to calculate returns.",
        )
        cumulative_returns = self._series_metric(
            close / close.iloc[0] - 1,
            "At least two daily closes are required to calculate cumulative returns.",
        ) if len(close) >= 2 else self._unavailable_series(
            "At least two daily closes are required to calculate cumulative returns."
        )
        moving_average_20 = self._moving_average(close, 20)
        moving_average_50 = self._moving_average(close, 50)
        rsi = self._rsi(close)
        macd = self._macd(close)

        annualized_volatility = self._annualized_volatility(returns)
        maximum_drawdown = self._maximum_drawdown(close)
        beta, correlation, alignment_warning = self._benchmark_metrics(
            returns,
            benchmark_returns,
        )
        sharpe_ratio = self._sharpe_ratio(returns)

        if alignment_warning:
            warnings.append(alignment_warning)
        warnings.extend(
            self._metric_warnings(
                {
                    "daily returns": daily_returns,
                    "cumulative returns": cumulative_returns,
                    "20-day moving average": moving_average_20,
                    "50-day moving average": moving_average_50,
                    "RSI": rsi,
                    "MACD": macd,
                    "annualized volatility": annualized_volatility,
                    "maximum drawdown": maximum_drawdown,
                    "beta": beta,
                    "correlation": correlation,
                    "Sharpe ratio": sharpe_ratio,
                }
            )
        )
        warnings.append(
            "Calculations use supplied observations only; missing prices are not "
            "filled or interpolated."
        )

        result = QuantAnalysis(
            symbol=symbol,
            benchmark_symbol=benchmark_symbol,
            calculation_period=CalculationPeriod(
                start=close.index[0].to_pydatetime(),
                end=close.index[-1].to_pydatetime(),
                observations=len(close),
                benchmark_observations=len(benchmark_close),
            ),
            annualization_assumptions=AnnualizationAssumptions(
                trading_days_per_year=_TRADING_DAYS_PER_YEAR,
                risk_free_rate=_RISK_FREE_RATE,
            ),
            indicator_assumptions=IndicatorAssumptions(
                rsi_period=_RSI_PERIOD,
                macd_fast_period=_MACD_FAST_PERIOD,
                macd_slow_period=_MACD_SLOW_PERIOD,
                macd_signal_period=_MACD_SIGNAL_PERIOD,
            ),
            daily_returns=daily_returns,
            cumulative_returns=cumulative_returns,
            moving_average_20=moving_average_20,
            moving_average_50=moving_average_50,
            rsi=rsi,
            macd=macd,
            annualized_volatility=annualized_volatility,
            maximum_drawdown=maximum_drawdown,
            beta=beta,
            correlation=correlation,
            sharpe_ratio=sharpe_ratio,
            warnings=list(dict.fromkeys(warnings)),
        )
        logger.info(
            "Quantitative analysis completed symbol=%s observations=%d "
            "benchmark_observations=%d warning_count=%d",
            symbol,
            len(close),
            len(benchmark_close),
            len(result.warnings),
        )
        return result

    @staticmethod
    def _validated_close_series(
        bars: Sequence[OHLCVBar],
        label: str,
    ) -> tuple[pd.Series, list[str]]:
        if not bars:
            raise ValueError(f"{label.capitalize()} price data must not be empty.")

        try:
            validated = [OHLCVBar.model_validate(bar) for bar in bars]
        except ValidationError as exc:
            logger.warning(
                "Quantitative input validation failed series=%s error_type=%s",
                label,
                type(exc).__name__,
            )
            raise ValueError(f"{label.capitalize()} OHLCV data is invalid.") from exc

        timestamps = pd.to_datetime(
            [bar.timestamp for bar in validated],
            utc=True,
            errors="coerce",
        )
        if timestamps.isna().any():
            raise ValueError(f"{label.capitalize()} data contains invalid timestamps.")

        index = pd.DatetimeIndex(timestamps).normalize()
        if index.has_duplicates:
            raise ValueError(
                f"{label.capitalize()} data must contain at most one bar per day."
            )

        warnings: list[str] = []
        if not index.is_monotonic_increasing:
            warnings.append(
                f"{label.capitalize()} observations were sorted chronologically."
            )

        if any(bar.volume is None for bar in validated):
            warnings.append(
                f"{label.capitalize()} data has missing volume; price-based metrics "
                "were calculated without volume."
            )

        series = pd.Series(
            [bar.close for bar in validated],
            index=index,
            dtype="float64",
            name=label,
        ).sort_index()
        return series, warnings

    @staticmethod
    def _series_metric(series: pd.Series, insufficient_reason: str) -> SeriesMetric:
        finite = series.replace([np.inf, -np.inf], np.nan).dropna()
        if finite.empty:
            return QuantAnalyticsEngine._unavailable_series(insufficient_reason)
        return SeriesMetric(
            values=[
                SeriesPoint(timestamp=timestamp.to_pydatetime(), value=float(value))
                for timestamp, value in finite.items()
            ],
        )

    @staticmethod
    def _unavailable_series(reason: str) -> SeriesMetric:
        return SeriesMetric(values=None, reason=reason)

    @staticmethod
    def _moving_average(close: pd.Series, window: int) -> SeriesMetric:
        if len(close) < window:
            return SeriesMetric(
                values=None,
                reason=(
                    f"Requires {window} daily observations; "
                    f"received {len(close)}."
                ),
            )
        return QuantAnalyticsEngine._series_metric(
            close.rolling(window=window, min_periods=window).mean(),
            f"No valid {window}-day moving averages were produced.",
        )

    @staticmethod
    def _rsi(close: pd.Series) -> SeriesMetric:
        required_closes = _RSI_PERIOD + 1
        if len(close) < required_closes:
            return SeriesMetric(
                values=None,
                reason=(
                    f"Requires {required_closes} daily observations "
                    f"({_RSI_PERIOD} price changes); received {len(close)}."
                ),
            )

        changes = close.diff()
        gains = changes.clip(lower=0)
        losses = -changes.clip(upper=0)
        average_gain = QuantAnalyticsEngine._wilder_average(gains)
        average_loss = QuantAnalyticsEngine._wilder_average(losses)

        relative_strength = average_gain / average_loss
        rsi = 100 - 100 / (1 + relative_strength)
        rsi = rsi.mask((average_loss == 0) & (average_gain > 0), 100)
        rsi = rsi.mask((average_gain == 0) & (average_loss > 0), 0)
        rsi = rsi.mask((average_gain == 0) & (average_loss == 0))

        return QuantAnalyticsEngine._series_metric(
            rsi,
            "RSI is undefined because the supplied prices have no gain/loss variation.",
        )

    @staticmethod
    def _wilder_average(changes: pd.Series) -> pd.Series:
        seeded = pd.Series(np.nan, index=changes.index, dtype="float64")
        seed_end = _RSI_PERIOD + 1
        initial_average = changes.iloc[1:seed_end].mean()
        seeded.iloc[_RSI_PERIOD] = initial_average
        if len(changes) > seed_end:
            seeded.iloc[seed_end:] = changes.iloc[seed_end:]
        return seeded.ewm(
            alpha=1 / _RSI_PERIOD,
            min_periods=1,
            adjust=False,
        ).mean()

    @staticmethod
    def _macd(close: pd.Series) -> MacdMetric:
        required_closes = _MACD_SLOW_PERIOD + _MACD_SIGNAL_PERIOD - 1
        if len(close) < required_closes:
            return MacdMetric(
                values=None,
                reason=(
                    f"Requires {required_closes} daily observations for a fully "
                    f"warmed-up MACD; received {len(close)}."
                ),
            )

        fast = close.ewm(
            span=_MACD_FAST_PERIOD,
            min_periods=_MACD_FAST_PERIOD,
            adjust=False,
        ).mean()
        slow = close.ewm(
            span=_MACD_SLOW_PERIOD,
            min_periods=_MACD_SLOW_PERIOD,
            adjust=False,
        ).mean()
        macd_line = fast - slow
        signal_line = macd_line.ewm(
            span=_MACD_SIGNAL_PERIOD,
            min_periods=_MACD_SIGNAL_PERIOD,
            adjust=False,
        ).mean()
        values = pd.concat(
            {
                "macd": macd_line,
                "signal": signal_line,
                "histogram": macd_line - signal_line,
            },
            axis=1,
        ).dropna()
        if values.empty:
            return MacdMetric(
                values=None,
                reason="No valid MACD values were produced from the supplied prices.",
            )
        return MacdMetric(
            values=[
                MacdPoint(
                    timestamp=timestamp.to_pydatetime(),
                    macd=float(row["macd"]),
                    signal=float(row["signal"]),
                    histogram=float(row["histogram"]),
                )
                for timestamp, row in values.iterrows()
            ],
        )

    @staticmethod
    def _annualized_volatility(returns: pd.Series) -> ScalarMetric:
        if len(returns) < 2:
            return ScalarMetric(
                value=None,
                reason=(
                    "Requires at least two daily returns "
                    "(three daily closes)."
                ),
            )
        volatility = float(
            np.std(returns.to_numpy(dtype="float64"), ddof=1)
            * np.sqrt(_TRADING_DAYS_PER_YEAR)
        )
        return QuantAnalyticsEngine._finite_scalar(volatility, "volatility")

    @staticmethod
    def _maximum_drawdown(close: pd.Series) -> ScalarMetric:
        if len(close) < 2:
            return ScalarMetric(
                value=None,
                reason="Requires at least two daily closes.",
            )
        wealth = close / close.iloc[0]
        drawdown = wealth / wealth.cummax() - 1
        return QuantAnalyticsEngine._finite_scalar(
            float(drawdown.min()),
            "maximum drawdown",
        )

    @staticmethod
    def _benchmark_metrics(
        returns: pd.Series,
        benchmark_returns: pd.Series,
    ) -> tuple[ScalarMetric, ScalarMetric, str | None]:
        if benchmark_returns.empty:
            reason = "Benchmark returns are unavailable."
            return (
                ScalarMetric(value=None, reason=reason),
                ScalarMetric(value=None, reason=reason),
                None,
            )

        aligned = pd.concat(
            [returns.rename("asset"), benchmark_returns.rename("benchmark")],
            axis=1,
            join="inner",
        ).dropna()
        warning = None
        if (
            len(aligned) < len(returns)
            or len(aligned) < len(benchmark_returns)
        ):
            warning = (
                f"Benchmark metrics use {len(aligned)} overlapping daily return "
                "observations; unmatched dates were excluded without filling."
            )
        if len(aligned) < 2:
            reason = (
                "Requires at least two overlapping daily return observations; "
                f"received {len(aligned)}."
            )
            return (
                ScalarMetric(value=None, reason=reason),
                ScalarMetric(value=None, reason=reason),
                warning,
            )

        asset_values = aligned["asset"].to_numpy(dtype="float64")
        benchmark_values = aligned["benchmark"].to_numpy(dtype="float64")
        benchmark_variance = float(np.var(benchmark_values, ddof=1))
        if benchmark_variance == 0:
            beta = ScalarMetric(
                value=None,
                reason="Beta is undefined because benchmark returns have zero variance.",
            )
        else:
            covariance = float(
                np.cov(asset_values, benchmark_values, ddof=1)[0, 1]
            )
            beta = QuantAnalyticsEngine._finite_scalar(
                covariance / benchmark_variance,
                "beta",
            )

        if (
            np.var(asset_values, ddof=1) == 0
            or benchmark_variance == 0
        ):
            correlation = ScalarMetric(
                value=None,
                reason=(
                    "Correlation is undefined because asset or benchmark returns "
                    "have zero variance."
                ),
            )
        else:
            correlation = QuantAnalyticsEngine._finite_scalar(
                float(np.corrcoef(asset_values, benchmark_values)[0, 1]),
                "correlation",
            )
        return beta, correlation, warning

    @staticmethod
    def _sharpe_ratio(returns: pd.Series) -> ScalarMetric:
        if len(returns) < 2:
            return ScalarMetric(
                value=None,
                reason=(
                    "Requires at least two daily returns "
                    "(three daily closes)."
                ),
            )
        daily_risk_free_rate = _RISK_FREE_RATE / _TRADING_DAYS_PER_YEAR
        excess_returns = returns.to_numpy(dtype="float64") - daily_risk_free_rate
        daily_volatility = float(np.std(excess_returns, ddof=1))
        if daily_volatility == 0:
            return ScalarMetric(
                value=None,
                reason="Sharpe ratio is undefined because daily return volatility is zero.",
            )
        ratio = float(
            np.mean(excess_returns)
            / daily_volatility
            * np.sqrt(_TRADING_DAYS_PER_YEAR)
        )
        return QuantAnalyticsEngine._finite_scalar(ratio, "Sharpe ratio")

    @staticmethod
    def _finite_scalar(value: float, metric_name: str) -> ScalarMetric:
        if not np.isfinite(value):
            return ScalarMetric(
                value=None,
                reason=f"{metric_name.capitalize()} could not be calculated as a finite value.",
            )
        return ScalarMetric(value=value)

    @staticmethod
    def _metric_warnings(metrics: dict[str, Any]) -> list[str]:
        warnings: list[str] = []
        for name, result in metrics.items():
            if result.reason:
                warnings.append(f"{name.capitalize()} unavailable: {result.reason}")
        return warnings

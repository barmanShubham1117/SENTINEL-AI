from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from app.analytics.engine import QuantAnalyticsEngine
from app.data.schemas import OHLCVBar


def bars_for(closes: list[float]) -> list[OHLCVBar]:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return [
        OHLCVBar(
            timestamp=start + timedelta(days=index),
            open=close,
            high=close,
            low=close,
            close=close,
            volume=100,
        )
        for index, close in enumerate(closes)
    ]


def test_known_returns_risk_metrics_and_benchmark_relationship() -> None:
    asset = bars_for([100, 110, 99, 108.9])
    benchmark = bars_for([100, 105, 99.75, 104.7375])

    analysis = QuantAnalyticsEngine().analyze(
        asset,
        benchmark,
        symbol="RELIANCE.NS",
        benchmark_symbol="^NSEI",
    )

    assert [point.value for point in analysis.daily_returns.values or []] == pytest.approx(
        [0.1, -0.1, 0.1]
    )
    assert [
        point.value for point in analysis.cumulative_returns.values or []
    ] == pytest.approx([0, 0.1, -0.01, 0.089])
    assert analysis.maximum_drawdown.value == pytest.approx(-0.1)
    assert analysis.beta.value == pytest.approx(2)
    assert analysis.correlation.value == pytest.approx(1)

    daily_returns = np.array([0.1, -0.1, 0.1])
    sample_volatility = np.std(daily_returns, ddof=1)
    assert analysis.annualized_volatility.value == pytest.approx(
        sample_volatility * np.sqrt(252)
    )
    assert analysis.sharpe_ratio.value == pytest.approx(
        np.mean(daily_returns) / sample_volatility * np.sqrt(252)
    )
    assert analysis.annualization_assumptions.trading_days_per_year == 252
    assert analysis.annualization_assumptions.risk_free_rate == 0
    assert analysis.calculation_period.observations == 4
    assert analysis.calculation_period.benchmark_observations == 4


def test_moving_averages_rsi_and_macd_for_known_trending_prices() -> None:
    analysis = QuantAnalyticsEngine().analyze(
        bars_for([float(value) for value in range(1, 61)]),
        symbol="TEST.NS",
        benchmark_prices=None,
    )

    assert analysis.moving_average_20.values is not None
    assert analysis.moving_average_20.values[-1].value == pytest.approx(50.5)
    assert analysis.moving_average_50.values is not None
    assert analysis.moving_average_50.values[-1].value == pytest.approx(35.5)
    assert analysis.rsi.values is not None
    assert all(point.value == pytest.approx(100) for point in analysis.rsi.values)
    assert analysis.macd.values is not None
    latest_macd = analysis.macd.values[-1]
    assert latest_macd.macd == pytest.approx(6.866964287, abs=1e-8)
    assert latest_macd.histogram == pytest.approx(
        latest_macd.macd - latest_macd.signal
    )
    assert analysis.beta.value is None
    assert analysis.beta.reason == "Benchmark returns are unavailable."


def test_rsi_uses_wilder_initial_average() -> None:
    closes = [100.0]
    for _ in range(7):
        closes.append(closes[-1] + 10)
        closes.append(closes[-1] - 5)
    analysis = QuantAnalyticsEngine().analyze(
        bars_for(closes),
        symbol="TEST.NS",
    )

    assert analysis.rsi.values is not None
    assert analysis.rsi.values[0].value == pytest.approx(100 - 100 / 3)


def test_insufficient_history_returns_null_values_with_reasons() -> None:
    analysis = QuantAnalyticsEngine().analyze(
        bars_for([10, 11, 12, 13, 14]),
        symbol="TEST.NS",
        benchmark_prices=bars_for([20, 21]),
    )

    assert analysis.moving_average_20.values is None
    assert "Requires 20 daily observations" in (analysis.moving_average_20.reason or "")
    assert analysis.moving_average_50.values is None
    assert analysis.rsi.values is None
    assert analysis.macd.values is None
    assert analysis.beta.value is None
    assert analysis.correlation.value is None
    assert analysis.annualized_volatility.value is not None
    assert analysis.sharpe_ratio.value is not None
    assert any("unavailable" in warning.lower() for warning in analysis.warnings)


def test_zero_variance_returns_are_not_reported_as_sharpe_or_rsi_values() -> None:
    analysis = QuantAnalyticsEngine().analyze(
        bars_for([100] * 20),
        symbol="FLAT.NS",
    )

    assert analysis.rsi.values is None
    assert "undefined" in (analysis.rsi.reason or "")
    assert analysis.sharpe_ratio.value is None
    assert "volatility is zero" in (analysis.sharpe_ratio.reason or "")
    assert analysis.annualized_volatility.value == 0


def test_constant_benchmark_makes_beta_and_correlation_unavailable() -> None:
    analysis = QuantAnalyticsEngine().analyze(
        bars_for([100, 102, 101, 105]),
        bars_for([200, 200, 200, 200]),
        symbol="TEST.NS",
    )

    assert analysis.beta.value is None
    assert "zero variance" in (analysis.beta.reason or "")
    assert analysis.correlation.value is None
    assert "zero variance" in (analysis.correlation.reason or "")


def test_unsorted_prices_are_sorted_and_warned_about() -> None:
    prices = bars_for([100, 110, 105])
    prices.reverse()

    analysis = QuantAnalyticsEngine().analyze(prices, symbol="TEST.NS")

    assert analysis.calculation_period.start == bars_for([100])[0].timestamp
    assert analysis.daily_returns.values is not None
    assert [point.value for point in analysis.daily_returns.values] == pytest.approx(
        [0.1, -0.04545454545]
    )
    assert any("sorted chronologically" in warning for warning in analysis.warnings)


def test_duplicate_daily_observations_are_rejected() -> None:
    prices = bars_for([100, 101])
    prices[1] = prices[1].model_copy(update={"timestamp": prices[0].timestamp})

    with pytest.raises(ValueError, match="at most one bar per day"):
        QuantAnalyticsEngine().analyze(prices, symbol="TEST.NS")


def test_mutated_invalid_bar_is_revalidated_before_calculation() -> None:
    invalid_bar = bars_for([100])[0].model_copy(
        update={"close": float("nan")}
    )

    with pytest.raises(ValueError, match="OHLCV data is invalid"):
        QuantAnalyticsEngine().analyze([invalid_bar], symbol="TEST.NS")


def test_missing_volume_is_reported_without_blocking_price_metrics() -> None:
    prices = bars_for([100, 101, 102])
    prices[1] = prices[1].model_copy(update={"volume": None})

    analysis = QuantAnalyticsEngine().analyze(prices, symbol="TEST.NS")

    assert analysis.daily_returns.values is not None
    assert any("missing volume" in warning for warning in analysis.warnings)


def test_benchmark_gaps_are_aligned_without_interpolation() -> None:
    asset = bars_for([100, 102, 101, 105, 107])
    benchmark = bars_for([200, 201, 202, 205, 206])
    benchmark = [bar for index, bar in enumerate(benchmark) if index != 2]

    analysis = QuantAnalyticsEngine().analyze(
        asset,
        benchmark,
        symbol="TEST.NS",
    )

    assert analysis.beta.value is not None
    assert any(
        "overlapping daily return observations" in warning
        for warning in analysis.warnings
    )
    assert any(
        "not filled or interpolated" in warning for warning in analysis.warnings
    )

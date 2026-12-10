from datetime import datetime, timedelta, timezone
from math import sqrt

import pytest

from app.risk.engine import RiskEngine
from app.risk.errors import RiskLimitViolationError
from app.risk.models import (
    PaperPortfolio,
    PaperPosition,
    PortfolioValueObservation,
    PriceObservation,
    RiskLimits,
    StressScenario,
)


START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def observations(values: list[float]) -> list[PortfolioValueObservation]:
    return [
        PortfolioValueObservation(
            timestamp=START + timedelta(days=index),
            value=value,
        )
        for index, value in enumerate(values)
    ]


def position(
    ticker: str,
    sector: str,
    quantity: int,
    current_price: float,
    prices: list[float] | None = None,
) -> PaperPosition:
    history = [
        PriceObservation(
            timestamp=START + timedelta(days=index),
            close=price,
        )
        for index, price in enumerate(prices or [])
    ]
    return PaperPosition(
        ticker=ticker,
        sector=sector,
        quantity=quantity,
        average_cost=current_price,
        current_price=current_price,
        price_history=history,
    )


def test_report_calculates_position_sector_and_concentration_exposure() -> None:
    portfolio = PaperPortfolio(
        cash_balance=9000,
        positions=[position("reliance.ns", "Energy", 100, 10)],
    )

    report = RiskEngine().analyze_portfolio(portfolio)

    assert report.portfolio_value == 10000
    assert report.invested_market_value == 1000
    assert report.position_exposures[0].ticker == "RELIANCE.NS"
    assert report.position_exposures[0].allocation_pct == pytest.approx(10)
    assert report.sector_exposures[0].allocation_pct == pytest.approx(10)
    assert report.concentration.hhi == pytest.approx(1)
    assert report.concentration.effective_position_count == pytest.approx(1)
    assert report.limit_violations == []


def test_report_flags_over_limit_existing_allocations() -> None:
    portfolio = PaperPortfolio(
        cash_balance=4000,
        positions=[position("A.NS", "Energy", 200, 10)],
    )

    report = RiskEngine().analyze_portfolio(portfolio)

    assert {item.code for item in report.limit_violations} == {
        "max_single_stock_allocation",
        "max_sector_allocation",
    }
    with pytest.raises(RiskLimitViolationError) as error:
        RiskEngine().validate_portfolio(portfolio)
    assert {item.code for item in error.value.violations} == {
        "max_single_stock_allocation",
        "max_sector_allocation",
    }


def test_history_metrics_are_reproducible_and_traceable() -> None:
    portfolio = PaperPortfolio(
        cash_balance=1000,
        history=observations([100, 110, 99, 108.9]),
    )

    report = RiskEngine().analyze_portfolio(portfolio)

    daily_returns = [0.1, -0.1, 0.1]
    expected_volatility = (
        (sum((value - sum(daily_returns) / 3) ** 2 for value in daily_returns) / 2)
        ** 0.5
        * sqrt(252)
        * 100
    )
    assert report.annualized_volatility_pct.value == pytest.approx(
        expected_volatility
    )
    assert report.maximum_drawdown_pct.value == pytest.approx(10)
    assert [point.value for point in report.historical_values] == [
        100,
        110,
        99,
        108.9,
    ]
    assert report.historical_values[2].drawdown_pct == pytest.approx(10)


def test_insufficient_history_is_explicit_not_fabricated() -> None:
    portfolio = PaperPortfolio(
        cash_balance=1000,
        history=observations([100]),
    )

    report = RiskEngine().analyze_portfolio(portfolio)

    assert report.annualized_volatility_pct.value is None
    assert report.annualized_volatility_pct.reason
    assert report.maximum_drawdown_pct.value is None
    assert report.maximum_drawdown_pct.reason
    assert any("cannot be evaluated" in warning for warning in report.warnings)


def test_correlation_uses_aligned_historical_returns() -> None:
    portfolio = PaperPortfolio(
        cash_balance=8000,
        positions=[
            position("A.NS", "Energy", 10, 100, [100, 110, 100]),
            position("B.NS", "IT", 10, 100, [100, 90, 100]),
        ],
    )

    report = RiskEngine().analyze_portfolio(portfolio)

    assert report.correlation_risk.average_absolute_correlation == pytest.approx(1)
    assert report.correlation_risk.pairs[0].correlation == pytest.approx(-1)


def test_stress_scenario_calculates_position_and_portfolio_losses() -> None:
    portfolio = PaperPortfolio(
        cash_balance=9000,
        positions=[
            position("A.NS", "Energy", 5, 100),
            position("B.NS", "IT", 5, 100),
        ],
    )
    scenario = StressScenario(
        name="Sector shock",
        description="A reproducible, hypothetical sector and single-name shock.",
        ticker_shocks_pct={"A.NS": -20},
        sector_shocks_pct={"IT": -10},
    )

    report = RiskEngine().analyze_portfolio(portfolio, [scenario])
    result = report.stress_scenarios[0]

    assert result.portfolio_pnl == pytest.approx(-150)
    assert result.loss_amount == pytest.approx(150)
    assert result.loss_pct == pytest.approx(1.5)
    assert result.portfolio_value_after == pytest.approx(9850)
    assert {item.ticker: item.pnl for item in result.position_impacts} == {
        "A.NS": -100,
        "B.NS": -50,
    }


def test_stress_scenario_must_cover_every_position() -> None:
    portfolio = PaperPortfolio(
        cash_balance=8000,
        positions=[
            position("A.NS", "Energy", 10, 100),
            position("B.NS", "IT", 10, 100),
        ],
    )
    scenario = StressScenario(
        name="Partial shock",
        description="Leaves one position without a defined assumption.",
        ticker_shocks_pct={"A.NS": -10},
    )

    with pytest.raises(ValueError, match="does not define a shock"):
        RiskEngine().analyze_portfolio(portfolio, [scenario])


def test_position_sizing_respects_hard_limits_and_whole_shares() -> None:
    portfolio = PaperPortfolio(cash_balance=10000)

    proposal = RiskEngine().calculate_position_size(
        portfolio,
        ticker="A.NS",
        sector="Energy",
        price=30,
        requested_allocation_pct=10,
    )

    assert proposal.shares_to_add == 33
    assert proposal.notional_value == pytest.approx(990)
    assert proposal.resulting_position_allocation_pct == pytest.approx(9.9)
    assert proposal.remaining_cash == pytest.approx(9010)

    with pytest.raises(RiskLimitViolationError) as error:
        RiskEngine().calculate_position_size(
            portfolio,
            ticker="A.NS",
            sector="Energy",
            price=30,
            requested_allocation_pct=11,
        )
    assert error.value.violations[0].code == "max_single_stock_allocation"


def test_position_sizing_rejects_sector_and_drawdown_breaches() -> None:
    portfolio = PaperPortfolio(
        cash_balance=8000,
        positions=[
            position("A.NS", "Energy", 10, 100),
            position("B.NS", "Energy", 10, 100),
        ],
    )
    with pytest.raises(RiskLimitViolationError) as sector_error:
        RiskEngine().calculate_position_size(
            portfolio,
            ticker="C.NS",
            sector="Energy",
            price=100,
            requested_allocation_pct=6,
        )
    assert sector_error.value.violations[0].code == "max_sector_allocation"

    drawdown_portfolio = PaperPortfolio(
        cash_balance=1000,
        history=observations([100, 89]),
    )
    with pytest.raises(RiskLimitViolationError) as drawdown_error:
        RiskEngine().calculate_position_size(
            drawdown_portfolio,
            ticker="D.NS",
            sector="IT",
            price=10,
            requested_allocation_pct=5,
        )
    assert drawdown_error.value.violations[0].code == "max_portfolio_drawdown"


def test_position_count_is_configurable() -> None:
    engine = RiskEngine(RiskLimits(max_positions=1))
    portfolio = PaperPortfolio(
        cash_balance=9000,
        positions=[position("A.NS", "Energy", 10, 100)],
    )

    with pytest.raises(RiskLimitViolationError) as error:
        engine.calculate_position_size(
            portfolio,
            ticker="B.NS",
            sector="IT",
            price=10,
            requested_allocation_pct=5,
        )
    assert error.value.violations[0].code == "max_positions"

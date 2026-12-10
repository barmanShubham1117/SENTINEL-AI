from collections.abc import Sequence
from itertools import combinations
from math import floor

import numpy as np
import pandas as pd

from app.risk.errors import RiskAnalysisInputError, RiskLimitViolationError
from app.risk.models import (
    CorrelationPair,
    CorrelationRisk,
    HistoricalValuePoint,
    PaperPortfolio,
    PortfolioConcentration,
    PortfolioRiskReport,
    PositionExposure,
    PositionSizeProposal,
    RiskLimitViolation,
    RiskLimits,
    RiskMetric,
    SectorExposure,
    StressPositionImpact,
    StressScenario,
    StressScenarioResult,
)


class RiskEngine:
    def __init__(self, limits: RiskLimits | None = None) -> None:
        self.limits = limits or RiskLimits()

    def analyze_portfolio(
        self,
        portfolio: PaperPortfolio,
        scenarios: Sequence[StressScenario] = (),
    ) -> PortfolioRiskReport:
        portfolio = PaperPortfolio.model_validate(portfolio)
        position_values = {
            position.ticker: position.quantity * position.current_price
            for position in portfolio.positions
        }
        invested_value = sum(position_values.values())
        portfolio_value = portfolio.cash_balance + invested_value
        if portfolio_value <= 0:
            raise RiskAnalysisInputError(
                "Portfolio value must be greater than zero."
            )

        exposures = [
            PositionExposure(
                ticker=position.ticker,
                sector=position.sector,
                quantity=position.quantity,
                current_price=position.current_price,
                market_value=position_values[position.ticker],
                allocation_pct=position_values[position.ticker]
                / portfolio_value
                * 100,
                cost_basis=position.quantity * position.average_cost,
                unrealized_pnl=position.quantity
                * (position.current_price - position.average_cost),
                unrealized_pnl_pct=(
                    position.current_price / position.average_cost - 1
                )
                * 100,
            )
            for position in portfolio.positions
        ]
        sector_exposures = self._sector_exposures(exposures, portfolio_value)
        concentration = self._concentration(exposures, invested_value)
        historical_values, volatility, drawdown, history_warnings = (
            self._historical_metrics(portfolio)
        )
        correlation_risk, correlation_warnings = self._correlation_risk(portfolio)
        scenario_results = self._stress_scenarios(
            portfolio,
            position_values,
            portfolio_value,
            scenarios,
        )
        violations = self._limit_violations(
            exposures,
            sector_exposures,
            len(portfolio.positions),
            drawdown,
        )

        warnings = list(history_warnings)
        warnings.extend(correlation_warnings)
        if not portfolio.positions:
            warnings.append("Portfolio has no open positions.")
        if drawdown.value is None:
            warnings.append(
                "Portfolio drawdown limit cannot be evaluated without "
                "portfolio value history."
            )
        warnings.extend(violation.message for violation in violations)

        return PortfolioRiskReport(
            portfolio_id=portfolio.portfolio_id,
            currency=portfolio.currency,
            as_of=portfolio.updated_at,
            portfolio_value=portfolio_value,
            invested_market_value=invested_value,
            cash_balance=portfolio.cash_balance,
            position_exposures=exposures,
            sector_exposures=sector_exposures,
            concentration=concentration,
            annualized_volatility_pct=volatility,
            maximum_drawdown_pct=drawdown,
            historical_values=historical_values,
            correlation_risk=correlation_risk,
            stress_scenarios=scenario_results,
            risk_limits=self.limits,
            limit_violations=violations,
            warnings=list(dict.fromkeys(warnings)),
        )

    def validate_portfolio(
        self,
        portfolio: PaperPortfolio,
        scenarios: Sequence[StressScenario] = (),
    ) -> PortfolioRiskReport:
        report = self.analyze_portfolio(portfolio, scenarios)
        if report.limit_violations:
            raise RiskLimitViolationError(report.limit_violations)
        return report

    def calculate_position_size(
        self,
        portfolio: PaperPortfolio,
        *,
        ticker: str,
        sector: str,
        price: float,
        requested_allocation_pct: float,
    ) -> PositionSizeProposal:
        portfolio = PaperPortfolio.model_validate(portfolio)
        if not ticker.strip() or not sector.strip():
            raise RiskAnalysisInputError("Ticker and sector are required.")
        if not np.isfinite(price) or price <= 0:
            raise RiskAnalysisInputError(
                "Price must be a finite value greater than zero."
            )
        if (
            not np.isfinite(requested_allocation_pct)
            or requested_allocation_pct <= 0
        ):
            raise RiskAnalysisInputError(
                "Requested allocation must be greater than zero."
            )

        current_report = self.validate_portfolio(portfolio)
        target_ticker = ticker.strip().upper()
        existing_position = next(
            (
                position
                for position in portfolio.positions
                if position.ticker.casefold() == target_ticker.casefold()
            ),
            None,
        )
        if existing_position is not None and (
            existing_position.sector.casefold() != sector.strip().casefold()
        ):
            raise RiskAnalysisInputError(
                "The proposed sector must match the existing position's sector."
            )
        if existing_position is None and len(portfolio.positions) >= (
            self.limits.max_positions
        ):
            raise RiskLimitViolationError(
                [
                    RiskLimitViolation(
                        code="max_positions",
                        message=(
                            f"Adding {target_ticker} would exceed the "
                            f"{self.limits.max_positions}-position limit."
                        ),
                    )
                ]
            )

        if requested_allocation_pct > self.limits.max_single_stock_allocation_pct:
            raise RiskLimitViolationError(
                [
                    RiskLimitViolation(
                        code="max_single_stock_allocation",
                        message=(
                            "Requested incremental allocation exceeds the "
                            "single-stock limit."
                        ),
                        actual_pct=requested_allocation_pct,
                        limit_pct=self.limits.max_single_stock_allocation_pct,
                    )
                ]
            )

        target_value = current_report.portfolio_value * (
            requested_allocation_pct / 100
        )
        shares_to_add = floor(target_value / price)
        if shares_to_add < 1:
            raise RiskAnalysisInputError(
                "Requested allocation is too small to buy one whole share."
            )
        notional_value = shares_to_add * price
        if notional_value > portfolio.cash_balance:
            raise RiskLimitViolationError(
                [
                    RiskLimitViolation(
                        code="insufficient_cash",
                        message="Proposed position exceeds available paper cash.",
                        actual_pct=notional_value / current_report.portfolio_value * 100,
                        limit_pct=portfolio.cash_balance
                        / current_report.portfolio_value
                        * 100,
                    )
                ]
            )

        current_ticker_value = (
            existing_position.quantity * existing_position.current_price
            if existing_position is not None
            else 0.0
        )
        resulting_ticker_pct = (
            current_ticker_value + notional_value
        ) / current_report.portfolio_value * 100
        if resulting_ticker_pct > self.limits.max_single_stock_allocation_pct:
            raise RiskLimitViolationError(
                [
                    RiskLimitViolation(
                        code="max_single_stock_allocation",
                        message=(
                            f"Proposed {target_ticker} exposure would exceed the "
                            "single-stock allocation limit."
                        ),
                        actual_pct=resulting_ticker_pct,
                        limit_pct=self.limits.max_single_stock_allocation_pct,
                    )
                ]
            )

        current_sector_value = sum(
            exposure.market_value
            for exposure in current_report.sector_exposures
            if exposure.sector.casefold() == sector.strip().casefold()
        )
        resulting_sector_pct = (
            current_sector_value + notional_value
        ) / current_report.portfolio_value * 100
        if resulting_sector_pct > self.limits.max_sector_allocation_pct:
            raise RiskLimitViolationError(
                [
                    RiskLimitViolation(
                        code="max_sector_allocation",
                        message=(
                            f"Proposed {sector.strip()} exposure would exceed "
                            "the sector allocation limit."
                        ),
                        actual_pct=resulting_sector_pct,
                        limit_pct=self.limits.max_sector_allocation_pct,
                    )
                ]
            )

        return PositionSizeProposal(
            ticker=target_ticker,
            sector=sector.strip(),
            requested_allocation_pct=requested_allocation_pct,
            price=price,
            shares_to_add=shares_to_add,
            notional_value=notional_value,
            resulting_position_allocation_pct=resulting_ticker_pct,
            resulting_sector_allocation_pct=resulting_sector_pct,
            remaining_cash=portfolio.cash_balance - notional_value,
        )

    def _sector_exposures(
        self,
        exposures: list[PositionExposure],
        portfolio_value: float,
    ) -> list[SectorExposure]:
        totals: dict[str, dict[str, float | int | str]] = {}
        for exposure in exposures:
            key = exposure.sector.casefold()
            if key not in totals:
                totals[key] = {
                    "sector": exposure.sector,
                    "market_value": 0.0,
                    "position_count": 0,
                }
            totals[key]["market_value"] = (
                float(totals[key]["market_value"]) + exposure.market_value
            )
            totals[key]["position_count"] = (
                int(totals[key]["position_count"]) + 1
            )

        return [
            SectorExposure(
                sector=str(values["sector"]),
                market_value=float(values["market_value"]),
                allocation_pct=float(values["market_value"])
                / portfolio_value
                * 100,
                position_count=int(values["position_count"]),
            )
            for _, values in sorted(totals.items())
        ]

    @staticmethod
    def _concentration(
        exposures: list[PositionExposure],
        invested_value: float,
    ) -> PortfolioConcentration:
        if invested_value <= 0:
            return PortfolioConcentration(
                hhi=None,
                effective_position_count=None,
                reason="Concentration is unavailable because there are no positions.",
            )
        hhi = sum((item.market_value / invested_value) ** 2 for item in exposures)
        return PortfolioConcentration(
            hhi=hhi,
            effective_position_count=1 / hhi if hhi else None,
        )

    @staticmethod
    def _historical_metrics(
        portfolio: PaperPortfolio,
    ) -> tuple[
        list[HistoricalValuePoint],
        RiskMetric,
        RiskMetric,
        list[str],
    ]:
        if len(portfolio.history) < 2:
            reason = (
                "At least two portfolio value observations are required."
            )
            return (
                [],
                RiskMetric(value=None, reason=reason),
                RiskMetric(value=None, reason=reason),
                [],
            )

        original_index = pd.DatetimeIndex(
            pd.to_datetime(
                [point.timestamp for point in portfolio.history],
                utc=True,
                errors="coerce",
            )
        ).normalize()
        values = _validated_history_series(
            [
                (point.timestamp, point.value)
                for point in portfolio.history
            ],
            "Portfolio",
        )
        returns = values.pct_change(fill_method=None).dropna()
        if len(returns) < 2:
            volatility = RiskMetric(
                value=None,
                reason="At least three portfolio values are required for volatility.",
            )
        else:
            volatility = RiskMetric(
                value=float(returns.std(ddof=1) * np.sqrt(252) * 100)
            )

        drawdowns = (values / values.cummax() - 1) * 100
        drawdown = RiskMetric(value=float(max(0.0, -drawdowns.min())))
        history = [
            HistoricalValuePoint(
                timestamp=timestamp.to_pydatetime(),
                value=float(value),
                drawdown_pct=float(-min(0.0, drawdowns.loc[timestamp])),
            )
            for timestamp, value in values.items()
        ]
        warnings = (
            ["Portfolio value observations were sorted chronologically."]
            if not original_index.is_monotonic_increasing
            else []
        )
        return history, volatility, drawdown, warnings

    @staticmethod
    def _correlation_risk(
        portfolio: PaperPortfolio,
    ) -> tuple[CorrelationRisk, list[str]]:
        positions = [
            position for position in portfolio.positions if position.price_history
        ]
        warnings: list[str] = []
        if len(positions) < 2:
            return (
                CorrelationRisk(
                    reason="At least two positions with price history are required."
                ),
                warnings,
            )

        returns_by_ticker: dict[str, pd.Series] = {}
        for position in positions:
            if len(position.price_history) < 2:
                warnings.append(
                    f"{position.ticker} has insufficient price history for "
                    "correlation analysis."
                )
                continue
            series = _validated_history_series(
                [
                    (point.timestamp, point.close)
                    for point in position.price_history
                ],
                f"{position.ticker} price",
            )
            returns_by_ticker[position.ticker] = series.pct_change(
                fill_method=None
            ).dropna()

        pairs: list[CorrelationPair] = []
        for ticker_a, ticker_b in combinations(sorted(returns_by_ticker), 2):
            aligned = pd.concat(
                [
                    returns_by_ticker[ticker_a].rename(ticker_a),
                    returns_by_ticker[ticker_b].rename(ticker_b),
                ],
                axis=1,
                join="inner",
            ).dropna()
            if len(aligned) < 2:
                warnings.append(
                    f"{ticker_a}/{ticker_b} have fewer than two aligned return "
                    "observations; pair correlation is unavailable."
                )
                continue
            correlation = float(aligned[ticker_a].corr(aligned[ticker_b]))
            if not np.isfinite(correlation):
                warnings.append(
                    f"{ticker_a}/{ticker_b} correlation is unavailable because "
                    "one return series has no variance."
                )
                continue
            pairs.append(
                CorrelationPair(
                    ticker_a=ticker_a,
                    ticker_b=ticker_b,
                    correlation=correlation,
                )
            )

        if not pairs:
            return (
                CorrelationRisk(
                    reason="No position pairs have sufficient aligned return data."
                ),
                warnings,
            )
        absolute_values = [abs(pair.correlation) for pair in pairs]
        return (
            CorrelationRisk(
                average_absolute_correlation=float(np.mean(absolute_values)),
                maximum_absolute_correlation=max(absolute_values),
                pairs=pairs,
            ),
            warnings,
        )

    @staticmethod
    def _stress_scenarios(
        portfolio: PaperPortfolio,
        position_values: dict[str, float],
        portfolio_value: float,
        scenarios: Sequence[StressScenario],
    ) -> list[StressScenarioResult]:
        results: list[StressScenarioResult] = []
        for scenario in scenarios:
            ticker_shocks = {
                ticker.casefold(): shock
                for ticker, shock in scenario.ticker_shocks_pct.items()
            }
            sector_shocks = {
                sector.casefold(): shock
                for sector, shock in scenario.sector_shocks_pct.items()
            }
            impacts: list[StressPositionImpact] = []
            pnl_total = 0.0
            for position in portfolio.positions:
                shock = ticker_shocks.get(position.ticker.casefold())
                if shock is None:
                    shock = sector_shocks.get(position.sector.casefold())
                if shock is None:
                    shock = scenario.default_shock_pct
                if shock is None:
                    raise RiskAnalysisInputError(
                        f"Scenario '{scenario.name}' does not define a shock for "
                        f"{position.ticker}."
                    )
                market_value = position_values[position.ticker]
                pnl = market_value * shock / 100
                pnl_total += pnl
                impacts.append(
                    StressPositionImpact(
                        ticker=position.ticker,
                        shock_pct=shock,
                        pnl=pnl,
                        value_after=market_value + pnl,
                    )
                )
            loss_amount = max(0.0, -pnl_total)
            results.append(
                StressScenarioResult(
                    name=scenario.name,
                    description=scenario.description,
                    position_impacts=impacts,
                    portfolio_pnl=pnl_total,
                    loss_amount=loss_amount,
                    loss_pct=loss_amount / portfolio_value * 100,
                    portfolio_value_after=portfolio_value + pnl_total,
                )
            )
        return results

    def _limit_violations(
        self,
        exposures: list[PositionExposure],
        sector_exposures: list[SectorExposure],
        position_count: int,
        drawdown: RiskMetric,
    ) -> list[RiskLimitViolation]:
        violations: list[RiskLimitViolation] = []
        for exposure in exposures:
            if (
                exposure.allocation_pct
                > self.limits.max_single_stock_allocation_pct
            ):
                violations.append(
                    RiskLimitViolation(
                        code="max_single_stock_allocation",
                        message=(
                            f"{exposure.ticker} allocation of "
                            f"{exposure.allocation_pct:.2f}% exceeds the "
                            f"{self.limits.max_single_stock_allocation_pct:.2f}% "
                            "single-stock limit."
                        ),
                        actual_pct=exposure.allocation_pct,
                        limit_pct=self.limits.max_single_stock_allocation_pct,
                    )
                )
        for exposure in sector_exposures:
            if exposure.allocation_pct > self.limits.max_sector_allocation_pct:
                violations.append(
                    RiskLimitViolation(
                        code="max_sector_allocation",
                        message=(
                            f"{exposure.sector} allocation of "
                            f"{exposure.allocation_pct:.2f}% exceeds the "
                            f"{self.limits.max_sector_allocation_pct:.2f}% "
                            "sector limit."
                        ),
                        actual_pct=exposure.allocation_pct,
                        limit_pct=self.limits.max_sector_allocation_pct,
                    )
                )
        if position_count > self.limits.max_positions:
            violations.append(
                RiskLimitViolation(
                    code="max_positions",
                    message=(
                        f"Portfolio has {position_count} positions; the limit is "
                        f"{self.limits.max_positions}."
                    ),
                )
            )
        if (
            drawdown.value is not None
            and drawdown.value > self.limits.max_portfolio_drawdown_pct
        ):
            violations.append(
                RiskLimitViolation(
                    code="max_portfolio_drawdown",
                    message=(
                        f"Historical portfolio drawdown of {drawdown.value:.2f}% "
                        f"exceeds the {self.limits.max_portfolio_drawdown_pct:.2f}% "
                        "drawdown limit."
                    ),
                    actual_pct=drawdown.value,
                    limit_pct=self.limits.max_portfolio_drawdown_pct,
                )
            )
        return violations


def _validated_history_series(
    observations: list[tuple[object, float]],
    label: str,
) -> pd.Series:
    timestamps = pd.to_datetime(
        [timestamp for timestamp, _ in observations],
        utc=True,
        errors="coerce",
    )
    if timestamps.isna().any():
        raise RiskAnalysisInputError(
            f"{label} history contains an invalid timestamp."
        )
    index = pd.DatetimeIndex(timestamps).normalize()
    if index.has_duplicates:
        raise RiskAnalysisInputError(
            f"{label} history has duplicate daily observations."
        )
    values = pd.Series(
        [value for _, value in observations],
        index=index,
        dtype="float64",
    ).sort_index()
    if not np.isfinite(values.to_numpy()).all() or (values <= 0).any():
        raise RiskAnalysisInputError(
            f"{label} history must contain finite positive values."
        )
    return values

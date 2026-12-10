from datetime import datetime, timezone

from app.risk.engine import RiskEngine
from app.risk.errors import (
    InsufficientPaperCashError,
    RiskAnalysisInputError,
)
from app.risk.models import (
    PaperPortfolio,
    PaperPosition,
    PortfolioHistoryUpdateRequest,
    PortfolioCreateRequest,
    PortfolioRiskReport,
    PositionSizeProposal,
    PositionSizeRequest,
    PositionUpsertRequest,
    RiskAnalysisRequest,
    StressScenario,
)
from app.risk.store import SQLitePaperPortfolioStore
from app.logging_config import get_logger

logger = get_logger(__name__)


class PaperPortfolioService:
    def __init__(
        self,
        store: SQLitePaperPortfolioStore,
        risk_engine: RiskEngine,
    ) -> None:
        self._store = store
        self._risk_engine = risk_engine

    def create(self, request: PortfolioCreateRequest) -> PaperPortfolio:
        now = datetime.now(timezone.utc)
        portfolio = PaperPortfolio(
            portfolio_id=request.portfolio_id,
            currency=request.currency,
            cash_balance=request.cash_balance,
            positions=request.positions,
            history=request.history,
            created_at=now,
            updated_at=now,
        )
        self._risk_engine.validate_portfolio(portfolio)
        saved = self._store.create(portfolio)
        logger.info("Created paper portfolio id=%s", saved.portfolio_id)
        return saved

    def get(self, portfolio_id: str = "default") -> PaperPortfolio:
        normalized_id = portfolio_id.strip()
        if not normalized_id:
            raise RiskAnalysisInputError("Portfolio ID must not be empty.")
        if normalized_id.casefold() != "default":
            normalized_id = normalized_id.upper()
        else:
            normalized_id = "default"
        return self._store.get(normalized_id)

    def record_history(
        self,
        request: PortfolioHistoryUpdateRequest,
    ) -> PaperPortfolio:
        portfolio = self.get(request.portfolio_id)
        updated_data = portfolio.model_dump(mode="python")
        updated_data.update(
            {
                "history": portfolio.history + request.observations,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        updated = PaperPortfolio.model_validate(updated_data)
        self._risk_engine.analyze_portfolio(updated)
        saved = self._store.update(updated)
        logger.info(
            "Recorded portfolio history portfolio_id=%s observations_added=%d",
            saved.portfolio_id,
            len(request.observations),
        )
        return saved

    def update_position(
        self,
        request: PositionUpsertRequest,
    ) -> PaperPortfolio:
        portfolio = self._store.get(request.portfolio_id)
        existing_index = next(
            (
                index
                for index, position in enumerate(portfolio.positions)
                if position.ticker.casefold() == request.ticker.casefold()
            ),
            None,
        )
        existing = (
            portfolio.positions[existing_index]
            if existing_index is not None
            else None
        )
        previous_quantity = existing.quantity if existing is not None else 0
        quantity_change = request.quantity - previous_quantity
        cash_change = quantity_change * request.current_price
        cash_balance = portfolio.cash_balance - cash_change
        if cash_balance < 0:
            raise InsufficientPaperCashError(
                "Position update exceeds available paper cash."
            )

        if existing is None:
            average_cost = request.current_price
            history = request.price_history or []
        elif quantity_change > 0:
            average_cost = (
                existing.quantity * existing.average_cost
                + quantity_change * request.current_price
            ) / request.quantity
            history = (
                request.price_history
                if request.price_history is not None
                else existing.price_history
            )
        else:
            average_cost = existing.average_cost
            history = (
                request.price_history
                if request.price_history is not None
                else existing.price_history
            )

        new_position = PaperPosition(
            ticker=request.ticker,
            sector=request.sector,
            quantity=request.quantity,
            average_cost=average_cost,
            current_price=request.current_price,
            price_history=history,
        )
        positions = list(portfolio.positions)
        if existing_index is None:
            positions.append(new_position)
        else:
            positions[existing_index] = new_position

        updated_data = portfolio.model_dump(mode="python")
        updated_data.update(
            {
                "cash_balance": cash_balance,
                "positions": positions,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        updated = PaperPortfolio.model_validate(updated_data)
        self._risk_engine.validate_portfolio(updated)
        saved = self._store.update(updated)
        logger.info(
            "Updated paper position ticker=%s portfolio_id=%s quantity=%d",
            request.ticker,
            request.portfolio_id,
            request.quantity,
        )
        return saved

    def analyze(
        self,
        portfolio_id: str = "default",
        scenarios: list[StressScenario] | None = None,
    ) -> PortfolioRiskReport:
        portfolio = self.get(portfolio_id)
        report = self._risk_engine.analyze_portfolio(portfolio, scenarios or [])
        logger.info(
            "Analyzed paper portfolio id=%s positions=%d scenarios=%d violations=%d",
            portfolio.portfolio_id,
            len(portfolio.positions),
            len(scenarios or []),
            len(report.limit_violations),
        )
        return report

    def propose_position_size(
        self,
        request: PositionSizeRequest,
    ) -> PositionSizeProposal:
        portfolio = self.get(request.portfolio_id)
        return self._risk_engine.calculate_position_size(
            portfolio,
            ticker=request.ticker,
            sector=request.sector,
            price=request.price,
            requested_allocation_pct=request.requested_allocation_pct,
        )

    def analyze_request(
        self,
        request: RiskAnalysisRequest,
    ) -> PortfolioRiskReport:
        return self.analyze(request.portfolio_id, request.scenarios)

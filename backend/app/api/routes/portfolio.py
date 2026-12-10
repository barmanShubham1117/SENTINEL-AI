from fastapi import APIRouter, Depends, Query, status

from app.risk.config import load_risk_limits
from app.risk.engine import RiskEngine
from app.risk.models import (
    PaperPortfolio,
    PortfolioCreateRequest,
    PortfolioHistoryUpdateRequest,
    PortfolioRiskReport,
    PortfolioView,
    PositionSizeProposal,
    PositionSizeRequest,
    PositionUpsertRequest,
    RiskAnalysisRequest,
)
from app.risk.service import PaperPortfolioService
from app.risk.store import SQLitePaperPortfolioStore

router = APIRouter(prefix="/api/portfolio", tags=["Paper portfolio"])


def get_portfolio_store() -> SQLitePaperPortfolioStore:
    return SQLitePaperPortfolioStore()


def get_risk_engine() -> RiskEngine:
    return RiskEngine(load_risk_limits())


def get_paper_portfolio_service(
    store: SQLitePaperPortfolioStore = Depends(get_portfolio_store),
    engine: RiskEngine = Depends(get_risk_engine),
) -> PaperPortfolioService:
    return PaperPortfolioService(store, engine)


def _view(
    portfolio: PaperPortfolio,
    service: PaperPortfolioService,
) -> PortfolioView:
    return PortfolioView(
        portfolio=portfolio,
        risk=service.analyze(portfolio.portfolio_id),
    )


@router.get(
    "",
    response_model=PortfolioView,
    description=(
        "Returns a paper-only portfolio record and its deterministic risk report. "
        "No brokerage or exchange connection is used."
    ),
)
def get_portfolio(
    portfolio_id: str = Query(default="default", min_length=1, max_length=128),
    service: PaperPortfolioService = Depends(get_paper_portfolio_service),
) -> PortfolioView:
    portfolio = service.get(portfolio_id)
    return _view(portfolio, service)


@router.post(
    "",
    response_model=PortfolioView,
    status_code=status.HTTP_201_CREATED,
    description=(
        "Creates a paper portfolio from supplied balances and marks. "
        "This does not create a brokerage account or submit orders."
    ),
)
def create_portfolio(
    request: PortfolioCreateRequest,
    service: PaperPortfolioService = Depends(get_paper_portfolio_service),
) -> PortfolioView:
    portfolio = service.create(request)
    return _view(portfolio, service)


@router.post(
    "/positions",
    response_model=PortfolioView,
    description=(
        "Updates a paper position snapshot using user-supplied prices. "
        "No order is sent to any broker or exchange."
    ),
)
def upsert_paper_position(
    request: PositionUpsertRequest,
    service: PaperPortfolioService = Depends(get_paper_portfolio_service),
) -> PortfolioView:
    portfolio = service.update_position(request)
    return _view(portfolio, service)


@router.post(
    "/history",
    response_model=PortfolioView,
    description=(
        "Records user-supplied portfolio valuations for risk analysis; "
        "these are not verified market valuations."
    ),
)
def record_portfolio_history(
    request: PortfolioHistoryUpdateRequest,
    service: PaperPortfolioService = Depends(get_paper_portfolio_service),
) -> PortfolioView:
    portfolio = service.record_history(request)
    return _view(portfolio, service)


@router.post(
    "/positions/proposal",
    response_model=PositionSizeProposal,
    description=(
        "Calculates a constrained paper position size only; it does not place "
        "or route an order."
    ),
)
def propose_position_size(
    request: PositionSizeRequest,
    service: PaperPortfolioService = Depends(get_paper_portfolio_service),
) -> PositionSizeProposal:
    return service.propose_position_size(request)


@router.post(
    "/risk",
    response_model=PortfolioRiskReport,
    description=(
        "Runs deterministic risk calculations and supplied hypothetical stress "
        "scenarios on a paper portfolio."
    ),
)
def analyze_portfolio_risk(
    request: RiskAnalysisRequest,
    service: PaperPortfolioService = Depends(get_paper_portfolio_service),
) -> PortfolioRiskReport:
    return service.analyze_request(request)

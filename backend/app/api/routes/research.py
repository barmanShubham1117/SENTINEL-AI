from fastapi import APIRouter, BackgroundTasks, Depends, Query, status

from app.agents.verification import VerificationAgent
from app.data.normalization import normalize_ticker
from app.data.providers.yfinance import YFinanceProvider
from app.data.service import MarketDataService
from app.evidence.models import Evidence
from app.evidence.service import (
    EvidenceLedgerService,
    EvidenceVerificationService,
)
from app.evidence.store import SQLiteEvidenceLedger
from app.llm.providers.factory import create_llm_provider
from app.orchestrator.errors import ResearchInputError
from app.orchestrator.errors import ResearchRunConflictError
from app.orchestrator.schemas import (
    FeedItem,
    FeedItemSubmission,
    MarketShockDetails,
    MarketShockRerunRequest,
    ResearchReportResponse,
    ResearchRunRequest,
    ResearchRunSummary,
)
from app.orchestrator.service import ResearchOrchestratorService
from app.orchestrator.store import SQLiteResearchStore

research_router = APIRouter(prefix="/api/research-runs", tags=["Research runs"])
feed_router = APIRouter(prefix="/api/feed", tags=["Market event feed"])
market_shock_router = APIRouter(
    prefix="/api/market-shocks",
    tags=["Market Shock"],
)


def get_research_store() -> SQLiteResearchStore:
    return SQLiteResearchStore()


def get_research_service(
    store: SQLiteResearchStore = Depends(get_research_store),
) -> ResearchOrchestratorService:
    ledger_service = EvidenceLedgerService(SQLiteEvidenceLedger())
    return ResearchOrchestratorService(
        store=store,
        market_data=MarketDataService(YFinanceProvider()),
        evidence_ledger=ledger_service,
        provider_factory=create_llm_provider,
    )


@research_router.post(
    "",
    response_model=ResearchRunSummary,
    status_code=status.HTTP_202_ACCEPTED,
    description=(
        "Creates a durable execution ID and schedules a traceable research run. "
        "Poll the run endpoint for status, then retrieve its report."
    ),
)
def create_research_run(
    request: ResearchRunRequest,
    background_tasks: BackgroundTasks,
    service: ResearchOrchestratorService = Depends(get_research_service),
) -> ResearchRunSummary:
    run = service.create_run(request)
    background_tasks.add_task(service.execute_run, run.execution_id)
    return service.get_run_summary(run.execution_id)


@research_router.get("", response_model=list[ResearchRunSummary])
def list_research_runs(
    limit: int = Query(default=20, ge=1, le=100),
    ticker: str | None = Query(default=None, min_length=1, max_length=32),
    service: ResearchOrchestratorService = Depends(get_research_service),
) -> list[ResearchRunSummary]:
    normalized_ticker = normalize_ticker(ticker) if ticker else None
    return service.list_runs(limit=limit, ticker=normalized_ticker)


@research_router.get("/{execution_id}", response_model=ResearchRunSummary)
def get_research_run(
    execution_id: str,
    service: ResearchOrchestratorService = Depends(get_research_service),
) -> ResearchRunSummary:
    return service.get_run_summary(execution_id)


@research_router.get(
    "/{execution_id}/report",
    response_model=ResearchReportResponse,
)
def get_research_report(
    execution_id: str,
    service: ResearchOrchestratorService = Depends(get_research_service),
) -> ResearchReportResponse:
    run = service.get_run(execution_id)
    if run.status != "completed":
        raise ResearchRunConflictError(
            "The research report is available only after a run completes."
        )
    if (
        run.market_quote is None
        or run.quantitative_analysis is None
        or run.equity_research is None
        or run.macro_strategy is None
        or run.bull_research is None
        or run.bear_research is None
        or run.cro_report is None
        or run.verification_report is None
    ):
        raise ResearchInputError(
            "The completed run is missing required report components."
        )
    return ResearchReportResponse(
        execution_id=run.execution_id,
        ticker=run.ticker,
        created_at=run.created_at,
        market_quote=run.market_quote,
        quantitative_analysis=run.quantitative_analysis,
        equity_research=run.equity_research,
        macro_strategy=run.macro_strategy,
        bull_research=run.bull_research,
        bear_research=run.bear_research,
        report=run.cro_report,
        verification_report=run.verification_report,
        previous_forecast=run.previous_forecast,
        forecast_comparison=run.forecast_comparison,
        evidence_ids=run.evidence_ids,
    )


@research_router.get("/{execution_id}/evidence", response_model=list[Evidence])
def get_research_evidence(
    execution_id: str,
    service: ResearchOrchestratorService = Depends(get_research_service),
) -> list[Evidence]:
    return service.get_run_evidence(execution_id)


@feed_router.post("", response_model=FeedItem, status_code=status.HTTP_201_CREATED)
def add_feed_item(
    submission: FeedItemSubmission,
    service: ResearchOrchestratorService = Depends(get_research_service),
) -> FeedItem:
    return service.add_feed_item(submission)


@feed_router.get("", response_model=list[FeedItem])
def list_feed_items(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    service: ResearchOrchestratorService = Depends(get_research_service),
) -> list[FeedItem]:
    return service.list_feed_items(limit=limit, offset=offset)


@feed_router.get("/{feed_item_id}", response_model=FeedItem)
def get_feed_item(
    feed_item_id: str,
    service: ResearchOrchestratorService = Depends(get_research_service),
) -> FeedItem:
    return service.get_feed_item(feed_item_id)


@market_shock_router.post(
    "",
    response_model=FeedItem,
    status_code=status.HTTP_201_CREATED,
)
def add_market_shock(
    submission: FeedItemSubmission,
    service: ResearchOrchestratorService = Depends(get_research_service),
) -> FeedItem:
    return service.add_feed_item(submission)


@market_shock_router.get("", response_model=list[FeedItem])
def list_market_shocks(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    service: ResearchOrchestratorService = Depends(get_research_service),
) -> list[FeedItem]:
    return service.list_feed_items(limit=limit, offset=offset)


@market_shock_router.get("/{feed_item_id}", response_model=MarketShockDetails)
def get_market_shock(
    feed_item_id: str,
    service: ResearchOrchestratorService = Depends(get_research_service),
) -> MarketShockDetails:
    return service.get_market_shock(feed_item_id)


@market_shock_router.post(
    "/{feed_item_id}/rerun",
    response_model=ResearchRunSummary,
    status_code=status.HTTP_202_ACCEPTED,
)
def rerun_after_market_shock(
    feed_item_id: str,
    request: MarketShockRerunRequest,
    background_tasks: BackgroundTasks,
    service: ResearchOrchestratorService = Depends(get_research_service),
) -> ResearchRunSummary:
    run = service.create_shock_rerun(
        feed_item_id,
        request.baseline_run_id,
    )
    background_tasks.add_task(service.execute_run, run.execution_id)
    return service.get_run_summary(run.execution_id)

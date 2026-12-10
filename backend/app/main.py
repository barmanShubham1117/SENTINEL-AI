import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.api.routes.evidence import router as evidence_router
from app.api.routes.market import router as market_router
from app.api.routes.portfolio import router as portfolio_router
from app.api.routes.research import (
    feed_router,
    market_shock_router,
    research_router,
)
from app.data.errors import MarketDataError
from app.evidence.errors import EvidenceError
from app.llm.errors import (
    LLMConfigurationError,
    LLMError,
    LLMQuotaExceededError,
)
from app.risk.errors import (
    InsufficientPaperCashError,
    PortfolioAlreadyExistsError,
    PortfolioNotFoundError,
    RiskAnalysisInputError,
    RiskLimitViolationError,
)
from app.orchestrator.errors import OrchestrationError


class HealthResponse(BaseModel):
    status: str
    service: str


app = FastAPI(title="SENTINEL AI API")

cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(market_router)
app.include_router(evidence_router)
app.include_router(portfolio_router)
app.include_router(research_router)
app.include_router(feed_router)
app.include_router(market_shock_router)


@app.exception_handler(MarketDataError)
async def market_data_error_handler(
    _request: Request,
    exc: MarketDataError,
) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "detail": str(exc)},
    )


@app.exception_handler(EvidenceError)
async def evidence_error_handler(
    _request: Request,
    exc: EvidenceError,
) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "detail": str(exc)},
    )


@app.exception_handler(LLMError)
async def llm_error_handler(
    _request: Request,
    exc: LLMError,
) -> JSONResponse:
    if isinstance(exc, LLMQuotaExceededError):
        status_code = 429
    elif isinstance(exc, LLMConfigurationError):
        status_code = 503
    else:
        status_code = 502
    return JSONResponse(
        status_code=status_code,
        content={"code": "llm_error", "detail": str(exc)},
    )


@app.exception_handler(RiskLimitViolationError)
async def risk_limit_error_handler(
    _request: Request,
    exc: RiskLimitViolationError,
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "code": "risk_limit_violation",
            "detail": str(exc),
            "violations": [
                violation.model_dump(mode="json")
                for violation in exc.violations
            ],
        },
    )


@app.exception_handler(PortfolioNotFoundError)
async def portfolio_not_found_error_handler(
    _request: Request,
    exc: PortfolioNotFoundError,
) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={"code": "paper_portfolio_not_found", "detail": str(exc)},
    )


@app.exception_handler(PortfolioAlreadyExistsError)
async def portfolio_exists_error_handler(
    _request: Request,
    exc: PortfolioAlreadyExistsError,
) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={"code": "paper_portfolio_exists", "detail": str(exc)},
    )


@app.exception_handler(InsufficientPaperCashError)
async def paper_cash_error_handler(
    _request: Request,
    exc: InsufficientPaperCashError,
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"code": "insufficient_paper_cash", "detail": str(exc)},
    )


@app.exception_handler(RiskAnalysisInputError)
async def risk_input_error_handler(
    _request: Request,
    exc: RiskAnalysisInputError,
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"code": "invalid_risk_input", "detail": str(exc)},
    )


@app.exception_handler(OrchestrationError)
async def orchestration_error_handler(
    _request: Request,
    exc: OrchestrationError,
) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "detail": str(exc)},
    )


@app.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(status="ok", service="SENTINEL AI API")

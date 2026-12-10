import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.api.routes.evidence import router as evidence_router
from app.api.routes.market import router as market_router
from app.data.errors import MarketDataError
from app.evidence.errors import EvidenceError
from app.llm.errors import (
    LLMConfigurationError,
    LLMError,
    LLMQuotaExceededError,
)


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


@app.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(status="ok", service="SENTINEL AI API")

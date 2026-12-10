from fastapi import APIRouter, Depends

from app.data.providers.yfinance import YFinanceProvider
from app.data.schemas import HistoryResponse, QuoteResponse
from app.data.service import (
    HistoryInterval,
    HistoryPeriod,
    MarketDataService,
)

router = APIRouter(prefix="/api/market", tags=["Market data"])


def get_market_data_service() -> MarketDataService:
    return MarketDataService(YFinanceProvider())


@router.get("/quote/{ticker}", response_model=QuoteResponse)
def get_quote(
    ticker: str,
    service: MarketDataService = Depends(get_market_data_service),
) -> QuoteResponse:
    return service.get_quote(ticker)


@router.get("/history/{ticker}", response_model=HistoryResponse)
def get_history(
    ticker: str,
    period: HistoryPeriod = "1y",
    interval: HistoryInterval = "1d",
    service: MarketDataService = Depends(get_market_data_service),
) -> HistoryResponse:
    return service.get_history(ticker, period=period, interval=interval)

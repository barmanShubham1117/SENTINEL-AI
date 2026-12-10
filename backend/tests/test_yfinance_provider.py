from datetime import datetime

import pandas as pd
import pytest

from app.data.errors import MarketDataProviderError
from app.data.providers.yfinance import YFinanceProvider


def test_yfinance_provider_maps_company_info_and_ohlcv(monkeypatch) -> None:
    history = pd.DataFrame(
        {
            "Open": [100.0],
            "High": [105.0],
            "Low": [99.0],
            "Close": [104.0],
            "Volume": [2500],
        },
        index=pd.DatetimeIndex([datetime(2026, 12, 9, 10)], name="Date"),
    )

    class FakeTicker:
        info = {"longName": "Example Limited"}

        def history(self, **kwargs):
            assert kwargs == {
                "period": "1y",
                "interval": "1d",
                "auto_adjust": False,
            }
            return history

    requested_symbols: list[str] = []

    def fake_ticker(symbol: str) -> FakeTicker:
        requested_symbols.append(symbol)
        return FakeTicker()

    monkeypatch.setattr("app.data.providers.yfinance.yf.Ticker", fake_ticker)
    provider = YFinanceProvider()

    assert provider.fetch_company_info("RELIANCE.NS") == {
        "longName": "Example Limited"
    }
    records = provider.fetch_history("RELIANCE.NS", period="1y", interval="1d")

    assert records == [
        {
            "timestamp": history.index[0],
            "open": 100.0,
            "high": 105.0,
            "low": 99.0,
            "close": 104.0,
            "volume": 2500,
        }
    ]
    assert requested_symbols == ["RELIANCE.NS", "RELIANCE.NS"]


def test_yfinance_provider_wraps_provider_failures(monkeypatch) -> None:
    def failed_ticker(_symbol: str) -> None:
        raise RuntimeError("network unavailable")

    monkeypatch.setattr("app.data.providers.yfinance.yf.Ticker", failed_ticker)

    with pytest.raises(MarketDataProviderError, match="could not retrieve history"):
        YFinanceProvider().fetch_history("RELIANCE.NS", period="1y", interval="1d")


def test_yfinance_provider_preserves_missing_volume_for_quality_flags(monkeypatch) -> None:
    history = pd.DataFrame(
        {
            "Open": [100.0],
            "High": [105.0],
            "Low": [99.0],
            "Close": [104.0],
        },
        index=pd.DatetimeIndex([datetime(2026, 12, 9, 10)], name="Date"),
    )

    class FakeTicker:
        def history(self, **_kwargs):
            return history

    monkeypatch.setattr(
        "app.data.providers.yfinance.yf.Ticker",
        lambda _symbol: FakeTicker(),
    )

    records = YFinanceProvider().fetch_history(
        "RELIANCE.NS",
        period="1y",
        interval="1d",
    )

    assert records == [
        {
            "timestamp": history.index[0],
            "open": 100.0,
            "high": 105.0,
            "low": 99.0,
            "close": 104.0,
        }
    ]

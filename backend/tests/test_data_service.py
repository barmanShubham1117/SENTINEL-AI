from collections.abc import Mapping, Sequence
from datetime import datetime, timezone

import pytest
import pandas as pd

from app.data.errors import (
    InvalidTickerError,
    MarketDataNotFoundError,
    MarketDataProviderError,
)
from app.data.service import MarketDataService


class FakeProvider:
    source = "Mock market data"

    def __init__(
        self,
        records: Sequence[Mapping[str, object]] | None = None,
        info: Mapping[str, object] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.records = records or []
        self.info = info or {}
        self.error = error
        self.calls: list[tuple[str, str, str]] = []

    def fetch_company_info(self, symbol: str) -> Mapping[str, object]:
        if self.error:
            raise self.error
        return self.info

    def fetch_history(
        self,
        symbol: str,
        *,
        period: str,
        interval: str,
    ) -> Sequence[Mapping[str, object]]:
        self.calls.append((symbol, period, interval))
        if self.error:
            raise self.error
        return self.records


def valid_record(timestamp: str, close: str = "11.5") -> dict[str, object]:
    return {
        "timestamp": timestamp,
        "open": "10.0",
        "high": "12.0",
        "low": "9.0",
        "close": close,
        "volume": "1000",
    }


def test_quote_normalizes_nse_symbol_and_returns_company_and_timestamps() -> None:
    provider = FakeProvider(
        records=[
            valid_record("2026-12-08T10:00:00+05:30", "11"),
            valid_record("2026-12-09T10:00:00+05:30", "12"),
        ],
        info={
            "longName": "Reliance Industries Limited",
            "exchange": "NSI",
            "currency": "INR",
            "sector": "Energy",
        },
    )
    service = MarketDataService(provider)

    quote = service.get_quote(" reliance ")

    assert quote.symbol == "RELIANCE.NS"
    assert quote.company.name == "Reliance Industries Limited"
    assert quote.price == 12
    assert quote.change == 1
    assert quote.price_type == "latest_available_close"
    assert quote.source == provider.source
    assert quote.market_timestamp == datetime(
        2026, 12, 9, 4, 30, tzinfo=timezone.utc
    )
    assert quote.retrieved_at.tzinfo == timezone.utc
    assert provider.calls == [("RELIANCE.NS", "5d", "1d")]


def test_history_normalizes_numbers_and_flags_missing_values() -> None:
    incomplete = valid_record("2026-12-08T10:00:00+05:30")
    incomplete["open"] = float("nan")
    missing_volume = valid_record("2026-12-09T10:00:00+05:30")
    missing_volume["volume"] = None
    provider = FakeProvider(records=[incomplete, missing_volume])

    history = MarketDataService(provider).get_history("RELIANCE.NS")

    assert history.symbol == "RELIANCE.NS"
    assert history.bars[0].open == 10
    assert history.bars[0].volume is None
    assert history.data_quality.missing_data is True
    assert history.data_quality.missing_fields == ["open", "volume"]
    assert history.data_quality.dropped_rows == 1
    assert history.market_timestamp == history.bars[-1].timestamp


def test_history_accepts_nifty_50_benchmark_symbol() -> None:
    provider = FakeProvider(records=[valid_record("2026-12-09")])

    history = MarketDataService(provider).get_history("^NSEI")

    assert history.symbol == "^NSEI"
    assert provider.calls == [("^NSEI", "1y", "1d")]


def test_invalid_ticker_is_rejected_before_provider_call() -> None:
    provider = FakeProvider(records=[valid_record("2026-12-09")])

    with pytest.raises(InvalidTickerError, match="valid NSE symbol"):
        MarketDataService(provider).get_history("RELIANCE/BAD")

    assert provider.calls == []


def test_empty_provider_history_returns_actionable_not_found_error() -> None:
    with pytest.raises(MarketDataNotFoundError, match="No market data was returned"):
        MarketDataService(FakeProvider()).get_history("NOTAREALTICKER")


def test_missing_market_timestamp_is_omitted_and_flagged() -> None:
    record = valid_record("2026-12-09")
    record["timestamp"] = pd.NaT

    history = MarketDataService(
        FakeProvider(records=[record, valid_record("2026-12-08")])
    ).get_history("RELIANCE")

    assert len(history.bars) == 1
    assert history.data_quality.missing_data is True
    assert history.data_quality.missing_fields == ["timestamp"]
    assert history.data_quality.dropped_rows == 1


def test_provider_failure_is_not_silently_returned() -> None:
    provider = FakeProvider(error=MarketDataProviderError("provider unavailable"))

    with pytest.raises(MarketDataProviderError, match="provider unavailable"):
        MarketDataService(provider).get_history("RELIANCE")

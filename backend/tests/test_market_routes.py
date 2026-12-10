from collections.abc import Iterator, Mapping, Sequence

import pytest
from fastapi.testclient import TestClient

from app.api.routes.market import get_market_data_service
from app.data.errors import MarketDataProviderError
from app.data.service import MarketDataService
from app.main import app


def make_record(timestamp: str, close: float) -> dict[str, object]:
    return {
        "timestamp": timestamp,
        "open": close - 1,
        "high": close + 1,
        "low": close - 2,
        "close": close,
        "volume": 1200,
    }


class FakeProvider:
    source = "Mock market data"

    def __init__(self) -> None:
        self.records: Sequence[Mapping[str, object]] = [
            make_record("2026-12-08T10:00:00+05:30", 100),
            make_record("2026-12-09T10:00:00+05:30", 105),
        ]
        self.info: Mapping[str, object] = {
            "longName": "Reliance Industries Limited",
            "exchange": "NSI",
            "currency": "INR",
        }
        self.company_info_error: Exception | None = None
        self.error: Exception | None = None
        self.history_calls: list[tuple[str, str, str]] = []

    def fetch_company_info(self, _symbol: str) -> Mapping[str, object]:
        if self.company_info_error:
            raise self.company_info_error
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
        self.history_calls.append((symbol, period, interval))
        if self.error:
            raise self.error
        return self.records


@pytest.fixture
def provider() -> FakeProvider:
    return FakeProvider()


@pytest.fixture
def client(provider: FakeProvider) -> Iterator[TestClient]:
    app.dependency_overrides[get_market_data_service] = lambda: MarketDataService(
        provider
    )
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_market_data_service, None)


def test_quote_endpoint_returns_company_info_and_timestamped_close(
    client: TestClient,
    provider: FakeProvider,
) -> None:
    response = client.get("/api/market/quote/reliance")

    assert response.status_code == 200
    payload = response.json()
    assert payload["symbol"] == "RELIANCE.NS"
    assert payload["company"]["name"] == "Reliance Industries Limited"
    assert payload["price"] == 105
    assert payload["change"] == 5
    assert payload["price_type"] == "latest_available_close"
    assert payload["source"] == provider.source
    assert payload["market_timestamp"] == "2026-12-09T04:30:00Z"
    assert payload["retrieved_at"]


def test_history_endpoint_accepts_period_and_interval(
    client: TestClient,
    provider: FakeProvider,
) -> None:
    response = client.get(
        "/api/market/history/RELIANCE.NS",
        params={"period": "1mo", "interval": "1wk"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["symbol"] == "RELIANCE.NS"
    assert payload["period"] == "1mo"
    assert payload["interval"] == "1wk"
    assert len(payload["bars"]) == 2
    assert payload["source"] == provider.source
    assert provider.history_calls == [("RELIANCE.NS", "1mo", "1wk")]


def test_invalid_ticker_returns_useful_client_error(client: TestClient) -> None:
    response = client.get("/api/market/history/bad!ticker")

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_ticker"
    assert "valid NSE symbol" in response.json()["detail"]


def test_empty_history_returns_not_found(client: TestClient, provider: FakeProvider) -> None:
    provider.records = []

    response = client.get("/api/market/history/NOTAREALTICKER")

    assert response.status_code == 404
    assert response.json()["code"] == "market_data_not_found"
    assert "No market data was returned" in response.json()["detail"]


def test_provider_failure_returns_gateway_error(
    client: TestClient,
    provider: FakeProvider,
) -> None:
    provider.error = MarketDataProviderError("Yahoo Finance is unavailable")

    response = client.get("/api/market/history/RELIANCE")

    assert response.status_code == 502
    assert response.json()["code"] == "market_data_provider_error"
    assert "Yahoo Finance is unavailable" in response.json()["detail"]


def test_quote_survives_company_info_failure_with_quality_warning(
    client: TestClient,
    provider: FakeProvider,
) -> None:
    provider.company_info_error = MarketDataProviderError("company lookup failed")

    response = client.get("/api/market/quote/RELIANCE")

    assert response.status_code == 200
    payload = response.json()
    assert payload["data_quality"]["missing_data"] is True
    assert "company information is unavailable" in " ".join(
        payload["data_quality"]["warnings"]
    ).lower()

from fastapi.testclient import TestClient
import pytest

from app.api.routes.portfolio import get_portfolio_store, get_risk_engine
from app.main import app
from app.risk.engine import RiskEngine
from app.risk.store import SQLitePaperPortfolioStore


def test_paper_portfolio_routes_create_update_and_propose_sizes(tmp_path) -> None:
    store = SQLitePaperPortfolioStore(tmp_path / "portfolio-api.db")
    app.dependency_overrides[get_portfolio_store] = lambda: store
    app.dependency_overrides[get_risk_engine] = lambda: RiskEngine()
    try:
        with TestClient(app) as client:
            created = client.post(
                "/api/portfolio",
                json={"portfolio_id": "demo", "cash_balance": 10000},
            )
            updated = client.post(
                "/api/portfolio/positions",
                json={
                    "portfolio_id": "demo",
                    "ticker": "reliance.ns",
                    "sector": "Energy",
                    "quantity": 5,
                    "current_price": 100,
                },
            )
            proposal = client.post(
                "/api/portfolio/positions/proposal",
                json={
                    "portfolio_id": "demo",
                    "ticker": "tcs.ns",
                    "sector": "IT",
                    "price": 30,
                    "requested_allocation_pct": 5,
                },
            )
            loaded = client.get("/api/portfolio?portfolio_id=demo")

        assert created.status_code == 201
        assert created.json()["risk"]["portfolio_value"] == 10000
        assert updated.status_code == 200
        assert updated.json()["portfolio"]["cash_balance"] == 9500
        assert updated.json()["risk"]["position_exposures"][0]["ticker"] == (
            "RELIANCE.NS"
        )
        assert proposal.status_code == 200
        assert proposal.json()["shares_to_add"] == 16
        assert loaded.status_code == 200
        assert loaded.json()["portfolio"]["positions"][0]["quantity"] == 5
    finally:
        app.dependency_overrides.pop(get_portfolio_store, None)
        app.dependency_overrides.pop(get_risk_engine, None)


def test_portfolio_routes_reject_invalid_allocations_and_preserve_state(tmp_path) -> None:
    store = SQLitePaperPortfolioStore(tmp_path / "portfolio-limits.db")
    app.dependency_overrides[get_portfolio_store] = lambda: store
    app.dependency_overrides[get_risk_engine] = lambda: RiskEngine()
    try:
        with TestClient(app) as client:
            created = client.post(
                "/api/portfolio",
                json={"portfolio_id": "limited", "cash_balance": 10000},
            )
            rejected_position = client.post(
                "/api/portfolio/positions",
                json={
                    "portfolio_id": "limited",
                    "ticker": "A.NS",
                    "sector": "Energy",
                    "quantity": 11,
                    "current_price": 100,
                },
            )
            loaded = client.get("/api/portfolio?portfolio_id=limited")

        assert created.status_code == 201
        assert rejected_position.status_code == 422
        assert rejected_position.json()["code"] == "risk_limit_violation"
        assert loaded.status_code == 200
        assert loaded.json()["portfolio"]["positions"] == []
        assert loaded.json()["portfolio"]["cash_balance"] == 10000
    finally:
        app.dependency_overrides.pop(get_portfolio_store, None)
        app.dependency_overrides.pop(get_risk_engine, None)


def test_risk_route_returns_reproducible_stress_results(tmp_path) -> None:
    store = SQLitePaperPortfolioStore(tmp_path / "portfolio-stress.db")
    app.dependency_overrides[get_portfolio_store] = lambda: store
    app.dependency_overrides[get_risk_engine] = lambda: RiskEngine()
    try:
        with TestClient(app) as client:
            client.post(
                "/api/portfolio",
                json={
                    "portfolio_id": "stress",
                    "cash_balance": 9000,
                    "positions": [
                        {
                            "ticker": "A.NS",
                            "sector": "Energy",
                            "quantity": 10,
                            "average_cost": 100,
                            "current_price": 100,
                        }
                    ],
                },
            )
            response = client.post(
                "/api/portfolio/risk",
                json={
                    "portfolio_id": "stress",
                    "scenarios": [
                        {
                            "name": "Market down",
                            "description": "A hypothetical ten percent market shock.",
                            "default_shock_pct": -10,
                        }
                    ],
                },
            )

        assert response.status_code == 200
        result = response.json()["stress_scenarios"][0]
        assert result["portfolio_pnl"] == -100
        assert result["loss_amount"] == 100
        assert result["portfolio_value_after"] == 9900
    finally:
        app.dependency_overrides.pop(get_portfolio_store, None)
        app.dependency_overrides.pop(get_risk_engine, None)


def test_portfolio_history_records_drawdowns_and_marks_paper_restriction(tmp_path) -> None:
    store = SQLitePaperPortfolioStore(tmp_path / "portfolio-history.db")
    app.dependency_overrides[get_portfolio_store] = lambda: store
    app.dependency_overrides[get_risk_engine] = lambda: RiskEngine()
    try:
        with TestClient(app) as client:
            client.post(
                "/api/portfolio",
                json={"portfolio_id": "history", "cash_balance": 1000},
            )
            response = client.post(
                "/api/portfolio/history",
                json={
                    "portfolio_id": "history",
                    "observations": [
                        {"timestamp": "2026-01-01T00:00:00Z", "value": 1000},
                        {"timestamp": "2026-01-02T00:00:00Z", "value": 890},
                    ],
                },
            )
            loaded = client.get("/api/portfolio?portfolio_id=history")

        assert response.status_code == 200
        assert response.json()["portfolio"]["paper_trading_only"] is True
        assert response.json()["risk"]["maximum_drawdown_pct"]["value"] == pytest.approx(
            11
        )
        assert response.json()["risk"]["limit_violations"][0]["code"] == (
            "max_portfolio_drawdown"
        )
        assert loaded.json()["portfolio"]["history"][1]["value"] == 890
    finally:
        app.dependency_overrides.pop(get_portfolio_store, None)
        app.dependency_overrides.pop(get_risk_engine, None)


def test_portfolio_not_found_and_scenario_coverage_errors_are_explicit(tmp_path) -> None:
    store = SQLitePaperPortfolioStore(tmp_path / "portfolio-errors.db")
    app.dependency_overrides[get_portfolio_store] = lambda: store
    app.dependency_overrides[get_risk_engine] = lambda: RiskEngine()
    try:
        with TestClient(app) as client:
            missing = client.get("/api/portfolio")
            client.post(
                "/api/portfolio",
                json={
                    "portfolio_id": "coverage",
                    "cash_balance": 9000,
                    "positions": [
                        {
                            "ticker": "A.NS",
                            "sector": "Energy",
                            "quantity": 10,
                            "average_cost": 100,
                            "current_price": 100,
                        }
                    ],
                },
            )
            uncovered = client.post(
                "/api/portfolio/risk",
                json={
                    "portfolio_id": "coverage",
                    "scenarios": [
                        {
                            "name": "Incomplete",
                            "description": "Missing a shock for a held position.",
                            "ticker_shocks_pct": {"B.NS": -10},
                        }
                    ],
                },
            )

        assert missing.status_code == 404
        assert missing.json()["code"] == "paper_portfolio_not_found"
        assert uncovered.status_code == 422
        assert uncovered.json()["code"] == "invalid_risk_input"
    finally:
        app.dependency_overrides.pop(get_portfolio_store, None)
        app.dependency_overrides.pop(get_risk_engine, None)

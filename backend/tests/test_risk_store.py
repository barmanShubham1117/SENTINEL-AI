import pytest

from app.risk.errors import PortfolioAlreadyExistsError
from app.risk.models import PaperPortfolio
from app.risk.store import SQLitePaperPortfolioStore


def test_paper_portfolio_store_persists_records_and_rejects_duplicate_ids(
    tmp_path,
) -> None:
    database_path = tmp_path / "paper-portfolios.db"
    store = SQLitePaperPortfolioStore(database_path)
    portfolio = PaperPortfolio(
        portfolio_id="demo",
        cash_balance=10000,
    )

    store.create(portfolio)

    reloaded = SQLitePaperPortfolioStore(database_path).get("DEMO")
    assert reloaded == portfolio
    with pytest.raises(PortfolioAlreadyExistsError, match="DEMO"):
        store.create(portfolio)


def test_paper_portfolio_store_updates_existing_records(tmp_path) -> None:
    store = SQLitePaperPortfolioStore(tmp_path / "paper-portfolios.db")
    portfolio = PaperPortfolio(portfolio_id="default", cash_balance=10000)
    store.create(portfolio)
    updated = portfolio.model_copy(update={"cash_balance": 9000})

    store.update(updated)

    assert store.get().cash_balance == 9000

import logging
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.risk.errors import PortfolioAlreadyExistsError, PortfolioNotFoundError
from app.risk.models import PaperPortfolio

logger = logging.getLogger(__name__)


class SQLitePaperPortfolioStore:
    def __init__(self, database_path: str | Path | None = None) -> None:
        configured_path = database_path or os.getenv("PAPER_PORTFOLIO_PATH")
        self._database_path = (
            Path(configured_path)
            if configured_path is not None
            else Path(__file__).resolve().parents[2]
            / "instance"
            / "paper-portfolios.db"
        )
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @property
    def database_path(self) -> Path:
        return self._database_path

    def create(self, portfolio: PaperPortfolio) -> PaperPortfolio:
        try:
            with self._connection() as connection:
                connection.execute(
                    """
                    INSERT INTO paper_portfolios (portfolio_id, portfolio_json)
                    VALUES (?, ?)
                    """,
                    (portfolio.portfolio_id, portfolio.model_dump_json()),
                )
        except sqlite3.IntegrityError as exc:
            raise PortfolioAlreadyExistsError(
                f"Paper portfolio '{portfolio.portfolio_id}' already exists."
            ) from exc
        logger.info("Created paper portfolio id=%s", portfolio.portfolio_id)
        return portfolio

    def get(self, portfolio_id: str = "default") -> PaperPortfolio:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT portfolio_json FROM paper_portfolios
                WHERE portfolio_id = ?
                """,
                (portfolio_id,),
            ).fetchone()
        if row is None:
            raise PortfolioNotFoundError(
                f"Paper portfolio '{portfolio_id}' was not found."
            )
        return PaperPortfolio.model_validate_json(row["portfolio_json"])

    def update(self, portfolio: PaperPortfolio) -> PaperPortfolio:
        with self._connection() as connection:
            cursor = connection.execute(
                """
                UPDATE paper_portfolios
                SET portfolio_json = ?
                WHERE portfolio_id = ?
                """,
                (portfolio.model_dump_json(), portfolio.portfolio_id),
            )
        if cursor.rowcount == 0:
            raise PortfolioNotFoundError(
                f"Paper portfolio '{portfolio.portfolio_id}' was not found."
            )
        logger.info("Updated paper portfolio id=%s", portfolio.portfolio_id)
        return portfolio

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._database_path, timeout=5)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS paper_portfolios (
                    portfolio_id TEXT PRIMARY KEY,
                    portfolio_json TEXT NOT NULL
                )
                """
            )

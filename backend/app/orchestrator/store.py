import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.orchestrator.errors import (
    FeedItemNotFoundError,
    ResearchRunNotFoundError,
)
from app.orchestrator.schemas import (
    FeedItem,
    ResearchRun,
    ResearchRunSummary,
)
from app.logging_config import get_logger

logger = get_logger(__name__)


class SQLiteResearchStore:
    def __init__(self, database_path: str | Path | None = None) -> None:
        configured_path = database_path or os.getenv("RESEARCH_STORE_PATH")
        self._database_path = (
            Path(configured_path)
            if configured_path is not None
            else Path(__file__).resolve().parents[2]
            / "instance"
            / "research-runs.db"
        )
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @property
    def database_path(self) -> Path:
        return self._database_path

    def create_feed_item(self, item: FeedItem) -> FeedItem:
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO feed_items (feed_item_id, created_at, item_json)
                VALUES (?, ?, ?)
                """,
                (
                    item.feed_item_id,
                    item.created_at.isoformat(),
                    item.model_dump_json(),
                ),
            )
        logger.info(
            "Stored research feed item id=%s scenario=%s",
            item.feed_item_id,
            item.scenario,
        )
        return item

    def get_feed_item(self, feed_item_id: str) -> FeedItem:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT item_json FROM feed_items WHERE feed_item_id = ?",
                (feed_item_id,),
            ).fetchone()
        if row is None:
            raise FeedItemNotFoundError(
                f"Feed item '{feed_item_id}' was not found."
            )
        return FeedItem.model_validate_json(row["item_json"])

    def list_feed_items(self, *, limit: int = 50, offset: int = 0) -> list[FeedItem]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT item_json FROM feed_items
                ORDER BY created_at DESC, feed_item_id DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()
        return [FeedItem.model_validate_json(row["item_json"]) for row in rows]

    def create_run(self, run: ResearchRun) -> ResearchRun:
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO research_runs (
                    execution_id, ticker, status, updated_at, run_json
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    run.execution_id,
                    run.ticker,
                    run.status,
                    run.updated_at.isoformat(),
                    run.model_dump_json(),
                ),
            )
            connection.executemany(
                """
                INSERT INTO run_feed_items (execution_id, feed_item_id)
                VALUES (?, ?)
                """,
                [
                    (run.execution_id, feed_item_id)
                    for feed_item_id in run.feed_item_ids
                ],
            )
        logger.info(
            "Created research run execution_id=%s ticker=%s",
            run.execution_id,
            run.ticker,
        )
        return run

    def get_run(self, execution_id: str) -> ResearchRun:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT run_json FROM research_runs WHERE execution_id = ?",
                (execution_id,),
            ).fetchone()
        if row is None:
            raise ResearchRunNotFoundError(
                f"Research run '{execution_id}' was not found."
            )
        return ResearchRun.model_validate_json(row["run_json"])

    def get_run_summary(self, execution_id: str) -> ResearchRunSummary:
        return self._summary(self.get_run(execution_id))

    def update_run(self, run: ResearchRun) -> ResearchRun:
        with self._connection() as connection:
            cursor = connection.execute(
                """
                UPDATE research_runs
                SET ticker = ?, status = ?, updated_at = ?, run_json = ?
                WHERE execution_id = ?
                """,
                (
                    run.ticker,
                    run.status,
                    run.updated_at.isoformat(),
                    run.model_dump_json(),
                    run.execution_id,
                ),
            )
            if cursor.rowcount == 0:
                raise ResearchRunNotFoundError(
                    f"Research run '{run.execution_id}' was not found."
                )
            connection.execute(
                "DELETE FROM run_feed_items WHERE execution_id = ?",
                (run.execution_id,),
            )
            connection.executemany(
                """
                INSERT INTO run_feed_items (execution_id, feed_item_id)
                VALUES (?, ?)
                """,
                [
                    (run.execution_id, feed_item_id)
                    for feed_item_id in run.feed_item_ids
                ],
            )
        logger.info(
            "Updated research run execution_id=%s status=%s stage=%s",
            run.execution_id,
            run.status,
            run.stage,
        )
        return run

    def list_run_summaries(
        self,
        *,
        limit: int = 20,
        ticker: str | None = None,
    ) -> list[ResearchRunSummary]:
        with self._connection() as connection:
            if ticker is None:
                rows = connection.execute(
                    """
                    SELECT run_json FROM research_runs
                    ORDER BY updated_at DESC, execution_id DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT run_json FROM research_runs
                    WHERE ticker = ?
                    ORDER BY updated_at DESC, execution_id DESC
                    LIMIT ?
                    """,
                    (ticker, limit),
                ).fetchall()
        return [self._summary(ResearchRun.model_validate_json(row["run_json"])) for row in rows]

    def latest_completed_run(self, ticker: str) -> ResearchRun | None:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT run_json FROM research_runs
                WHERE ticker = ? AND status = 'completed'
                ORDER BY updated_at DESC, execution_id DESC
                LIMIT 1
                """,
                (ticker,),
            ).fetchone()
        return (
            ResearchRun.model_validate_json(row["run_json"])
            if row is not None
            else None
        )

    def latest_run_for_feed_item(
        self,
        feed_item_id: str,
    ) -> ResearchRunSummary | None:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT runs.run_json
                FROM research_runs AS runs
                JOIN run_feed_items AS items
                  ON items.execution_id = runs.execution_id
                WHERE items.feed_item_id = ?
                ORDER BY runs.updated_at DESC, runs.execution_id DESC
                LIMIT 1
                """,
                (feed_item_id,),
            ).fetchone()
        if row is None:
            return None
        return self._summary(ResearchRun.model_validate_json(row["run_json"]))

    @staticmethod
    def _summary(run: ResearchRun) -> ResearchRunSummary:
        forecast = run.cro_report.forecast if run.cro_report else None
        return ResearchRunSummary(
            execution_id=run.execution_id,
            ticker=run.ticker,
            benchmark_symbol=run.benchmark_symbol,
            status=run.status,
            stage=run.stage,
            progress_percent=run.progress_percent,
            agent_states=run.agent_states,
            created_at=run.created_at,
            updated_at=run.updated_at,
            forecast_direction=(
                forecast.expected_direction if forecast is not None else None
            ),
            forecast_probability=(
                forecast.probability if forecast is not None else None
            ),
            error_message=run.error_message,
        )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection: sqlite3.Connection | None = None
        try:
            connection = self._connect()
            with connection:
                yield connection
        except sqlite3.IntegrityError:
            logger.warning(
                "Research store constraint rejected a database operation."
            )
            raise
        except sqlite3.Error as exc:
            logger.error(
                "Research store database operation failed error_type=%s",
                type(exc).__name__,
            )
            raise
        finally:
            if connection is not None:
                connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS feed_items (
                    feed_item_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    item_json TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS research_runs (
                    execution_id TEXT PRIMARY KEY,
                    ticker TEXT NOT NULL,
                    status TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    run_json TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS research_runs_ticker_status_updated
                ON research_runs (ticker, status, updated_at DESC)
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS run_feed_items (
                    execution_id TEXT NOT NULL,
                    feed_item_id TEXT NOT NULL,
                    PRIMARY KEY (execution_id, feed_item_id),
                    FOREIGN KEY (execution_id)
                        REFERENCES research_runs (execution_id),
                    FOREIGN KEY (feed_item_id)
                        REFERENCES feed_items (feed_item_id)
                )
                """
            )

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.evidence.errors import (
    DuplicateEvidenceError,
    EvidenceNotFoundError,
    VerificationReportNotFoundError,
)
from app.evidence.models import Evidence, VerificationReport
from app.logging_config import get_logger

logger = get_logger(__name__)


class SQLiteEvidenceLedger:
    def __init__(self, database_path: str | Path | None = None) -> None:
        configured_path = database_path or os.getenv("EVIDENCE_LEDGER_PATH")
        self._database_path = (
            Path(configured_path)
            if configured_path is not None
            else Path(__file__).resolve().parents[2]
            / "instance"
            / "evidence-ledger.db"
        )
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @property
    def database_path(self) -> Path:
        return self._database_path

    def add_evidence(self, evidence: Evidence) -> Evidence:
        try:
            with self._connection() as connection:
                connection.execute(
                    """
                    INSERT INTO evidence (evidence_id, evidence_json)
                    VALUES (?, ?)
                    """,
                    (evidence.evidence_id, evidence.model_dump_json()),
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateEvidenceError(
                f"Evidence ID '{evidence.evidence_id}' already exists."
            ) from exc
        logger.info("Stored evidence id=%s", evidence.evidence_id)
        return evidence

    def get_evidence(self, evidence_id: str) -> Evidence:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT evidence_json FROM evidence WHERE evidence_id = ?",
                (evidence_id,),
            ).fetchone()
        if row is None:
            raise EvidenceNotFoundError(f"Evidence ID '{evidence_id}' was not found.")
        return Evidence.model_validate_json(row["evidence_json"])

    def get_evidence_many(self, evidence_ids: list[str]) -> list[Evidence]:
        return [self.get_evidence(evidence_id) for evidence_id in evidence_ids]

    def list_evidence(self, *, limit: int = 100, offset: int = 0) -> list[Evidence]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT evidence_json FROM evidence
                ORDER BY rowid DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()
        return [Evidence.model_validate_json(row["evidence_json"]) for row in rows]

    def save_report(self, report: VerificationReport) -> VerificationReport:
        try:
            with self._connection() as connection:
                connection.execute(
                    """
                    INSERT INTO verification_reports (report_id, report_json)
                    VALUES (?, ?)
                    """,
                    (report.report_id, report.model_dump_json()),
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateEvidenceError(
                f"Verification report ID '{report.report_id}' already exists."
            ) from exc
        status_counts = {
            status: sum(claim.status == status for claim in report.claims)
            for status in sorted({claim.status for claim in report.claims})
        }
        logger.info(
            "Stored verification report id=%s claims=%d statuses=%s "
            "suspicious_evidence_count=%d",
            report.report_id,
            len(report.claims),
            status_counts,
            len(report.suspicious_evidence_ids),
        )
        return report

    def get_report(self, report_id: str) -> VerificationReport:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT report_json FROM verification_reports
                WHERE report_id = ?
                """,
                (report_id,),
            ).fetchone()
        if row is None:
            raise VerificationReportNotFoundError(
                f"Verification report ID '{report_id}' was not found."
            )
        return VerificationReport.model_validate_json(row["report_json"])

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._database_path, timeout=5)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection: sqlite3.Connection | None = None
        try:
            connection = self._connect()
            with connection:
                yield connection
        except sqlite3.IntegrityError:
            logger.warning("Evidence ledger constraint rejected a database operation.")
            raise
        except sqlite3.Error as exc:
            logger.error(
                "Evidence ledger database operation failed error_type=%s",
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
                CREATE TABLE IF NOT EXISTS evidence (
                    evidence_id TEXT PRIMARY KEY,
                    evidence_json TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS verification_reports (
                    report_id TEXT PRIMARY KEY,
                    report_json TEXT NOT NULL
                )
                """
            )

from datetime import datetime, timezone

from app.agents.errors import AgentOutputValidationError
from app.agents.verification import VerificationAgent
from app.evidence.errors import (
    EvidenceNotFoundError,
    EvidenceVerificationError,
    InvalidEvidenceReferenceError,
)
from app.evidence.context import compact_evidence_content
from app.llm.errors import LLMError
from app.logging_config import get_logger
from app.evidence.models import (
    ClaimVerification,
    Evidence,
    EvidenceReliabilityMetadata,
    EvidenceSubmission,
    SourceAvailability,
    VerificationAgentOutput,
    VerificationClaim,
    VerificationEvidence,
    VerificationInput,
    VerificationReport,
    VerificationRequest,
)
from app.evidence.prompt_injection import detect_evidence_prompt_injection
from app.evidence.store import SQLiteEvidenceLedger
from app.evidence.url_check import SourceAvailabilityChecker

logger = get_logger(__name__)


def _verification_evidence(evidence: Evidence) -> VerificationEvidence:
    return VerificationEvidence(
        evidence_id=evidence.evidence_id,
        source_name=evidence.source_name,
        source_type=evidence.source_type,
        source_url=evidence.source_url,
        publisher=evidence.publisher,
        title=evidence.title,
        document_date=evidence.document_date,
        published_at=evidence.published_at,
        retrieved_at=evidence.retrieved_at,
        content=compact_evidence_content(evidence),
        source_reliability=evidence.source_reliability,
        reliability_reason=evidence.reliability_reason,
        prompt_injection_flags=evidence.prompt_injection_flags,
    )


class EvidenceLedgerService:
    def __init__(
        self,
        ledger: SQLiteEvidenceLedger,
        availability_checker: SourceAvailabilityChecker | None = None,
    ) -> None:
        self._ledger = ledger
        self._availability_checker = (
            availability_checker or SourceAvailabilityChecker()
        )

    async def add_evidence(
        self,
        submission: EvidenceSubmission,
        *,
        check_source_availability: bool = False,
    ) -> Evidence:
        evidence_data = submission.model_dump(mode="python", exclude_none=True)
        evidence_data["verification_status"] = "pending"
        evidence_data["prompt_injection_flags"] = detect_evidence_prompt_injection(
            submission
        )

        if check_source_availability:
            if submission.source_url is None:
                evidence_data["source_availability"] = SourceAvailability(
                    status="unknown",
                    checked_at=datetime.now(timezone.utc),
                    reason_code="source_url_missing",
                )
            else:
                evidence_data["source_availability"] = (
                    await self._availability_checker.check(submission.source_url)
                )

        evidence = Evidence.model_validate(evidence_data)
        saved = self._ledger.add_evidence(evidence)
        logger.info(
            "Added evidence id=%s prompt_injection_flags=%d",
            saved.evidence_id,
            len(saved.prompt_injection_flags),
        )
        return saved

    def get_evidence(self, evidence_id: str) -> Evidence:
        return self._ledger.get_evidence(evidence_id)

    def list_evidence(self, *, limit: int = 100, offset: int = 0) -> list[Evidence]:
        return self._ledger.list_evidence(limit=limit, offset=offset)

    def get_report(self, report_id: str) -> VerificationReport:
        return self._ledger.get_report(report_id)

    def save_report(self, report: VerificationReport) -> VerificationReport:
        return self._ledger.save_report(report)


class EvidenceVerificationService:
    def __init__(
        self,
        ledger_service: EvidenceLedgerService,
        verification_agent: VerificationAgent,
    ) -> None:
        self._ledger_service = ledger_service
        self._verification_agent = verification_agent

    async def verify(
        self,
        request: VerificationRequest,
        *,
        additional_warnings: list[str] | None = None,
        additional_suspicious_evidence_ids: list[str] | None = None,
    ) -> VerificationReport:
        evidence_ids = list(
            dict.fromkeys(
                [
                    *(
                        evidence_id
                        for claim in request.claims
                        for evidence_id in claim.evidence_ids
                    ),
                    *request.additional_evidence_ids,
                ]
            )
        )
        evidence_by_id: dict[str, Evidence] = {}
        missing_ids: list[str] = []
        for evidence_id in evidence_ids:
            try:
                evidence_by_id[evidence_id] = self._ledger_service.get_evidence(
                    evidence_id
                )
            except EvidenceNotFoundError:
                missing_ids.append(evidence_id)
        if missing_ids:
            logger.warning(
                "Evidence verification references missing records count=%d",
                len(missing_ids),
            )
            missing = ", ".join(sorted(missing_ids))
            raise InvalidEvidenceReferenceError(
                f"Verification request references evidence IDs not in the ledger: "
                f"{missing}."
            )

        evidence_by_id = {
            evidence_id: item.model_copy(
                update={
                    "prompt_injection_flags": detect_evidence_prompt_injection(item)
                }
            )
            for evidence_id, item in evidence_by_id.items()
        }
        evidence = list(evidence_by_id.values())
        evidence_content_chars = sum(len(item.content) for item in evidence)
        agent_input = VerificationInput(
            claims=request.claims,
            evidence=[_verification_evidence(item) for item in evidence],
        )
        logger.info(
            "Prepared evidence verification input evidence_count=%d "
            "content_chars_before=%d content_chars_after=%d",
            len(evidence),
            evidence_content_chars,
            sum(len(item.content) for item in agent_input.evidence),
        )
        try:
            result = await self._verification_agent.run(agent_input)
        except AgentOutputValidationError as exc:
            logger.warning(
                "Evidence verification failed due to invalid agent output (%s).",
                type(exc).__name__,
            )
            raise EvidenceVerificationError(
                "The verification provider returned an invalid or unsafe report."
            ) from exc
        except LLMError as exc:
            logger.warning(
                "Evidence verification provider failed error_type=%s",
                type(exc).__name__,
            )
            raise

        report = self._build_report(
            request.claims,
            evidence_by_id,
            result.output,
        )
        report_data = report.model_dump(mode="python")
        report_data["model_metadata"] = result.metadata
        report_data["warnings"] = list(
            dict.fromkeys(
                report.warnings + (additional_warnings or [])
            )
        )
        report_data["suspicious_evidence_ids"] = sorted(
            set(report.suspicious_evidence_ids)
            | set(additional_suspicious_evidence_ids or [])
        )
        report = VerificationReport.model_validate(report_data)
        saved_report = self._ledger_service.save_report(report)
        logger.info(
            "Completed evidence verification report_id=%s model=%s latency_ms=%s",
            saved_report.report_id,
            result.metadata.model,
            result.metadata.latency_ms,
        )
        return saved_report

    @staticmethod
    def _build_report(
        claims: list[VerificationClaim],
        evidence_by_id: dict[str, Evidence],
        output: VerificationAgentOutput,
    ) -> VerificationReport:
        assessments = {item.claim_id: item for item in output.assessments}
        claim_results: list[ClaimVerification] = []
        suspicious_evidence_ids = sorted(
            evidence_id
            for evidence_id, evidence in evidence_by_id.items()
            if evidence.prompt_injection_flags
        )
        warnings = list(output.warnings)
        warnings.extend(
            f"Prompt-injection-like content was detected in evidence {evidence_id} "
            "and treated as untrusted data."
            for evidence_id in suspicious_evidence_ids
        )

        for claim in claims:
            assessment = assessments[claim.claim_id]
            metadata_ids = sorted(
                set(claim.evidence_ids)
                | set(assessment.supporting_evidence_ids)
                | set(assessment.contradicting_evidence_ids)
            )
            source_metadata = [
                EvidenceReliabilityMetadata(
                    evidence_id=evidence_id,
                    source_name=evidence_by_id[evidence_id].source_name,
                    source_url=evidence_by_id[evidence_id].source_url,
                    document_date=evidence_by_id[evidence_id].document_date,
                    retrieved_at=evidence_by_id[evidence_id].retrieved_at,
                    source_reliability=evidence_by_id[evidence_id].source_reliability,
                    reliability_reason=evidence_by_id[evidence_id].reliability_reason,
                    source_availability=evidence_by_id[
                        evidence_id
                    ].source_availability,
                    prompt_injection_flags=evidence_by_id[
                        evidence_id
                    ].prompt_injection_flags,
                )
                for evidence_id in metadata_ids
            ]
            claim_results.append(
                ClaimVerification(
                    claim_id=claim.claim_id,
                    claim_text=claim.text,
                    claim_type=claim.claim_type,
                    evidence_ids=claim.evidence_ids,
                    status=assessment.status,
                    supporting_evidence_ids=assessment.supporting_evidence_ids,
                    contradicting_evidence_ids=assessment.contradicting_evidence_ids,
                    explanation=assessment.explanation,
                    confidence=assessment.confidence,
                    source_reliability=source_metadata,
                )
            )

        return VerificationReport(
            summary=output.summary,
            claims=claim_results,
            suspicious_evidence_ids=suspicious_evidence_ids,
            warnings=warnings,
        )

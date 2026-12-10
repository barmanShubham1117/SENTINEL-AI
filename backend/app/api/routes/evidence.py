from fastapi import APIRouter, Depends, Query

from app.agents.verification import VerificationAgent
from app.evidence.models import (
    Evidence,
    EvidenceSubmission,
    VerificationReport,
    VerificationRequest,
)
from app.evidence.service import (
    EvidenceLedgerService,
    EvidenceVerificationService,
)
from app.evidence.store import SQLiteEvidenceLedger
from app.evidence.url_check import SourceAvailabilityChecker
from app.llm.providers.factory import create_llm_provider

router = APIRouter(prefix="/api/evidence", tags=["Evidence"])


def get_evidence_ledger() -> SQLiteEvidenceLedger:
    return SQLiteEvidenceLedger()


def get_source_availability_checker() -> SourceAvailabilityChecker:
    return SourceAvailabilityChecker()


def get_evidence_ledger_service(
    ledger: SQLiteEvidenceLedger = Depends(get_evidence_ledger),
    availability_checker: SourceAvailabilityChecker = Depends(
        get_source_availability_checker
    ),
) -> EvidenceLedgerService:
    return EvidenceLedgerService(ledger, availability_checker)


def get_verification_agent() -> VerificationAgent:
    return VerificationAgent(create_llm_provider())


def get_evidence_verification_service(
    ledger_service: EvidenceLedgerService = Depends(get_evidence_ledger_service),
    agent: VerificationAgent = Depends(get_verification_agent),
) -> EvidenceVerificationService:
    return EvidenceVerificationService(ledger_service, agent)


@router.post("", response_model=Evidence, status_code=201)
async def add_evidence(
    submission: EvidenceSubmission,
    check_source_availability: bool = False,
    service: EvidenceLedgerService = Depends(get_evidence_ledger_service),
) -> Evidence:
    return await service.add_evidence(
        submission,
        check_source_availability=check_source_availability,
    )


@router.get("", response_model=list[Evidence])
def list_evidence(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    service: EvidenceLedgerService = Depends(get_evidence_ledger_service),
) -> list[Evidence]:
    return service.list_evidence(limit=limit, offset=offset)


@router.post("/verify", response_model=VerificationReport)
async def verify_claims(
    request: VerificationRequest,
    service: EvidenceVerificationService = Depends(
        get_evidence_verification_service
    ),
) -> VerificationReport:
    return await service.verify(request)


@router.get("/reports/{report_id}", response_model=VerificationReport)
def get_verification_report(
    report_id: str,
    service: EvidenceLedgerService = Depends(get_evidence_ledger_service),
) -> VerificationReport:
    return service.get_report(report_id)


@router.get("/{evidence_id}", response_model=Evidence)
def get_evidence(
    evidence_id: str,
    service: EvidenceLedgerService = Depends(get_evidence_ledger_service),
) -> Evidence:
    return service.get_evidence(evidence_id)

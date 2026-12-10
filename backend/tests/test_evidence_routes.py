from typing import Any

from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.agents.verification import VerificationAgent
from app.api.routes.evidence import get_evidence_ledger, get_verification_agent
from app.evidence.models import ClaimAssessment, VerificationAgentOutput
from app.evidence.store import SQLiteEvidenceLedger
from app.llm.models import LLMMetadata, LLMResult
from app.llm.providers.base import LLMProvider
from app.main import app


class FakeProvider(LLMProvider):
    def __init__(self, output: VerificationAgentOutput) -> None:
        self.output = output

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_input: BaseModel,
        output_schema: type[BaseModel],
    ) -> LLMResult[Any]:
        return LLMResult(
            output=self.output,
            metadata=LLMMetadata(provider="mock", model="mock", latency_ms=1),
        )


def test_evidence_api_stores_lists_and_retrieves_evidence(tmp_path) -> None:
    ledger = SQLiteEvidenceLedger(tmp_path / "api-ledger.db")
    app.dependency_overrides[get_evidence_ledger] = lambda: ledger
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/evidence",
                json={
                    "evidence_id": "E001",
                    "source_name": "Exchange filing",
                    "source_type": "public_filing",
                    "source_url": "https://example.com/filing",
                    "document_date": "2026-01-01",
                    "content": "The filing reports an annual result.",
                },
            )
            listed = client.get("/api/evidence")
            retrieved = client.get("/api/evidence/E001")
            duplicate = client.post(
                "/api/evidence",
                json={
                    "evidence_id": "E001",
                    "source_name": "Another filing",
                    "source_type": "public_filing",
                    "content": "Duplicate ID.",
                },
            )
            caller_marked_verified = client.post(
                "/api/evidence",
                json={
                    "evidence_id": "E002",
                    "source_name": "Unreviewed source",
                    "source_type": "public_filing",
                    "content": "Unreviewed.",
                    "verification_status": "verified",
                },
            )

        assert response.status_code == 201
        assert response.json()["verification_status"] == "pending"
        assert response.json()["evidence_id"] == "E001"
        assert listed.status_code == 200
        assert len(listed.json()) == 1
        assert retrieved.status_code == 200
        assert retrieved.json()["source_name"] == "Exchange filing"
        assert duplicate.status_code == 409
        assert duplicate.json()["code"] == "duplicate_evidence"
        assert caller_marked_verified.status_code == 422
    finally:
        app.dependency_overrides.pop(get_evidence_ledger, None)


def test_evidence_api_verifies_and_retrieves_a_persisted_report(tmp_path) -> None:
    ledger = SQLiteEvidenceLedger(tmp_path / "verification-api-ledger.db")
    output = VerificationAgentOutput(
        summary="The filing supports the supplied claim.",
        assessments=[
            ClaimAssessment(
                claim_id="C001",
                status="supported",
                supporting_evidence_ids=["E001"],
                contradicting_evidence_ids=[],
                explanation="Evidence E001 reports the stated result.",
                confidence=0.9,
            )
        ],
        warnings=[],
    )
    app.dependency_overrides[get_evidence_ledger] = lambda: ledger
    app.dependency_overrides[get_verification_agent] = lambda: VerificationAgent(
        FakeProvider(output)
    )
    try:
        with TestClient(app) as client:
            added = client.post(
                "/api/evidence",
                json={
                    "evidence_id": "E001",
                    "source_name": "Exchange filing",
                    "source_type": "public_filing",
                    "content": "The filing reports an annual result.",
                },
            )
            verified = client.post(
                "/api/evidence/verify",
                json={
                    "claims": [
                        {
                            "claim_id": "C001",
                            "text": "The filing reports an annual result.",
                            "claim_type": "fact",
                            "evidence_ids": ["E001"],
                        }
                    ]
                },
            )
            invalid_reference = client.post(
                "/api/evidence/verify",
                json={
                    "claims": [
                        {
                            "claim_id": "C002",
                            "text": "Claim with a missing source.",
                            "claim_type": "fact",
                            "evidence_ids": ["E404"],
                        }
                    ]
                },
            )
            report_id = verified.json()["report_id"]
            reloaded = client.get(f"/api/evidence/reports/{report_id}")

        assert added.status_code == 201
        assert verified.status_code == 200
        assert invalid_reference.status_code == 422
        assert invalid_reference.json()["code"] == "invalid_evidence_reference"
        assert verified.json()["claims"][0]["status"] == "supported"
        assert verified.json()["claims"][0]["evidence_ids"] == ["E001"]
        assert reloaded.status_code == 200
        assert reloaded.json() == verified.json()
    finally:
        app.dependency_overrides.pop(get_evidence_ledger, None)
        app.dependency_overrides.pop(get_verification_agent, None)

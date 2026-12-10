from datetime import date, datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.llm.models import LLMMetadata

SourceReliability = Literal["high", "medium", "low", "unknown"]
SourceVerificationStatus = Literal["pending", "verified", "flagged"]
SourceAvailabilityStatus = Literal[
    "not_checked",
    "available",
    "unavailable",
    "blocked",
    "unknown",
]
ClaimType = Literal["fact", "interpretation", "assumption", "hypothesis", "estimate", "opinion"]
VerificationStatus = Literal[
    "supported",
    "partially_supported",
    "contradicted",
    "unverified",
    "suspicious",
    "insufficient_evidence",
]


class SourceAvailability(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: SourceAvailabilityStatus = "not_checked"
    checked_at: datetime | None = None
    http_status: int | None = Field(default=None, ge=100, le=599)
    reason_code: str | None = None


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    source_name: str = Field(min_length=1)
    source_type: str = Field(min_length=1)
    source_url: AnyHttpUrl | None = None
    publisher: str | None = None
    title: str | None = None
    document_date: date | None = None
    published_at: datetime | None = None
    retrieved_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    content: str = Field(min_length=1, max_length=100_000)
    source_reliability: SourceReliability = "unknown"
    reliability_reason: str | None = None
    verification_status: SourceVerificationStatus = "pending"
    prompt_injection_flags: list[str] = Field(default_factory=list)
    source_availability: SourceAvailability = Field(
        default_factory=SourceAvailability
    )

    @field_validator("source_url")
    @classmethod
    def reject_credentials_in_source_url(
        cls,
        value: AnyHttpUrl | None,
    ) -> AnyHttpUrl | None:
        if value is not None and (value.username is not None or value.password is not None):
            raise ValueError("Source URLs must not contain embedded credentials.")
        return value

    @field_validator("retrieved_at")
    @classmethod
    def require_timezone_aware_retrieval_time(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("retrieved_at must include a timezone.")
        return value


class VerificationClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    claim_type: ClaimType
    evidence_ids: list[str] = Field(default_factory=list)

    @field_validator("evidence_ids")
    @classmethod
    def require_unique_evidence_ids(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("Claim evidence IDs must be unique.")
        return value


class VerificationEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(min_length=1)
    source_name: str = Field(min_length=1)
    source_type: str = Field(min_length=1)
    source_url: AnyHttpUrl | None = None
    publisher: str | None = None
    title: str | None = None
    document_date: date | None = None
    published_at: datetime | None = None
    retrieved_at: datetime | None = None
    content: str = Field(min_length=1, max_length=100_000)
    source_reliability: SourceReliability = "unknown"
    reliability_reason: str | None = None
    prompt_injection_flags: list[str] = Field(default_factory=list)


class VerificationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claims: list[VerificationClaim] = Field(min_length=1, max_length=100)
    evidence: list[VerificationEvidence] = Field(max_length=500)

    @model_validator(mode="after")
    def validate_claim_and_evidence_ids(self) -> "VerificationInput":
        claim_ids = [claim.claim_id for claim in self.claims]
        if len(claim_ids) != len(set(claim_ids)):
            raise ValueError("Claim IDs must be unique within a verification request.")

        evidence_ids = [item.evidence_id for item in self.evidence]
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("Evidence IDs must be unique within a verification request.")

        available_ids = set(evidence_ids)
        invalid_ids = {
            evidence_id
            for claim in self.claims
            for evidence_id in claim.evidence_ids
            if evidence_id not in available_ids
        }
        if invalid_ids:
            missing = ", ".join(sorted(invalid_ids))
            raise ValueError(f"Claims cite evidence IDs not in the ledger: {missing}.")
        if sum(len(item.content) for item in self.evidence) > 200_000:
            raise ValueError(
                "The total evidence content in a verification request must not "
                "exceed 200,000 characters."
            )
        return self


class VerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claims: list[VerificationClaim] = Field(min_length=1, max_length=100)
    additional_evidence_ids: list[str] = Field(default_factory=list, max_length=500)

    @field_validator("additional_evidence_ids")
    @classmethod
    def require_unique_additional_ids(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("Additional evidence IDs must be unique.")
        return value


class ClaimAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(min_length=1)
    status: VerificationStatus
    supporting_evidence_ids: list[str]
    contradicting_evidence_ids: list[str]
    explanation: str = Field(min_length=1, max_length=400)
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)

    @field_validator("supporting_evidence_ids", "contradicting_evidence_ids")
    @classmethod
    def require_unique_verification_evidence_ids(
        cls,
        value: list[str],
    ) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("Verification evidence IDs must be unique.")
        return value

    @model_validator(mode="after")
    def validate_verdict_evidence(self) -> "ClaimAssessment":
        supporting = set(self.supporting_evidence_ids)
        contradicting = set(self.contradicting_evidence_ids)
        if supporting & contradicting:
            raise ValueError(
                "Evidence cannot support and contradict the same claim in one report."
            )
        if self.status == "supported" and (not supporting or contradicting):
            raise ValueError(
                "A supported verdict requires supporting evidence and no "
                "contradicting evidence."
            )
        if self.status == "contradicted" and (not contradicting or supporting):
            raise ValueError(
                "A contradicted verdict requires contradicting evidence and no "
                "supporting evidence."
            )
        if (
            self.status == "partially_supported"
            and not supporting
            and not contradicting
        ):
            raise ValueError(
                "A partially supported verdict requires evidence for assessment."
            )
        if self.status in {"unverified", "insufficient_evidence"} and (
            supporting or contradicting
        ):
            raise ValueError(
                "Unverified or insufficient-evidence verdicts cannot list "
                "supporting or contradicting evidence."
            )
        return self


class VerificationAgentOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=280)
    assessments: list[ClaimAssessment] = Field(min_length=1, max_length=100)
    warnings: list[str]


class EvidenceSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str | None = Field(default=None, min_length=1)
    source_name: str = Field(min_length=1)
    source_type: str = Field(min_length=1)
    source_url: AnyHttpUrl | None = None
    publisher: str | None = None
    title: str | None = None
    document_date: date | None = None
    published_at: datetime | None = None
    retrieved_at: datetime | None = None
    content: str = Field(min_length=1, max_length=100_000)
    source_reliability: SourceReliability = "unknown"
    reliability_reason: str | None = None

    @field_validator("source_url")
    @classmethod
    def reject_credentials_in_source_url(
        cls,
        value: AnyHttpUrl | None,
    ) -> AnyHttpUrl | None:
        if value is not None and (value.username is not None or value.password is not None):
            raise ValueError("Source URLs must not contain embedded credentials.")
        return value


class EvidenceReliabilityMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    source_name: str
    source_url: AnyHttpUrl | None
    document_date: date | None
    retrieved_at: datetime
    source_reliability: SourceReliability
    reliability_reason: str | None
    source_availability: SourceAvailability
    prompt_injection_flags: list[str]


class ClaimVerification(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str
    claim_text: str
    claim_type: ClaimType
    evidence_ids: list[str]
    status: VerificationStatus
    supporting_evidence_ids: list[str]
    contradicting_evidence_ids: list[str]
    explanation: str
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)
    source_reliability: list[EvidenceReliabilityMetadata]


class VerificationReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    summary: str = Field(min_length=1)
    claims: list[ClaimVerification] = Field(min_length=1, max_length=100)
    suspicious_evidence_ids: list[str]
    warnings: list[str]
    model_metadata: LLMMetadata | None = None

    @field_validator("created_at")
    @classmethod
    def require_timezone_aware_created_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("created_at must include a timezone.")
        return value

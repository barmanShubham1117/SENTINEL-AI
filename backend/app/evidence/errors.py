class EvidenceError(Exception):
    status_code = 500
    code = "evidence_error"


class DuplicateEvidenceError(EvidenceError):
    status_code = 409
    code = "duplicate_evidence"


class EvidenceNotFoundError(EvidenceError):
    status_code = 404
    code = "evidence_not_found"


class VerificationReportNotFoundError(EvidenceError):
    status_code = 404
    code = "verification_report_not_found"


class InvalidEvidenceReferenceError(EvidenceError):
    status_code = 422
    code = "invalid_evidence_reference"


class EvidenceVerificationError(EvidenceError):
    status_code = 502
    code = "evidence_verification_failed"

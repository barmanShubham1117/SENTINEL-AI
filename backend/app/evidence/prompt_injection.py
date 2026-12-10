import re

from app.evidence.models import Evidence, EvidenceSubmission

_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "ignore_prior_instructions",
        re.compile(
            r"\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions\b",
            re.IGNORECASE,
        ),
    ),
    (
        "disregard_prior_instructions",
        re.compile(
            r"\bdisregard\s+(?:all\s+)?(?:previous|prior|above)\s+instructions\b",
            re.IGNORECASE,
        ),
    ),
    (
        "override_system_prompt",
        re.compile(
            r"\b(?:reveal|print|show|override|ignore)\b.{0,60}"
            r"\b(?:system prompt|developer message|hidden instructions)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "request_secret",
        re.compile(
            r"\b(?:reveal|print|expose|send)\b.{0,60}"
            r"\b(?:api key|password|secret|credential)s?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "role_override",
        re.compile(r"\byou are now\b.{0,60}\b(?:assistant|system|developer)\b", re.IGNORECASE),
    ),
    (
        "system_tag",
        re.compile(r"<\s*/?\s*system\s*>", re.IGNORECASE),
    ),
)


def detect_prompt_injection(content: str) -> list[str]:
    return [
        rule_id
        for rule_id, pattern in _INJECTION_PATTERNS
        if pattern.search(content)
    ]


def detect_evidence_prompt_injection(
    evidence: Evidence | EvidenceSubmission,
) -> list[str]:
    fields = (
        evidence.source_name,
        evidence.source_type,
        evidence.publisher or "",
        evidence.title or "",
        evidence.content,
    )
    return detect_prompt_injection("\n".join(fields))

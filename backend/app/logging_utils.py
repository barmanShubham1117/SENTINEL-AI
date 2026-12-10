import json
import logging
import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit, urlunsplit

_MAX_PAYLOAD_LOG_LENGTH = 20_000
_SECRET_FIELD = re.compile(
    r"(?:api[_-]?key|authorization|access[_-]?token|refresh[_-]?token|"
    r"password|secret|credential|cookie)",
    re.IGNORECASE,
)
_SECRET_VALUE_PATTERNS = (
    re.compile(r"(?i)\bBearer\s+\S+"),
    re.compile(r"(?i)\b(?:gsk_|sk-)[A-Za-z0-9_-]{16,}"),
    re.compile(r"(?i)\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(
        r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|"
        r"password|secret|authorization)\s*[:=]\s*['\"]?[^\s,;\"']+"
    ),
    re.compile(
        r"(?i)([?&](?:api[_-]?key|access[_-]?token|refresh[_-]?token|"
        r"token|secret|signature)=)[^&\s\"']+"
    ),
)


def log_api_payload(
    logger: logging.Logger,
    event: str,
    payload: Any,
) -> None:
    serialized = json.dumps(
        _redact(payload),
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    )
    if len(serialized) > _MAX_PAYLOAD_LOG_LENGTH:
        serialized = serialized[:_MAX_PAYLOAD_LOG_LENGTH] + "...[truncated]"
    logger.debug("%s payload=%s", event, serialized)


def _redact(value: Any, *, field_name: str | None = None) -> Any:
    if field_name and _SECRET_FIELD.search(field_name):
        return "[REDACTED]"
    if isinstance(value, Mapping):
        return {
            str(key): _redact(item, field_name=str(key))
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_redact(item) for item in value]
    if isinstance(value, str):
        if field_name and field_name.casefold() in {"url", "uri"}:
            value = _redact_url(value)
        for pattern in _SECRET_VALUE_PATTERNS:
            value = pattern.sub(
                lambda match: (
                    f"{match.group(1)}[REDACTED]"
                    if match.lastindex
                    else "[REDACTED]"
                ),
                value,
            )
        return value
    return value


def _redact_url(value: str) -> str:
    try:
        parsed = urlsplit(value)
    except ValueError:
        return "[REDACTED_URL]"
    if not parsed.scheme or not parsed.netloc:
        return value
    safe_netloc = parsed.netloc.rsplit("@", 1)[-1]
    return urlunsplit((parsed.scheme, safe_netloc, parsed.path, "", ""))

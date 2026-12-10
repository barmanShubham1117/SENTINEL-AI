import math
import re
from datetime import date, datetime, time, timezone
from typing import Any

from app.data.errors import InvalidTickerError

_TICKER_PATTERN = re.compile(r"^[A-Z0-9&.-]+$")


def normalize_ticker(ticker: str) -> str:
    requested = ticker.strip().upper()
    if requested == "^NSEI":
        return requested
    if requested.endswith(".BO"):
        raise InvalidTickerError("Only NSE tickers are supported; use the .NS suffix.")

    base = requested[:-3] if requested.endswith(".NS") else requested
    if (
        not base
        or len(base) > 25
        or not base[0].isalnum()
        or not base[-1].isalnum()
        or _TICKER_PATTERN.fullmatch(base) is None
    ):
        raise InvalidTickerError(
            "Ticker must be a valid NSE symbol, such as RELIANCE or RELIANCE.NS."
        )
    return f"{base}.NS"


def normalize_timestamp(value: Any) -> datetime | None:
    try:
        if isinstance(value, datetime):
            timestamp = value
        elif isinstance(value, date):
            timestamp = datetime.combine(value, time.min)
        else:
            timestamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        return timestamp.astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError):
        return None


def normalize_number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def normalize_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text or None

from collections.abc import Mapping, Sequence
from typing import Protocol


class MarketDataProvider(Protocol):
    source: str

    def fetch_company_info(self, symbol: str) -> Mapping[str, object]:
        """Return provider company metadata for a normalized symbol."""

    def fetch_history(
        self,
        symbol: str,
        *,
        period: str,
        interval: str,
    ) -> Sequence[Mapping[str, object]]:
        """Return raw timestamped OHLCV records for a normalized symbol."""

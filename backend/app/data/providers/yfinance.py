from collections.abc import Mapping, Sequence
from typing import Any

import yfinance as yf

from app.data.errors import MarketDataProviderError


class YFinanceProvider:
    source = "Yahoo Finance (yfinance)"

    def fetch_company_info(self, symbol: str) -> Mapping[str, object]:
        try:
            info = yf.Ticker(symbol).info
        except Exception as exc:
            raise MarketDataProviderError(
                f"Yahoo Finance could not retrieve company information for {symbol}."
            ) from exc

        if not isinstance(info, Mapping):
            return {}
        return info

    def fetch_history(
        self,
        symbol: str,
        *,
        period: str,
        interval: str,
    ) -> Sequence[Mapping[str, object]]:
        try:
            history = yf.Ticker(symbol).history(
                period=period,
                interval=interval,
                auto_adjust=False,
            )
            if history is None or history.empty:
                return []

            columns = {
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Volume": "volume",
            }
            required_columns = ("Open", "High", "Low", "Close")
            missing_columns = [
                column for column in required_columns if column not in history.columns
            ]
            if missing_columns:
                raise MarketDataProviderError(
                    "Yahoo Finance returned history without required columns: "
                    + ", ".join(missing_columns)
                )

            records: list[Mapping[str, object]] = []
            for timestamp, row in history.iterrows():
                record: dict[str, Any] = {"timestamp": timestamp}
                for column, field in columns.items():
                    if column in history.columns:
                        record[field] = row[column]
                records.append(record)
            return records
        except MarketDataProviderError:
            raise
        except Exception as exc:
            raise MarketDataProviderError(
                f"Yahoo Finance could not retrieve history for {symbol}."
            ) from exc

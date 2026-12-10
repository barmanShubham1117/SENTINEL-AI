from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from typing import Literal

from app.data.errors import (
    MarketDataNotFoundError,
    MarketDataProviderError,
    MarketDataValidationError,
)
from app.data.normalization import (
    normalize_number,
    normalize_text,
    normalize_timestamp,
    normalize_ticker,
)
from app.data.providers.base import MarketDataProvider
from app.data.schemas import (
    CompanyInfo,
    DataQuality,
    HistoryResponse,
    OHLCVBar,
    QuoteResponse,
)
from app.logging_config import get_logger

logger = get_logger(__name__)

HistoryPeriod = Literal[
    "1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "ytd", "max"
]
HistoryInterval = Literal[
    "1m", "2m", "5m", "15m", "30m", "60m", "90m", "1h", "1d", "5d", "1wk", "1mo", "3mo"
]


class MarketDataService:
    def __init__(self, provider: MarketDataProvider) -> None:
        self._provider = provider

    def get_quote(self, ticker: str) -> QuoteResponse:
        symbol = normalize_ticker(ticker)
        bars, history_quality = self._load_bars(
            symbol,
            period="5d",
            interval="1d",
        )
        try:
            info = self._provider.fetch_company_info(symbol)
        except MarketDataProviderError as exc:
            logger.warning(
                "Company metadata unavailable ticker=%s error_type=%s",
                symbol,
                type(exc).__name__,
            )
            info = {}
            company_warning = f"Company information is unavailable: {exc}"
        else:
            company_warning = None

        company = self._company_info(symbol, info)
        company_missing_fields = [
            f"company.{field}"
            for field in ("name", "exchange", "currency")
            if getattr(company, field) is None
        ]
        warnings = list(history_quality.warnings)
        if company_warning:
            warnings.append(company_warning)
        if company_missing_fields:
            warnings.append(
                "Company information is incomplete: "
                + ", ".join(company_missing_fields)
                + "."
            )

        latest = bars[-1]
        previous = bars[-2] if len(bars) > 1 else None
        change = latest.close - previous.close if previous else None
        change_percent = (
            (change / previous.close) * 100
            if previous is not None and change is not None
            else None
        )
        data_quality = DataQuality(
            missing_data=history_quality.missing_data or bool(company_missing_fields),
            missing_fields=sorted(
                set(history_quality.missing_fields + company_missing_fields)
            ),
            dropped_rows=history_quality.dropped_rows,
            warnings=warnings,
        )

        result = QuoteResponse(
            symbol=symbol,
            company=company,
            price=latest.close,
            change=change,
            change_percent=change_percent,
            source=self._provider.source,
            retrieved_at=datetime.now(timezone.utc),
            market_timestamp=latest.timestamp,
            data_quality=data_quality,
        )
        logger.info(
            "Loaded market quote ticker=%s source=%s warnings=%d",
            symbol,
            self._provider.source,
            len(data_quality.warnings),
        )
        return result

    def get_history(
        self,
        ticker: str,
        *,
        period: HistoryPeriod = "1y",
        interval: HistoryInterval = "1d",
    ) -> HistoryResponse:
        symbol = normalize_ticker(ticker)
        bars, data_quality = self._load_bars(
            symbol,
            period=period,
            interval=interval,
        )
        result = HistoryResponse(
            symbol=symbol,
            period=period,
            interval=interval,
            bars=bars,
            source=self._provider.source,
            retrieved_at=datetime.now(timezone.utc),
            market_timestamp=bars[-1].timestamp,
            data_quality=data_quality,
        )
        logger.info(
            "Loaded market history ticker=%s period=%s interval=%s bars=%d",
            symbol,
            period,
            interval,
            len(bars),
        )
        return result

    def _load_bars(
        self,
        symbol: str,
        *,
        period: str,
        interval: str,
    ) -> tuple[list[OHLCVBar], DataQuality]:
        try:
            records = self._provider.fetch_history(
                symbol,
                period=period,
                interval=interval,
            )
        except MarketDataProviderError as exc:
            logger.warning(
                "Market data provider failed ticker=%s error_type=%s",
                symbol,
                type(exc).__name__,
            )
            raise
        except Exception as exc:
            logger.error(
                "Unexpected market data failure ticker=%s error_type=%s",
                symbol,
                type(exc).__name__,
            )
            raise MarketDataProviderError(
                f"The configured market data provider failed for {symbol}."
            ) from exc

        if not records:
            raise MarketDataNotFoundError(
                f"No market data was returned for {symbol}. Check the NSE ticker "
                "or try again when the provider is available."
            )

        bars: list[OHLCVBar] = []
        missing_fields: set[str] = set()
        warnings: list[str] = []
        dropped_rows = 0
        seen_timestamps: set[datetime] = set()

        for record in records:
            timestamp = normalize_timestamp(record.get("timestamp"))
            if timestamp is None:
                missing_fields.add("timestamp")
                dropped_rows += 1
                continue
            if timestamp in seen_timestamps:
                dropped_rows += 1
                warnings.append("Duplicate market timestamps were omitted.")
                continue
            seen_timestamps.add(timestamp)

            normalized = {
                field: normalize_number(record.get(field))
                for field in ("open", "high", "low", "close")
            }
            missing_ohlc = [
                field for field, value in normalized.items() if value is None
            ]
            if missing_ohlc:
                missing_fields.update(missing_ohlc)
                dropped_rows += 1
                continue

            open_price = normalized["open"]
            high_price = normalized["high"]
            low_price = normalized["low"]
            close_price = normalized["close"]
            volume = normalize_number(record.get("volume"))
            if record.get("volume") is None or volume is None:
                missing_fields.add("volume")

            if (
                open_price is None
                or high_price is None
                or low_price is None
                or close_price is None
                or open_price <= 0
                or high_price <= 0
                or low_price <= 0
                or close_price <= 0
                or (volume is not None and volume < 0)
                or high_price < max(open_price, close_price, low_price)
                or low_price > min(open_price, close_price, high_price)
            ):
                dropped_rows += 1
                warnings.append("Rows with invalid OHLCV values were omitted.")
                continue

            bars.append(
                OHLCVBar(
                    timestamp=timestamp,
                    open=open_price,
                    high=high_price,
                    low=low_price,
                    close=close_price,
                    volume=volume,
                )
            )

        bars.sort(key=lambda bar: bar.timestamp)
        if not bars:
            raise MarketDataValidationError(
                f"The provider returned no valid OHLCV rows for {symbol}."
            )

        if missing_fields:
            warnings.append(
                "Some market data fields or rows were missing: "
                + ", ".join(sorted(missing_fields))
                + "."
            )
        if dropped_rows:
            warnings.append(f"{dropped_rows} invalid or incomplete row(s) were omitted.")

        data_quality = DataQuality(
            missing_data=bool(missing_fields or dropped_rows),
            missing_fields=sorted(missing_fields),
            dropped_rows=dropped_rows,
            warnings=list(dict.fromkeys(warnings)),
        )
        return bars, data_quality

    @staticmethod
    def _company_info(
        symbol: str,
        info: Mapping[str, object],
    ) -> CompanyInfo:
        return CompanyInfo(
            symbol=symbol,
            name=normalize_text(info.get("longName"))
            or normalize_text(info.get("shortName")),
            exchange=normalize_text(info.get("exchange")),
            currency=normalize_text(info.get("currency")),
            sector=normalize_text(info.get("sector")),
            industry=normalize_text(info.get("industry")),
            website=normalize_text(info.get("website")),
        )

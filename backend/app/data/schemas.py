from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DataQuality(BaseModel):
    missing_data: bool = False
    missing_fields: list[str] = Field(default_factory=list)
    dropped_rows: int = Field(default=0, ge=0)
    warnings: list[str] = Field(default_factory=list)


class CompanyInfo(BaseModel):
    symbol: str
    name: str | None = None
    exchange: str | None = None
    currency: str | None = None
    sector: str | None = None
    industry: str | None = None
    website: str | None = None


class OHLCVBar(BaseModel):
    model_config = ConfigDict(
        allow_inf_nan=False,
        revalidate_instances="always",
        validate_assignment=True,
    )

    timestamp: datetime
    open: float = Field(gt=0)
    high: float = Field(gt=0)
    low: float = Field(gt=0)
    close: float = Field(gt=0)
    volume: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_ohlc_relationships(self) -> "OHLCVBar":
        if self.high < max(self.open, self.close, self.low):
            raise ValueError("high must be at least as large as open, close, and low")
        if self.low > min(self.open, self.close, self.high):
            raise ValueError("low must be no larger than open, high, and close")
        return self


class QuoteResponse(BaseModel):
    symbol: str
    company: CompanyInfo
    price: float = Field(gt=0)
    change: float | None = None
    change_percent: float | None = None
    price_type: Literal["latest_available_close"] = "latest_available_close"
    source: str
    retrieved_at: datetime
    market_timestamp: datetime
    data_quality: DataQuality


class HistoryResponse(BaseModel):
    symbol: str
    period: str
    interval: str
    bars: list[OHLCVBar]
    source: str
    retrieved_at: datetime
    market_timestamp: datetime
    data_quality: DataQuality

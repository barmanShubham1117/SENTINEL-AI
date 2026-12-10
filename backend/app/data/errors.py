class MarketDataError(Exception):
    status_code = 502
    code = "market_data_error"


class InvalidTickerError(MarketDataError):
    status_code = 422
    code = "invalid_ticker"


class MarketDataNotFoundError(MarketDataError):
    status_code = 404
    code = "market_data_not_found"


class MarketDataProviderError(MarketDataError):
    status_code = 502
    code = "market_data_provider_error"


class MarketDataValidationError(MarketDataError):
    status_code = 502
    code = "invalid_provider_data"

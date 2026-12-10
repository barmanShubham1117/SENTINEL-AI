# Data sources and attribution

SENTINEL AI separates provider-returned data, deterministic calculations, and
user-supplied research material. Every report should retain source and
timestamp metadata where the API supplies it.

| Input | Current source | How it is used | Important qualification |
|---|---|---|---|
| Equity quote and OHLCV history | Yahoo Finance through the `yfinance` Python adapter | Latest available close, company profile fields, price history | Not a guaranteed live feed; coverage, freshness, and fields depend on the upstream service. |
| NIFTY 50 benchmark history | Yahoo Finance symbol `^NSEI` through the same adapter | Benchmark-relative quant calculations | If benchmark retrieval fails, dependent metrics are unavailable with a reason; the engine does not invent benchmark observations. |
| Quantitative metrics | Deterministic calculations over the fetched OHLCV observations | Returns, cumulative returns, moving averages, RSI, MACD, volatility, drawdown, beta, correlation, and Sharpe | Derived locally with documented observation and annualization assumptions; not a separate provider feed. |
| Event and document feed | User-supplied text, source name, optional URL, and date | Added to the evidence ledger and handled according to the selected scenario | The label and citation do not independently establish authenticity. Feed URLs are not automatically fetched as source documents. |
| LLM research/verification | Operator-selected backend provider and model | Structured agent analysis and claim/evidence assessment | Outputs are generated analysis, not a primary source. Provider and model metadata are recorded when available. |
| Paper portfolio | User-supplied positions, price marks, and portfolio history | Deterministic exposure, concentration, drawdown, and stress calculations | Marks and valuation history are not independently verified market data. |

## Attribution and freshness

Market responses identify the provider as `Yahoo Finance (yfinance)` and
include `retrieved_at` separately from `market_timestamp`. The quote's price
type is `latest_available_close`; do not present it as a live quote. Market
history is normalized to OHLCV bars and explicitly reports incomplete rows or
missing fields.

The project uses the open-source `yfinance` package to access Yahoo Finance
data. Review the upstream source's current terms, availability, and any
competition-specific data rules before public distribution. This project does
not claim an official Yahoo Finance partnership or endorsement.

## Research coverage boundary

There is no automated connector for company filings, financial statements,
news articles, RBI releases, inflation series, or other macroeconomic
documents. Research agents analyze the evidence packet provided by the
orchestrator, which currently consists of market/quant records and eligible
user-submitted feed material. For stronger factual coverage, add original
documents to the feed and independently verify them before relying on
conclusions.

Evidence source-availability checks are optional and limited to a bounded
HTTP `HEAD` check in the evidence workflow. A successful availability check
only indicates that a URL responded at that time; it does not authenticate
the publisher or validate the truth of a claim.


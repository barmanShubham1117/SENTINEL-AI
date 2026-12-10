# Known limitations

These are implementation boundaries, not claims that the system is safe or
complete for investment decisions.

## Data and coverage

- Market history and company profile fields come from Yahoo Finance through
  `yfinance`; provider coverage, delays, missing values, and outages are
  outside the application's control.
- Market prices are latest-available observations, not guaranteed live quotes.
- News, public filings, financial statements, and macroeconomic releases are
  not automatically retrieved. Agent analysis is constrained by supplied
  market evidence and user-entered feed content.
- A user-supplied URL is a citation, not proof of authenticity. Feed documents
  are not automatically downloaded.
- Portfolio prices and historic valuations are supplied by the user and are
  not verified market marks.

## Models, verification, and forecasts

- Research execution requires an operator-configured provider that supports
  this application's structured JSON Schema request format. Quotas, costs,
  safety behavior, and uptime depend on that provider.
- No live LLM-backed run was performed for this submission preparation.
  Orchestration tests use mocked responses; real model outputs can differ.
- Structured schema validation guarantees shape, not factual correctness.
- Verification results are model-assisted and cannot guarantee truth or source
  authenticity. Prompt-injection detection is heuristic and cannot guarantee
  detection of every hostile passage.
- Forecast probabilities are subjective and explicitly uncalibrated. They are
  not statistical confidence intervals, investment recommendations, or
  guarantees of returns.
- Historical indicators, correlations, and stress shocks do not predict
  future performance. Stress scenarios are user-specified hypothetical
  assumptions.

## Operations and product scope

- Research tasks run through FastAPI in-process background tasks, not a
  durable queue. A process restart during execution can interrupt work.
- Local research, evidence, and portfolio state is stored in separate SQLite
  files. Back up these files; ephemeral hosted filesystems can lose them.
- There is no authentication, user isolation, or multi-tenant access control.
  Do not expose a shared deployment publicly without adding appropriate
  controls.
- Hosted model or hosting services may incur costs; a local development setup
  can run without paid infrastructure, but provider and hosting free tiers can
  change.
- Paper portfolio is simulation and analysis only. There is no broker,
  exchange, account, or order-routing integration.
- SENTINEL AI does not provide personalized financial advice.


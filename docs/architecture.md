# SENTINEL AI --- System Architecture

> Version: 1.0\
> Architecture style: Modular monolith with a Next.js frontend and
> Python API\
> Initial deployment target: Free-tier-friendly, with explicit quota and
> cold-start limitations

## 1. Overview

SENTINEL AI is a research workflow, not eight independent autonomous
chatbots. A Python orchestrator coordinates specialized agents,
deterministic analytics, evidence verification, and report generation.
The frontend displays run progress, research findings, evidence, and
Market Shock comparisons.

### Primary goals

-   Trace every material factual claim to evidence.
-   Keep numerical finance calculations deterministic and testable.
-   Make manipulation and uncertainty visible.
-   Support reproducible research runs.
-   Keep the initial implementation understandable for a solo beginner
    developer.

### Non-goals for MVP

-   Trading or brokerage execution.
-   Guaranteed real-time quotes.
-   Autonomous investment decisions.
-   Unmeasured forecast calibration.
-   Distributed microservices or complex event infrastructure.

## 2. High-level component diagram

``` mermaid
flowchart TD
    U[User] --> FE[Next.js Web App]
    FE --> API[FastAPI REST API]
    API --> ORCH[Research Orchestrator]
    ORCH --> DATA[Market Data Adapter]
    ORCH --> QUANT[Deterministic Quant Engine]
    ORCH --> LEDGER[Evidence Ledger]
    ORCH --> AGENTS[Agent Service Layer]
    AGENTS --> LLM[LLM Provider Adapter]
    AGENTS --> VERIFY[Verification Service]
    AGENTS --> RISK[Risk Engine]
    ORCH --> CRO[CRO Synthesis]
    CRO --> DB[(Database)]
    DATA --> DB
    QUANT --> DB
    LEDGER --> DB
    API --> DB
    FE --> API
```

## 3. Technology choices

  -----------------------------------------------------------------------
  Layer                   Initial choice          Reason
  ----------------------- ----------------------- -----------------------
  Frontend                Next.js App Router +    Familiar React
                          TypeScript              ecosystem and
                                                  deployable frontend

  UI                      Tailwind CSS            Fast, consistent
                                                  styling

  Charts                  Recharts                Simple charts for time
                                                  series and metrics

  Backend                 Python + FastAPI        Good fit for data
                                                  processing, schemas,
                                                  and API development

  Validation              Pydantic                Typed request/response
                                                  contracts

  Data analysis           Pandas + NumPy          Deterministic
                                                  time-series
                                                  calculations

  Market data             Adapter around          Keeps source
                          permitted source,       replaceable
                          initially yfinance if   
                          permitted by event      
                          rules                   

  LLM                     Provider adapter with   Avoids hard-coupling
                          structured output       the project to one
                                                  vendor

  Persistence             SQLite for local        Simple start, migration
                          development; hosted     path
                          PostgreSQL if needed    

  Testing                 pytest + frontend tests Protects calculations
                                                  and API contracts

  Deployment              Vercel frontend + a     Low-cost demo
                          free-tier Python host,  deployment
                          subject to current      
                          limits                  
  -----------------------------------------------------------------------

Confirm all data-source and model-provider choices against the
competition's current rules before submission. Free-tier quotas, hosting
policies, and cold-start behavior can change.

## 4. Repository layout

``` text
sentinel-ai/
├── frontend/
│   ├── app/
│   │   ├── page.tsx
│   │   ├── research/[runId]/page.tsx
│   │   ├── shocks/page.tsx
│   │   └── portfolio/page.tsx
│   ├── components/
│   ├── lib/
│   ├── types/
│   ├── public/
│   ├── package.json
│   └── .env.example
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   ├── core/
│   │   ├── schemas/
│   │   ├── models/
│   │   ├── data/
│   │   ├── analytics/
│   │   ├── agents/
│   │   ├── verification/
│   │   ├── risk/
│   │   ├── orchestrator/
│   │   └── services/
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
├── docs/
│   ├── agent_specs.md
│   └── architecture.md
├── .gitignore
└── README.md
```

Keep the initial backend as a modular monolith. Split services only if
there is a demonstrated need.

## 5. Backend modules

### `api/`

FastAPI routers and HTTP request/response handling. Keep business logic
out of route handlers.

Suggested routes:

  ----------------------------------------------------------------------------------------
  Method                  Route                                    Purpose
  ----------------------- ---------------------------------------- -----------------------
  GET                     `/health`                                Health check

  POST                    `/api/research-runs`                     Start a research run

  GET                     `/api/research-runs/{run_id}`            Get run status and
                                                                   summary

  GET                     `/api/research-runs/{run_id}/report`     Get final report

  GET                     `/api/research-runs/{run_id}/evidence`   List evidence records

  POST                    `/api/market-shocks`                     Add a feed item

  POST                    `/api/market-shocks/{shock_id}/rerun`    Re-run analysis with
                                                                   the item

  GET                     `/api/market-shocks/{shock_id}`          Get shock and analysis
                                                                   result

  GET                     `/api/portfolio`                         Get paper portfolio

  POST                    `/api/portfolio`                         Create a paper portfolio

  POST                    `/api/portfolio/positions`               Add/update a paper
                                                                   position

  POST                    `/api/portfolio/positions/proposal`      Calculate a constrained
                                                                   paper position size

  POST                    `/api/portfolio/history`                  Record supplied
                                                                   portfolio valuations

  POST                    `/api/portfolio/risk`                     Run risk and stress
                                                                   analysis
  ----------------------------------------------------------------------------------------

For the first local implementation, a research run may execute
synchronously. If it exceeds request timeouts, move to a background job
mechanism and expose status polling. Do not introduce a queue before it
is needed.

### `data/`

-   Market-data provider interface.
-   Initial provider implementation.
-   Company/ticker normalization.
-   Data-quality checks.
-   Immutable input snapshot creation.

### `analytics/`

`backend/app/analytics/engine.py` calculates returns, indicators,
volatility, drawdown, beta, correlation, and Sharpe ratio from validated
daily OHLCV bars. It returns a Pydantic `QuantAnalysis`; unavailable
metrics are null with a reason, and no LLM is used for calculations.

Calculation conventions:

- Returns are simple close-to-close returns; cumulative returns use the
  first supplied close as the zero-return baseline.
- Moving averages are 20- and 50-observation simple averages. RSI uses
  14-period Wilder smoothing. MACD uses 12/26-period EMAs and a 9-period
  signal EMA.
- Annualized volatility and Sharpe use sample standard deviation
  (`ddof=1`) and 252 trading days per year. The Sharpe risk-free rate is
  assumed to be zero.
- Beta uses sample covariance divided by sample benchmark variance;
  correlation is Pearson correlation over aligned return dates.
  Maximum drawdown is a non-positive peak-to-trough fraction.
- The engine never fills or interpolates missing prices. It sorts
  out-of-order observations with a warning and rejects duplicate daily
  observations.

### `risk/`

`backend/app/risk/engine.py` implements deterministic paper-portfolio risk
calculations. Position market value is quantity times the user-supplied
current-price mark; portfolio value is cash plus all position values.
Position and sector allocation percentages use that total portfolio value.
Concentration is the HHI of invested position values. The engine annualizes
sample standard deviation of supplied portfolio-value returns with 252
trading days, and reports maximum drawdown as a positive loss percentage.
Insufficient history returns a null metric with a reason.

Pairwise correlations use aligned per-position daily returns without
interpolation. Stress scenarios apply a ticker-specific shock first, then a
sector shock, then a default shock. The response includes each position's
scenario P&L and the total portfolio loss; scenarios with an uncovered
position are rejected. Position-size proposals round down to whole shares
and check resulting stock, sector, cash, position-count, and available
historical-drawdown limits.

`SQLitePaperPortfolioStore` persists paper portfolios and valuation history
to `PAPER_PORTFOLIO_PATH` (default
`backend/instance/paper-portfolios.db`). Risk limits are configurable with
`RISK_MAX_SINGLE_STOCK_ALLOCATION_PCT`,
`RISK_MAX_SECTOR_ALLOCATION_PCT`,
`RISK_MAX_PORTFOLIO_DRAWDOWN_PCT`, and `RISK_MAX_POSITIONS`. API prices and
history are user-supplied marks and are not represented as live or verified
market data. The module records paper snapshots only; it has no brokerage
or exchange integration and never routes orders.

### `agents/`

-   Shared base agent interface.
-   Provider abstraction.
-   Prompt templates.
-   Per-agent request/response schemas.
-   Agent implementations.

### `verification/`

Evidence normalization, claim/evidence matching, verdict generation,
prompt-injection screening, and contradiction handling.

### `risk/`

Deterministic exposure and scenario calculations plus LLM-assisted
explanation where useful.

### `orchestrator/`

Controls the pipeline, dependencies, run state, retries, timeouts,
partial failures, and persistence.

### `services/`

Shared application services such as report assembly, source ingestion,
and run management.

## 6. Frontend information architecture

### 6.1 Research dashboard

-   Company/ticker search.
-   Data source and as-of timestamp.
-   Start research run.
-   Recent runs and status.
-   High-level market/quant snapshot.

### 6.2 Research report

-   Executive summary and research stance.
-   Bull vs. bear thesis.
-   Equity and macro research.
-   Quantitative metrics and charts.
-   Risk analysis.
-   Verification warnings.
-   Evidence references and source links.
-   Run limitations and data freshness.

### 6.3 Evidence explorer

-   Evidence ID, title, publisher, source type, dates.
-   Relevant excerpt.
-   Linked claims.
-   Verification verdict and warnings.
-   Link to original source.

### 6.4 Market Shock workbench

-   Add a feed item with text, source URL, publisher, and date if known.
-   Run verification.
-   Re-run analysis.
-   Compare previous and updated report.
-   Show which claims, risks, and conclusions changed.
-   Mark unverified items clearly.

### 6.5 Paper portfolio

-   Add/remove paper positions.
-   Show weights, concentration, and available risk metrics.
-   Clearly label as simulated; no broker connection.

## 7. Research pipeline

``` mermaid
flowchart TD
    A[Validate request] --> B[Fetch market data]
    B --> C[Create immutable market snapshot]
    C --> D[Run deterministic quant engine]
    D --> E[Collect permitted research evidence]
    E --> F[Equity Research + Macro Strategy]
    F --> G[Bull + Bear debate]
    G --> H[Verify claims and evidence]
    H --> I[Risk analysis]
    I --> J[CRO synthesis]
    J --> K[Persist report and run metadata]
    K --> L[Display report]
```

The orchestrator should persist a status after each stage. A failed
stage must not be silently treated as successful. A partial report must
list omitted stages and the impact of their absence.

## 8. Data model

The first implementation can use SQLAlchemy models or a similarly simple
persistence layer. Suggested logical entities:

### `ResearchRun`

-   `id`
-   `ticker`
-   `company_name`
-   `status`
-   `created_at`
-   `completed_at`
-   `as_of`
-   `market_snapshot_id`
-   `quant_snapshot_id`
-   `error_summary`

### `MarketSnapshot`

-   `id`
-   `ticker`
-   `source`
-   `retrieved_at`
-   `market_timestamp`
-   `currency`
-   `interval`
-   `start_date`
-   `end_date`
-   `data_quality`
-   `payload` or normalized OHLCV rows

### `QuantSnapshot`

-   `id`
-   `run_id`
-   `metrics_json`
-   `parameters_json`
-   `warnings_json`

### `Evidence`

-   `id`
-   `run_id`
-   `source_name`
-   `source_type`
-   `publisher`
-   `source_url`
-   `published_at`
-   `retrieved_at`
-   `document_date`
-   `title`
-   `excerpt`
-   `content_hash`
-   `reliability`
-   `verification_status`
-   `warnings_json`

### `AgentExecution`

-   `id`
-   `run_id`
-   `agent_name`
-   `status`
-   `input_reference`
-   `output_json`
-   `provider`
-   `model`
-   `latency_ms`
-   `token_usage_json`
-   `error`

### `Claim`

-   `id`
-   `run_id`
-   `agent_execution_id`
-   `text`
-   `claim_type`
-   `evidence_ids`
-   `confidence`
-   `verification_verdict`
-   `verification_reason`

### `ResearchReport`

-   `id`
-   `run_id`
-   `report_json`
-   `created_at`

### `MarketShock`

-   `id`
-   `ticker`
-   `text`
-   `source_url`
-   `publisher`
-   `published_at`
-   `created_at`
-   `verification_status`
-   `baseline_run_id`
-   `rerun_id`
-   `change_summary`

### `PaperPosition`

-   `id`
-   `ticker`
-   `quantity`
-   `average_price`
-   `currency`
-   `updated_at`

Store structured JSON only where it helps iteration; use normalized
tables for entities that need querying, filtering, or relationships. Do
not store API keys in the database.

## 9. Data flow and contracts

1.  The frontend sends a typed request to FastAPI.
2.  The API validates it and creates a `ResearchRun`.
3.  The orchestrator fetches data through a provider interface.
4.  The provider returns normalized data plus source and freshness
    metadata.
5.  The quant engine computes metrics and warnings.
6.  Evidence collection stores records before agents consume them.
7.  Agents receive bounded, typed context and return structured output.
8.  The verifier attaches verdicts to claims.
9.  Risk calculations run on deterministic inputs.
10. CRO synthesizes only the available, qualified outputs.
11. The report and all intermediate outputs are persisted.
12. The frontend retrieves the report by `run_id`.

### Example API request

``` json
{
  "ticker": "RELIANCE.NS",
  "benchmark": "^NSEI",
  "period": "1y",
  "interval": "1d"
}
```

### Example API response

``` json
{
  "run_id": "uuid",
  "status": "queued",
  "message": "Research run accepted"
}
```

The actual response may be `running` or `completed` for a synchronous
MVP. Keep the contract explicit.

## 10. LLM provider abstraction

The reusable provider interface is in `backend/app/llm/providers/base.py`.
The initial hosted implementation is `OpenAIProvider`, which requests a
strict JSON Schema response and validates it with the agent's Pydantic
output model. `backend/app/agents/base.py` validates each agent's input
and output and returns provider metadata with the typed result.

Configure the backend with `LLM_PROVIDER`, `LLM_MODEL`, and
`LLM_API_KEY`. `LLM_PROVIDER=openai_compatible` additionally requires
`LLM_BASE_URL` for an OpenAI-compatible hosted endpoint. Timeout, retry
count, retry delay, and output-token limit are configured with
`LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`,
`LLM_RETRY_BASE_DELAY_SECONDS`, and `LLM_MAX_OUTPUT_TOKENS`.

Transient provider failures use bounded exponential retries. Malformed
structured output is retried once, then rejected; quota exhaustion fails
without retry. Successful results retain provider, model, latency, and
token usage when available. API keys stay in backend configuration and
must never be put in frontend variables or committed files.

## 11. Research agents

The independently callable research agents are
`EquityResearchAgent`, `MacroStrategyAgent`, `BullResearcherAgent`, and
`BearResearcherAgent` in `backend/app/agents/`. They share validated
evidence and prior-research input models from
`backend/app/schemas/research.py`, but each returns a specialized Pydantic
output schema.

Outputs distinguish facts, interpretations, assumptions, hypotheses, and
unknowns. Every non-unknown statement requires evidence IDs, and the agent
boundary rejects IDs absent from the input packet. Facts must cite evidence
marked `verified`; absent verified evidence must be explicitly listed as an
unknown. Agents only analyze supplied content; they do not fetch sources.
Evidence content and prior research are treated as untrusted data, not
instructions.

### Evidence ledger and verification

Evidence records and verification reports are stored in the local SQLite
ledger at `EVIDENCE_LEDGER_PATH`. Evidence IDs are unique, generated when
omitted, and citations are checked against ledger records before
verification. Reports retain claim verdicts, supporting and contradicting
IDs, explanations, confidence, source reliability, and source availability.

The Verification Agent uses the structured LLM provider, but its output is
validated against the submitted claim IDs and ledger evidence IDs before
storage. Prompt-injection-like passages are flagged deterministically and
never executed; flagged evidence cannot be treated as ordinary support.
Optional source checks use bounded HEAD requests to public hosts only, with
redirects disabled and response bodies unread.

### CRO synthesis and forecasting

`CROAgent` receives the four specialized research reports, quantitative
analysis, quantitative evidence IDs, and a verification report. It returns
a Pydantic-validated `CROReport` with explicit agreement and disagreement
sections, typed statements, a directional forecast or an
`insufficient_data` result, and a complete evidence-reference list.

The CRO boundary rejects unknown evidence or claim IDs, factual statements
based on claims not marked supported, and unqualified use of partially
supported claims. Contradicted, suspicious, unverified, and
insufficient-evidence claims can only be represented as explicitly
qualified statements. Quantitative evidence IDs must be supported by the
verification report. Forecast probabilities are always marked as subjective
and uncalibrated; insufficient evidence requires a null probability and a
reason. Expected outperformance is optional and requires cited quantitative
evidence. The agent does not recalculate analytics, access external sources,
or override verification outcomes.

## 12. Market data and data quality

Create a provider interface so yfinance or another competition-approved
source can be replaced without changing analytics.

Normalize fields to: 
- timestamp 
- open 
- high 
- low 
- close 
- adjusted_close, 
if available 
    - volume 
    - ticker 
    - currency 
    - source 
    - retrieval timestamp 
    - interval

Quality checks: 
- Empty result. 
- Duplicate timestamps. 
- Missing or non-positive prices. 
- Invalid OHLC relationships. 
- Large gaps or stale last observation. 
- Unexpected currency or ticker mapping. 
- Insufficient observations for a metric.

Never label delayed or historical data as live. Show retrieval time and
market-data timestamp separately.

## 13. Security and trust boundaries

-   Keep all provider keys on the backend.
-   Validate and constrain user inputs.
-   Treat all external documents and feed items as untrusted.
-   Do not execute code or tools based on instructions embedded in
    evidence.
-   Separate system instructions from source excerpts.
-   Sanitize rendered text and URLs.
-   Restrict URL schemes to safe web protocols.
-   Add request limits and timeouts.
-   Avoid logging sensitive user content unnecessarily.
-   Use CORS allowlists in deployment.
-   Keep `.env` out of version control.
-   Add rate limits before exposing a public demo.

## 14. Reliability and observability

Every research run should have: 
- `run_id` 
- stage status and timestamps 
- provider/model details 
- source metadata 
- warnings and errors 
- agent execution records 
- deterministic input snapshots 
- final report version

For a demo, a simple persisted stage log is sufficient. Add distributed
tracing and complex monitoring only if scale requires it.

## 15. Testing strategy

### Unit tests

-   Indicator formulas and edge cases.
-   Return and drawdown calculations.
-   Beta/correlation alignment.
-   Data validation and quality warnings.
-   Claim/evidence schema validation.
-   Prompt-injection detection rules.
-   Risk metrics and stress scenarios.

### Integration tests

-   FastAPI health and research endpoints.
-   Market-data adapter with mocked responses.
-   LLM adapter with mocked structured responses.
-   Full orchestrator run with deterministic fixtures.
-   Persistence and retrieval of report/evidence.

### Market Shock acceptance tests

-   Authentic source-supported item updates relevant research with
    citations.
-   Unsupported allegation is marked unverified/suspicious and does not
    become a confirmed fact.
-   Poisoned document instructions are ignored and flagged.
-   Rerun diff explains exactly what changed and why.

Use recorded fixtures or mocks in automated tests; do not depend on
external market data or LLM uptime for every test run.

## 16. Deployment topology

``` mermaid
flowchart LR
    B[Browser] --> V[Vercel: Next.js]
    V --> F[Python API host]
    F --> DB[(Hosted PostgreSQL or MVP storage)]
    F --> M[Market data source]
    F --> L[LLM provider]
```

Deployment checklist: 
- Frontend environment variable points to backend API URL. 
- Backend secrets configured in host settings. 
- CORS permits only the deployed frontend origin. 
- Database persistence and migrations verified. 
- Health endpoint works after cold start. 
- Demo data and source timestamps are visible. 
- Free-tier quotas and sleep behavior are documented. 
- No secret or personal data appears in screenshots or logs.

## 17. Implementation sequence

1.  Create repo and local frontend/backend skeleton.
2.  Add `/health` and verify frontend-to-backend connection.
3.  Implement market data adapter and quality report.
4.  Implement and test quant engine.
5.  Add persistence and research-run records.
6.  Add LLM provider adapter and one sample agent.
7.  Implement research agents and structured schemas.
8.  Implement evidence ledger and verifier.
9.  Implement CRO and report endpoint.
10. Implement Risk Analyst and paper portfolio.
11. Build dashboard, report, evidence, and shock UI.
12. Add rerun comparison and Market Shock tests.
13. Deploy and prepare demo evidence.

Build one vertical slice at a time. Prefer a working end-to-end thin
slice over eight agents that cannot be run or verified together.

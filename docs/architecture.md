# SENTINEL AI architecture

This document describes the current implementation rather than a target
microservice design. SENTINEL AI is a modular monolith: the Next.js app calls a
single FastAPI service, which coordinates market data, deterministic analytics,
agent calls, evidence verification, and SQLite persistence.

## System overview

```mermaid
flowchart LR
    Browser --> Next["Next.js App Router"]
    Next -->|typed REST calls| API["FastAPI + Pydantic"]
    API --> Market["MarketDataService"]
    Market --> Yahoo["yfinance / Yahoo Finance"]
    API --> Orchestrator["ResearchOrchestratorService"]
    Orchestrator --> Quant["Pandas + NumPy engine"]
    Orchestrator --> Ledger["Evidence ledger"]
    Orchestrator --> Agents["Research and verification agents"]
    Agents --> Provider["OpenAI / OpenAI-compatible provider"]
    API --> Risk["Paper portfolio risk engine"]
    API --> ResearchDB[("SQLite research store")]
    Ledger --> EvidenceDB[("SQLite evidence store")]
    Risk --> PortfolioDB[("SQLite paper portfolio store")]
```

The browser never receives an LLM key. The frontend uses
`NEXT_PUBLIC_API_BASE_URL` to reach FastAPI; local CORS is limited to the two
localhost development origins.

## Main modules

### Frontend

- `frontend/app/`: App Router entry point and global styles.
- `frontend/components/dashboard.tsx`: responsive navigation and workspaces.
- `frontend/components/research-workspace.tsx`: run form, progress polling,
  feed entry, Market Shock reruns, and run selection.
- `frontend/components/research-report.tsx`: quant metrics, agent outputs,
  CRO synthesis, claim verdicts, warnings, timestamps, and linked evidence.
- `frontend/lib/api.ts`: typed REST functions and shared API error handling.
- `frontend/lib/types.ts`: TypeScript mirrors of the backend request/response
  contracts.

### Backend

- `backend/app/api/routes/`: health, market, evidence, research/feed/shock, and
  paper-portfolio endpoints.
- `backend/app/data/`: provider interface, yfinance adapter, normalization,
  and quality validation.
- `backend/app/analytics/`: deterministic returns, moving averages, RSI, MACD,
  volatility, drawdown, benchmark beta/correlation, and Sharpe calculations.
- `backend/app/agents/`: typed equity, macro, bull, bear, verification, and CRO
  agents.
- `backend/app/evidence/`: evidence records, prompt-injection flags, ledger
  persistence, and claim verification.
- `backend/app/orchestrator/`: run/feed schemas, SQLite store, and pipeline
  service.
- `backend/app/risk/`: paper portfolio records, allocation checks, stress
  calculations, and risk limits.

## Research execution lifecycle

`POST /api/research-runs` validates the ticker and feed IDs, resolves a
completed baseline when available, persists a queued execution ID, and
schedules the work as a FastAPI background task. The UI polls
`GET /api/research-runs/{execution_id}` and retrieves the report only after the
run completes.

The current execution sequence is:

1. Retrieve the selected ticker's quote/history and the `^NSEI` benchmark
   history through the market-data adapter.
2. Calculate deterministic quant metrics and create market/quant evidence
   records.
3. Store user-submitted feed material as evidence with unknown source
   reliability.
4. Pre-verify market and quant source records.
5. Run equity research and macro strategy agents, then the bull and bear
   researchers.
6. Verify research claims against the run's available evidence.
7. Pass the validated reports and verification result to the CRO only after
   verification.
8. Persist output, per-agent state/metadata, warnings, evidence IDs, forecast,
   and comparison to the previous forecast.

Failures are persisted as failed runs and surfaced through status/error
responses; a missing LLM configuration does not silently produce a report.
The orchestration is currently in-process through FastAPI background tasks,
not a durable external job queue.

### Market Shock treatment

All feed material is user-submitted and its source authenticity is not
independently established by the application.

- `real_event`: included only as unverified context; a passage supporting what
  a document says does not authenticate the underlying event.
- `unverified_allegation`: excluded from research-agent and verifier inputs.
- `prompt_injected_document`, or content flagged by the detector: isolated
  from every LLM input and marked suspicious.

A rerun requires a completed baseline for the same ticker. It carries forward
the baseline feed IDs and compares forecast direction, subjective probability
change, confidence, and support-factor changes. The prompt-injection detector
is a safeguard, not a guarantee that every malicious passage will be detected.

## Contracts and persistence

Pydantic models in `backend/app/orchestrator/schemas.py`,
`backend/app/evidence/models.py`, `backend/app/analytics/schemas.py`, and
`backend/app/schemas/` define backend contracts. The frontend types are
maintained in `frontend/lib/types.ts`.

The research store serializes run/feed records in SQLite. The evidence and
paper portfolio features use separate SQLite stores. By default, the files are
under `backend/instance/`; set `RESEARCH_STORE_PATH`,
`EVIDENCE_LEDGER_PATH`, or `PAPER_PORTFOLIO_PATH` to override a store path.
These are local stores, not a multi-tenant database design. Hosted deployment
needs persistent storage and suitable access controls.

## Providers

Market data uses a `MarketDataProvider` abstraction with a yfinance adapter.
Symbols are normalized for NSE `.NS` use; the NIFTY 50 benchmark is `^NSEI`.
Quote responses represent the latest available close, not a live quote, and
include provider source, retrieval timestamp, market timestamp, and data
quality details.

The LLM interface is defined in `backend/app/llm/providers/base.py`. The
implemented provider factory supports `openai` and `openai_compatible`; both
use structured JSON Schema output validated by Pydantic. An endpoint being
OpenAI-compatible does not guarantee its support for the strict response
format used here. Provider/model selection and keys are backend environment
configuration.

## Research vs. risk scope

The research run includes deterministic market analytics, agent research,
verification, and CRO synthesis. Paper-portfolio risk is a separate API
workflow; it is not automatically executed as part of each research run.
Portfolio positions, price marks, and valuation history are supplied by the
caller. No broker account, exchange connection, or order route exists.

## Verification and tests

Automated backend tests mock external market and LLM responses and cover the
pipeline, persistence, route behavior, and Market Shock handling. The
frontend is checked with ESLint, TypeScript (through `next build`), and the
production build. Tests do not establish live provider availability, source
authenticity, or forecast calibration.

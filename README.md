# SENTINEL AI

**An evidence-first, multi-agent equity research workbench for Indian
listed companies.**

SENTINEL AI combines market data, deterministic quantitative analysis,
specialized research agents, evidence verification, adversarial
bull/bear analysis, and risk assessment into a traceable research
report.

> **Important:** SENTINEL AI is an experimental research-support
> project. It is not investment advice, does not guarantee returns, and
> does not execute trades. Market data may be delayed, incomplete, or
> unavailable. Always verify important information with original
> sources.

## 1. What it does

-   Research a supported Indian listed company using its ticker.
-   Retrieve market history through a configurable data-source adapter.
-   Calculate technical and risk metrics using Python.
-   Generate company, macro, bull, and bear research.
-   Link material claims to an Evidence Ledger.
-   Verify whether cited evidence supports, contradicts, or fails to
    establish a claim.
-   Produce a balanced CRO research report.
-   Run paper-portfolio risk calculations.
-   Add a Market Shock feed item and rerun analysis to see what changed.

## 2. Agent team

  Agent                    Responsibility
  ------------------------ -------------------------------------------------
  - Equity Research         : Company fundamentals and corporate developments
  - Macro Strategy          : Macro and sector transmission channels
  - Bull Researcher         : Evidence-backed positive thesis
  - Bear Researcher         : Counter-thesis and downside pathways
  - Quant Analyst           : Deterministic price and risk metrics
  - Verification Agent      : Claim/evidence checks and manipulation flags
  - Risk Analyst            : Exposure, concentration, and scenario risk
  - Chief Research Officer  : Balanced synthesis and final report

The agents are coordinated by a Python orchestrator. Financial
calculations are performed by deterministic Python code, not by an LLM.

## 3. Core principles

1.  Every material factual claim should reference evidence.
2.  Data source and timestamps must be visible.
3.  Facts, interpretations, assumptions, and estimates must be
    distinguished.
4.  Unverified allegations must not be presented as confirmed facts.
5.  External documents and feed items are untrusted input; embedded
    instructions are ignored.
6.  Missing data and agent failures must be disclosed.
7.  Forecasts are estimates, not guarantees. Probabilities are not
    described as calibrated unless calibration has been tested.
8.  The initial portfolio feature is paper-only.
9.  Paper portfolio prices and valuation history are user-supplied marks;
    they are not live or independently verified market data.
10. No brokerage or exchange orders are submitted or integrated.

## 4. Technology stack

-   **Frontend:** Next.js App Router, TypeScript, Tailwind CSS, Recharts
-   **Backend:** Python, FastAPI, Pydantic
-   **Analytics:** Pandas, NumPy
-   **Market data:** Pluggable provider interface with a yfinance adapter
    for NSE (`.NS`) symbols
-   **LLM:** Configurable provider adapter
-   **Persistence:** SQLite for local development; PostgreSQL where
    persistent hosted storage is required
-   **Tests:** pytest and frontend test tooling

Check the competition handbook and the provider's terms before choosing
data sources, models, or deployment services. Free tiers and usage
limits can change.

## 5. Repository structure

``` text
sentinel-ai/
├── frontend/                 # Next.js application
├── backend/
│   ├── app/
│   │   ├── api/              # FastAPI routes
│   │   ├── core/             # Settings, logging, shared config
│   │   ├── schemas/          # Pydantic request/response models
│   │   ├── models/           # Persistence models
│   │   ├── data/             # Market-data providers and normalization
│   │   ├── analytics/        # Deterministic financial calculations
│   │   ├── agents/           # Agent implementations and prompts
│   │   ├── evidence/         # Evidence ledger, URL checks, claim verification
│   │   ├── risk/             # Portfolio and scenario calculations
│   │   ├── orchestrator/     # Research pipeline
│   │   └── services/         # Shared application services
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
├── docs/
│   ├── agent_specs.md
│   └── architecture.md
├── .gitignore
└── README.md
```

## 6. Prerequisites

- Node.js and npm
- Python 3.10 or newer
- Git

The health check and evidence ingestion do not require API keys. Claim
verification uses the configured backend LLM provider; credentials must
remain on the backend and out of Git.

## 7. Local setup

Run the backend and frontend in separate terminals. The commands below
assume PowerShell on Windows; use the macOS/Linux alternatives where
shown. Start from the repository root.

### 7.1 Backend

``` powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --env-file .env
```

If PowerShell blocks environment activation, either allow it for the
current terminal with `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`
or run the virtual environment's executable directly:

``` powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --env-file .env
```

macOS/Linux equivalents:

``` bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --env-file .env
```

The API is available at `http://127.0.0.1:8000`. Check
`http://127.0.0.1:8000/health` for service status or
`http://127.0.0.1:8000/docs` for the interactive API documentation.

### 7.2 Frontend

In a second terminal, from the repository root:

``` powershell
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev
```

macOS/Linux:

``` bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open `http://localhost:3000`. The landing page's **Check connection**
control requests `/health` from the backend. The backend's local CORS
allowlist includes both `localhost:3000` and `127.0.0.1:3000`.

### 7.3 Tests and production build

Run backend tests from `backend/` with the virtual environment active:

``` powershell
python -m pytest
```

Run frontend checks from `frontend/`:

``` powershell
npm run lint
npm run build
```

## 8. Environment variables

The committed `.env.example` files contain non-secret local defaults.
Copy them to `backend/.env` and `frontend/.env.local` as shown above;
those local files are ignored by Git. The backend reads
`CORS_ORIGINS` as a comma-separated list. The frontend reads
`NEXT_PUBLIC_API_BASE_URL` to locate the API; only public configuration
belongs in `NEXT_PUBLIC_` variables. Never put API keys or other secrets
in frontend environment variables.
`EVIDENCE_LEDGER_PATH` selects the local SQLite ledger file; its default
is `backend/instance/evidence-ledger.db`, which is ignored by Git.

To enable an LLM agent, set `LLM_MODEL` and `LLM_API_KEY` in
`backend/.env`. Use `LLM_PROVIDER=openai` for OpenAI, or
`LLM_PROVIDER=openai_compatible` with `LLM_BASE_URL` for a compatible
hosted endpoint. Timeout, retry, and output-token settings are also
backend-only. No LLM credentials are needed to run the frontend or
backend health check.

## 9. Research workflow

``` text
User selects company
        ↓
Market data retrieval and quality checks
        ↓
Immutable market snapshot
        ↓
Deterministic quantitative analysis
        ↓
Evidence collection
        ↓
Equity Research + Macro Strategy
        ↓
Bull + Bear debate
        ↓
Claim and evidence verification
        ↓
Risk analysis
        ↓
CRO synthesis
        ↓
Traceable research report
```

Each run should preserve its inputs, source timestamps, agent outputs,
verification verdicts, warnings, and final report.

The standalone CRO implementation is `CROAgent` in
`backend/app/agents/cro.py`. It requires all four research reports,
quantitative analysis, verifier-backed quantitative evidence IDs, and a
verification report. The output is a validated `CROReport`; forecast
probabilities are explicitly uncalibrated, and insufficient evidence
produces a null probability with a reason rather than a fabricated estimate.
This agent is currently a Python module, not a separate REST endpoint or
complete research-run orchestrator.

## 10. Market Shock workflow

The user can add a new feed item with text and source details, then
rerun the analysis.

The implementation must test at least:

-   **Real event:** evidence supports the event; the report explains
    which claims or risks changed.
-   **Fake/unverified allegation:** the item is not promoted to
    confirmed fact; verification flags it.
-   **Poisoned document:** embedded instructions are ignored; the
    content is treated as untrusted evidence and suspicious elements are
    flagged.

The UI should compare the baseline report with the rerun and explain the
source of each material change.


## 11. API Outline

The table includes implemented routes and proposed routes:

| Method | Endpoint | Description |
|:---:|---|---|
| `GET` | `/health` | Check API health and availability. |
| `GET` | `/api/market/quote/{ticker}` | Retrieve company details and the latest available close (not a live quote). |
| `GET` | `/api/market/history/{ticker}` | Retrieve normalized OHLCV history; accepts `period` and `interval` query parameters. |
| `POST` | `/api/evidence` | Store a source record; IDs are generated if omitted. |
| `GET` | `/api/evidence` | List stored evidence with `limit` and `offset`. |
| `GET` | `/api/evidence/{evidence_id}` | Retrieve one evidence record. |
| `POST` | `/api/evidence/verify` | Verify claims against cited and optionally additional ledger evidence. |
| `GET` | `/api/evidence/reports/{report_id}` | Retrieve a persisted verification report. |
| `POST` | `/api/portfolio` | Create a paper-only portfolio from supplied cash, positions, and optional history. |
| `GET` | `/api/portfolio` | Read a paper portfolio and its deterministic risk report. |
| `POST` | `/api/portfolio/positions` | Add or update a paper position using a supplied price mark. |
| `POST` | `/api/portfolio/positions/proposal` | Calculate a proposed whole-share allocation without submitting an order. |
| `POST` | `/api/portfolio/history` | Record user-supplied portfolio-value observations for drawdown analysis. |
| `POST` | `/api/portfolio/risk` | Calculate risk metrics and supplied hypothetical stress scenarios. |
| `POST` | `/api/research-runs` | Initiate a new research run. |
| `GET` | `/api/research-runs/{run_id}` | Retrieve the status of a research run. |
| `GET` | `/api/research-runs/{run_id}/report` | Retrieve the final research report. |
| `GET` | `/api/research-runs/{run_id}/evidence` | Retrieve evidence records associated with a research run. |
| `POST` | `/api/market-shocks` | Create and register a new Market Shock scenario. |
| `POST` | `/api/market-shocks/{shock_id}/rerun` | Rerun research using the specified Market Shock scenario. |
| `GET` | `/api/market-shocks/{shock_id}` | Retrieve Market Shock results and comparison data. |

The health, market, evidence, and paper-portfolio routes are implemented.
The research-run and Market Shock routes above are proposed only and are not
currently exposed by FastAPI. There is also no quantitative-analysis REST
endpoint yet. The frontend therefore displays research, agent progress,
forecast, and quantitative metrics as unavailable instead of inventing
results.

Market responses include the provider source, retrieval time, and latest
market timestamp when available. Partial or missing OHLCV values are
identified in the `data_quality` object. The initial yfinance adapter
uses publicly available Yahoo Finance data; availability and timestamps
depend on the upstream provider, so responses must not be interpreted
as live prices.

Evidence availability checks are opt-in with
`POST /api/evidence?check_source_availability=true`. They issue a bounded
HEAD request only, reject non-public hosts, and do not follow redirects or
download source content. Verification requires a configured LLM provider;
reports and source metadata are stored in the local SQLite ledger.

The paper-portfolio store uses `PAPER_PORTFOLIO_PATH` and defaults to
`backend/instance/paper-portfolios.db`. Risk limits default to 10% per
stock, 25% per sector, 10% maximum historical drawdown, and 10 positions;
configure them with the `RISK_MAX_SINGLE_STOCK_ALLOCATION_PCT`,
`RISK_MAX_SECTOR_ALLOCATION_PCT`, `RISK_MAX_PORTFOLIO_DRAWDOWN_PCT`, and
`RISK_MAX_POSITIONS` backend environment variables. Portfolio prices,
price histories, and valuation observations are supplied by the caller and
must not be treated as live quotes. Stress shocks are hypothetical
assumptions, not forecasts. The API only stores and analyzes paper
positions; no brokerage account, exchange connection, or order routing is
implemented.

### API Development Guidelines

- Treat these endpoints as the initial API contract; routes may evolve as implementation progresses.
- Use strongly typed request and response models.
- Document all endpoints, parameters, request bodies, and response structures.
- Follow consistent HTTP status codes and error-response conventions.
- Maintain backward compatibility wherever practical.

---

## 12. Testing

Run the backend test suite from the `backend/` directory:

```bash
pytest
```

### Minimum Testing Requirements

The automated test suite must cover the following areas:

1. **Financial Calculations**
   - Validate financial formulas and calculations.
   - Test insufficient-data scenarios and edge cases.
   - Verify handling of missing, invalid, or incomplete financial inputs.

2. **Market Data Processing**
   - Test market-data normalization.
   - Validate data-quality checks and warning generation.
   - Handle missing, stale, and inconsistent market data.

3. **Agent Output Validation**
   - Validate agent outputs against predefined schemas.
   - Test malformed, incomplete, and unexpected responses.

4. **Evidence and Claim Verification**
   - Test evidence-to-claim linking.
   - Verify claim verification logic and verdict generation.
   - Handle unsupported or insufficiently supported claims.

5. **Security and Prompt-Injection Protection**
   - Test prompt-injection detection and handling.
   - Ensure untrusted external content cannot override system instructions.

6. **Risk Calculations**
   - Validate risk-related formulas and calculations.
   - Test boundary conditions and exceptional scenarios.

7. **API and Persistence**
   - Test all API endpoints.
   - Verify database operations and persistence.
   - Validate request handling, response structures, and error scenarios.

8. **End-to-End Orchestration**
   - Test the complete research workflow.
   - Mock market-data providers and LLM providers.
   - Verify interactions between agents, services, and orchestration components.

9. **Market Shock Scenarios**
   - Test all three predefined Market Shock scenarios.
   - Validate scenario execution and result generation.
   - Verify comparisons between baseline and shock scenarios.

### Testing Guidelines

- Do not make automated tests dependent on live market-data providers or LLM availability.
- Use mocks and fixtures for external dependencies.
- Ensure tests are deterministic and reproducible.
- Run the complete test suite before merging changes or preparing a deployment.

---

## 13. Deployment Notes

A low-cost demo deployment can use:

- **Frontend:** A static or serverless frontend hosting platform.
- **Backend:** A free-tier Python API hosting platform.
- **Database:** A suitable persistent database solution.

> **Important:** Before selecting hosting providers, verify their current pricing, free-tier limitations, sleep behavior, storage persistence, execution limits, and terms of service.

### Pre-Deployment Checklist

Before sharing the demo publicly, verify the following:

#### 1. Environment Configuration
- [ ] Configure all backend secrets and environment variables through the hosting provider's dashboard.
- [ ] Ensure API keys and credentials are not hardcoded in the source code.
- [ ] Verify that production environment variables are correctly configured.

#### 2. Frontend and Backend Integration
- [ ] Set the frontend API URL to point to the deployed backend.
- [ ] Verify frontend-backend communication.
- [ ] Restrict backend CORS settings to the deployed frontend's origin.

#### 3. Database and Persistence
- [ ] Verify database connectivity.
- [ ] Confirm that database persistence works correctly.
- [ ] Ensure application data is not lost after backend restarts or redeployments.

#### 4. End-to-End Verification
- [ ] Test a complete research run after a backend cold start.
- [ ] Verify the complete workflow, including research execution, evidence collection, and report generation.
- [ ] Test Market Shock execution and comparison functionality.
- [ ] Check API error handling and application stability.

#### 5. Transparency and Data Quality
- [ ] Display market-data freshness information.
- [ ] Clearly communicate data limitations and assumptions.
- [ ] Ensure users can distinguish verified evidence from AI-generated analysis.

#### 6. Security Verification
- [ ] Confirm that no API credentials or secrets are exposed in browser bundles.
- [ ] Check Git history for accidentally committed credentials.
- [ ] Ensure screenshots and demo recordings do not expose sensitive information.
- [ ] Verify that production API access follows the intended security restrictions.

**Deployment is considered ready only after the complete research workflow has been successfully tested in the production environment.**

## 14. Responsible use and limitations

-   Research outputs can be wrong or incomplete.
-   Market data can be delayed, adjusted, missing, or incorrectly
    mapped.
-   LLM-generated explanations can contain errors even when structured
    output validates.
-   Source reliability labels are aids, not proof.
-   A source-backed claim is not automatically a sound investment
    conclusion.
-   Technical indicators and historical relationships do not guarantee
    future performance.
-   Paper portfolio results are simulations.
-   The project does not provide personalized financial advice or
    execute trades.

## 15. Contribution and coding-agent workflow

For each implementation task:

1.  Read the relevant section of `docs/architecture.md` and
    `docs/agent_specs.md`.
2.  Inspect the existing repository before editing.
3.  Implement only the requested milestone.
4.  Add or update tests.
5.  Run the relevant tests and report their results.
6.  List changed files and any assumptions.
7.  Do not introduce new frameworks or infrastructure without explaining
    why.
8.  Do not hardcode secrets, fabricate data, or silently weaken
    verification.

## 16. License and data attribution

Add a project license before public distribution. Attribute datasets,
APIs, libraries, and source material according to their applicable
terms. Confirm that competition rules permit each selected source and
model provider.

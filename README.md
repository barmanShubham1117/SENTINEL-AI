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
  Equity Research          Company fundamentals and corporate developments
  Macro Strategy           Macro and sector transmission channels
  Bull Researcher          Evidence-backed positive thesis
  Bear Researcher          Counter-thesis and downside pathways
  Quant Analyst            Deterministic price and risk metrics
  Verification Agent       Claim/evidence checks and manipulation flags
  Risk Analyst             Exposure, concentration, and scenario risk
  Chief Research Officer   Balanced synthesis and final report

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

## 4. Technology stack

-   **Frontend:** Next.js App Router, TypeScript, Tailwind CSS, Recharts
-   **Backend:** Python, FastAPI, Pydantic
-   **Analytics:** Pandas, NumPy
-   **Market data:** Adapter for a competition-approved source; yfinance
    may be used for the initial prototype if permitted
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
│   │   ├── verification/     # Evidence and claim verification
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

Install: - Node.js LTS and npm - Python 3.11 or a version supported by
the selected dependencies - Git - A code editor

You will also need an API key only if your chosen LLM provider requires
one. Keep it on the backend.

## 7. Local setup

The commands below assume a terminal opened at the repository root.

### 7.1 Clone the repository

``` bash
git clone https://github.com/barmanShubham1117/SENTINEL-AI.git
cd sentinel-ai
```

If you have not created a remote repository yet, create the local
project folder and initialize Git:

``` bash
mkdir sentinel-ai
cd sentinel-ai
git init
```

### 7.2 Backend setup

``` bash
cd backend
python -m venv .venv
```

Activate the environment:

**Windows PowerShell**

``` powershell
.venv\Scripts\Activate.ps1
```

**macOS / Linux**

``` bash
source .venv/bin/activate
```

Install dependencies after creating `requirements.txt`:

``` bash
pip install -r requirements.txt
```

Create a local environment file:

**Windows PowerShell**

``` powershell
Copy-Item .env.example .env
```

**macOS / Linux**

``` bash
cp .env.example .env
```

Start the API:

``` bash
uvicorn app.main:app --reload
```

Expected local address: `http://127.0.0.1:8000`

Open: - Health check: `http://127.0.0.1:8000/health` - Interactive API
docs: `http://127.0.0.1:8000/docs`

### 7.3 Frontend setup

Open a second terminal at the repository root:

``` bash
cd frontend
npm install
```

Create `.env.local` from `.env.example` and set the backend URL:

``` text
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
```

Start Next.js:

``` bash
npm run dev
```

Open `http://localhost:3000`.

> The setup commands become executable once the corresponding app
> skeleton and environment example files have been created in the
> implementation tasks.

## 8. Environment variables

Never commit `.env`, `.env.local`, API keys, or service credentials.

Example backend `.env.example`:

``` dotenv
APP_ENV=development
APP_NAME=SENTINEL AI
API_HOST=127.0.0.1
API_PORT=8000
DATABASE_URL=sqlite:///./sentinel.db

LLM_PROVIDER=
LLM_MODEL=
LLM_API_KEY=
LLM_BASE_URL=

MARKET_DATA_PROVIDER=yfinance
DEFAULT_BENCHMARK=^NSEI
CORS_ORIGINS=http://localhost:3000
```

Example frontend `.env.example`:

``` dotenv
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
```

Use only variables required by the selected provider. Do not expose
server-side API keys through `NEXT_PUBLIC_` variables.

## 9. First implementation milestones

Implement in small, verifiable increments:

1.  **Foundation:** repository, Next.js app, FastAPI app, `/health`,
    CORS, environment configuration.
2.  **Market data:** ticker lookup, OHLCV retrieval, normalized
    response, freshness and quality checks.
3.  **Quant engine:** returns, moving averages, RSI, MACD, volatility,
    drawdown, benchmark correlation/beta.
4.  **LLM adapter:** one provider, structured output validation, timeout
    and error handling.
5.  **Research agents:** Equity Research, Macro Strategy, Bull
    Researcher, Bear Researcher.
6.  **Evidence and verification:** evidence ledger, claim IDs,
    support/contradiction verdicts, prompt-injection safeguards.
7.  **CRO report:** synthesis, disagreement, limitations, source links,
    and run metadata.
8.  **Risk:** deterministic risk calculations and paper portfolio.
9.  **Frontend:** dashboard, research report, evidence explorer, Market
    Shock workbench.
10. **Integration and deployment:** full run, rerun diff, tests,
    documentation, screenshots, and demo.

See [`docs/agent_specs.md`](docs/agent_specs.md) and
[`docs/architecture.md`](docs/architecture.md) for detailed contracts
and implementation guidance.

## 10. Research workflow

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

## 11. Market Shock workflow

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

## 12. API outline

Initial API routes:

  Method   Endpoint                                 Description
  -------- ---------------------------------------- -----------------------------
  GET      `/health`                                API health
  POST     `/api/research-runs`                     Start research
  GET      `/api/research-runs/{run_id}`            Run status
  GET      `/api/research-runs/{run_id}/report`     Final report
  GET      `/api/research-runs/{run_id}/evidence`   Evidence records
  POST     `/api/market-shocks`                     Add Market Shock item
  POST     `/api/market-shocks/{shock_id}/rerun`    Rerun with shock
  GET      `/api/market-shocks/{shock_id}`          Shock result and comparison

The API may evolve as implementation proceeds. Keep request and response
models typed and documented.

## 13. Testing

Run backend tests from `backend/`:

``` bash
pytest
```

At minimum, test: - Financial formulas and insufficient-data edge
cases. - Market-data normalization and quality warnings. - Agent output
schema validation. - Evidence/claim linking and verification verdicts. -
Prompt-injection handling. - Risk calculations. - API endpoints and
persistence. - Full orchestration with mocked market-data and LLM
providers. - All three Market Shock scenarios.

Do not make the automated test suite depend on live market-data or LLM
provider availability.

## 14. Deployment notes

A low-cost demo can use a static/serverless frontend host and a
free-tier Python API host. Verify current pricing, sleep behavior,
storage persistence, execution limits, and terms before deployment.

Before sharing the demo: - Configure backend secrets in the host
dashboard. - Set frontend API URL to the deployed backend. - Restrict
backend CORS to the deployed frontend. - Verify database persistence. -
Test a complete research run after a cold start. - Display data
freshness and limitations. - Confirm no credentials are exposed in
browser bundles, Git history, or screenshots.

## 15. Responsible use and limitations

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

## 16. Contribution and coding-agent workflow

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

## 17. License and data attribution

Add a project license before public distribution. Attribute datasets,
APIs, libraries, and source material according to their applicable
terms. Confirm that competition rules permit each selected source and
model provider.

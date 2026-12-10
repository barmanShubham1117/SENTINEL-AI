# SENTINEL AI

SENTINEL AI is an evidence-first research workbench for Indian equities. It
combines provider-sourced market history, deterministic quantitative analysis,
structured research agents, claim verification, and paper-only risk tools.

> **Research support only.** This project is not investment advice, does not
> guarantee returns, and has no brokerage or exchange order integration.
> Market data may be delayed, incomplete, or unavailable.

## Current capabilities

- Next.js dashboard for market lookup, research runs, the event/document feed,
  evidence, verification, risk, and paper portfolios.
- FastAPI endpoints for Yahoo Finance market data, evidence, research
  orchestration, Market Shock reruns, and paper-portfolio risk.
- A persisted run ID and stage/agent statuses, linked evidence, verification
  report, CRO forecast, and comparison with the prior completed forecast.
- Three feed treatments: user-submitted event context, excluded unverified
  allegations, and isolated prompt-injection documents.
- Deterministic Pandas/NumPy analytics; LLMs do not calculate the financial
  metrics.
- Mocked integration tests. A live LLM-backed run requires a configured
  provider, credentials/quota where applicable, and an available market-data
  provider.

The current research agents receive provider market records and user-supplied
feed material. The application does **not** automatically collect company
filings, news, or macroeconomic documents. See
[data sources](docs/data-sources.md) and
[known limitations](docs/known-limitations.md).

## Repository layout

```text
backend/
  app/
    api/routes/       FastAPI endpoints
    data/             Provider interface, yfinance adapter, normalization
    analytics/        Deterministic quantitative engine
    agents/           Structured research, verification, and CRO agents
    evidence/         Evidence ledger and claim verification
    orchestrator/     Run, feed, and Market Shock workflow
    risk/             Paper portfolio and deterministic risk engine
  tests/
frontend/
  app/                Next.js App Router application
  components/         Dashboard and workspace components
  lib/                Typed API clients, contracts, and formatting
docs/                 Architecture, sources, disclosures, and demo guide
```

## Requirements

- Node.js and npm
- Python 3.10+
- Git

The frontend and backend run independently in separate terminals. The health,
market, feed, and paper-risk APIs do not require LLM credentials. Research
execution and claim verification use Groq when configured and fall back to the
local Ollama model if the Groq request fails.

## Run locally (Windows PowerShell)

Run each application in its own terminal from the repository root.

### 1. Backend

```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env  # first setup only; keep your local .env private
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --env-file .env
```

The API is at `http://127.0.0.1:8000`. Check
`http://127.0.0.1:8000/health` or browse `http://127.0.0.1:8000/docs`.
Backend logs are written to the console and `backend/logs/SENTINEL-AI.log`;
the file rotates daily and retains 14 rotated files. Request logs omit query
strings and request bodies. External/LLM payloads are logged to the file only,
redacted for common credential fields, and truncated at 20,000 characters.
Payload logs can contain prompts, evidence, and model output; restrict access
to the log directory accordingly.

The example configures Groq as the primary provider and Ollama as the fallback.
Set `LLM_API_KEY` to your Groq API key. The backend and non-LLM endpoints still
start without it; research then uses the local Ollama model directly.

### 2. Frontend

In another terminal:

```powershell
cd frontend
npm ci
Copy-Item .env.example .env.local  # first setup only
npm run dev
```

Open `http://localhost:3000`. The frontend defaults to the local API at
`http://127.0.0.1:8000`; change `NEXT_PUBLIC_API_BASE_URL` in
`frontend/.env.local` only if the backend is elsewhere. The backend's local
CORS allowlist includes `localhost:3000` and `127.0.0.1:3000`.

### macOS/Linux equivalents

Backend, from the repository root:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env  # first setup only
python -m uvicorn app.main:app --reload --env-file .env
```

Frontend, in a second terminal:

```bash
cd frontend
npm ci
cp .env.example .env.local  # first setup only
npm run dev
```

## LLM configuration

Set these in `backend/.env`, never in the frontend:

- `LLM_PROVIDER=groq`, `LLM_BASE_URL=https://api.groq.com/openai/v1`,
  `LLM_MODEL`, and `LLM_API_KEY` for the primary Groq endpoint.
- `LLM_OLLAMA_MODEL=qwen4:latest`, `LLM_OLLAMA_URL`, and
  `LLM_OLLAMA_TIMEOUT_SECONDS` for the local fallback.
  `LLM_OLLAMA_CONTEXT_LENGTH` sets Ollama's context window (default `8192`);
  increase it only if the local model has enough memory. Ollama must be running;
  its native chat endpoint receives the structured JSON schema.
- `LLM_PROVIDER=openai` or `LLM_PROVIDER=openai_compatible` remain available
  for the other supported OpenAI provider configurations.
- `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`,
  `LLM_RETRY_BASE_DELAY_SECONDS`, and `LLM_MAX_OUTPUT_TOKENS` for bounded
  request behavior. A failed Groq request, including an invalid structured
  response, is logged before the backend attempts Ollama.

The model defaults are shown in `backend/.env.example` and can be overridden
in the operator's environment. No API credentials are committed. See
[AI disclosure](docs/ai-disclosure.md).

## Tests and production build

Backend (from `backend/`):

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Frontend (from `frontend/`):

```powershell
npm run lint
npm run build
```

The backend tests mock market and LLM responses; they do not require live
provider access. No live LLM-backed research run is claimed as part of the
automated test results.

## API outline

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Service health |
| `GET` | `/api/market/quote/{ticker}` | Company details and latest available close |
| `GET` | `/api/market/history/{ticker}` | Normalized OHLCV history |
| `POST`, `GET` | `/api/evidence` | Add/list evidence |
| `GET` | `/api/evidence/{evidence_id}` | Retrieve an evidence record |
| `POST` | `/api/evidence/verify` | Verify claims against evidence |
| `GET` | `/api/evidence/reports/{report_id}` | Retrieve a saved verification report |
| `POST`, `GET` | `/api/research-runs` | Create/list persisted research runs |
| `GET` | `/api/research-runs/{execution_id}` | Poll run status and agent stages |
| `GET` | `/api/research-runs/{execution_id}/report` | Retrieve completed CRO and quant report |
| `GET` | `/api/research-runs/{execution_id}/evidence` | Retrieve evidence linked to a run |
| `POST`, `GET` | `/api/feed` | Add/list event and document feed items |
| `GET` | `/api/market-shocks/{feed_item_id}` | Retrieve a feed item and its latest run |
| `POST` | `/api/market-shocks/{feed_item_id}/rerun` | Rerun from a completed baseline |
| `GET`, `POST` | `/api/portfolio` | Read/create a paper portfolio |
| `POST` | `/api/portfolio/positions` | Add/update a paper position |
| `POST` | `/api/portfolio/positions/proposal` | Calculate a constrained paper allocation |
| `POST` | `/api/portfolio/history` | Record user-supplied portfolio valuations |
| `POST` | `/api/portfolio/risk` | Analyze risk and hypothetical scenarios |

Quantitative analysis is included in a completed research report; it has no
standalone REST endpoint. The Market Shock feed also has collection endpoints
under `/api/market-shocks`.

## Persistence and deployment notes

Local development uses SQLite files under `backend/instance/` by default:
`research-runs.db`, `evidence-ledger.db`, and `paper-portfolios.db`. The
`RESEARCH_STORE_PATH`, `EVIDENCE_LEDGER_PATH`, and `PAPER_PORTFOLIO_PATH`
environment variables can override the corresponding paths. Use persistent
storage when hosting; ephemeral serverless filesystems are not suitable for
these local SQLite stores.

The application can be run locally without paid infrastructure. Hosted model
providers and hosting services may have costs, quotas, cold starts, and
retention policies; verify their current terms before a public demo.

## Submission materials

- [Architecture](docs/architecture.md)
- [Data sources and attribution](docs/data-sources.md)
- [AI tools and model disclosure](docs/ai-disclosure.md)
- [Known limitations](docs/known-limitations.md)
- [Judge demo script](docs/demo-script.md)
- [UI screenshots and capture notes](docs/screenshots/README.md)

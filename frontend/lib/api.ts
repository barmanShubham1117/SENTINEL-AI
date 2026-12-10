import type {
  Evidence,
  EvidenceSubmission,
  FeedItem,
  FeedItemSubmission,
  HealthResponse,
  HistoryResponse,
  MarketShockDetails,
  PortfolioCreateRequest,
  PortfolioHistoryUpdateRequest,
  PortfolioRiskReport,
  PortfolioView,
  PositionSizeProposal,
  PositionUpsertRequest,
  QuoteResponse,
  RiskAnalysisRequest,
  ResearchReportResponse,
  ResearchRunRequest,
  ResearchRunSummary,
  VerificationReport,
  VerificationRequest,
} from "@/lib/types";

const apiBaseUrl =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/+$/, "") ||
  "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${apiBaseUrl}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });

  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    if (!response.ok) {
      throw new ApiError(
        `Backend returned HTTP ${response.status}.`,
        response.status,
      );
    }
    throw new Error("Backend returned a response that was not valid JSON.");
  }

  if (!response.ok) {
    const body =
      typeof payload === "object" && payload !== null
        ? (payload as Record<string, unknown>)
        : {};
    const message =
      typeof body.detail === "string"
        ? body.detail
        : `Backend returned HTTP ${response.status}.`;
    const code = typeof body.code === "string" ? body.code : undefined;
    throw new ApiError(message, response.status, code);
  }

  return payload as T;
}

export function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/health");
}

export function getQuote(ticker: string): Promise<QuoteResponse> {
  return request<QuoteResponse>(
    `/api/market/quote/${encodeURIComponent(ticker)}`,
  );
}

export function getHistory(
  ticker: string,
  period = "1y",
): Promise<HistoryResponse> {
  const query = new URLSearchParams({ period, interval: "1d" });
  return request<HistoryResponse>(
    `/api/market/history/${encodeURIComponent(ticker)}?${query.toString()}`,
  );
}

export function listEvidence(
  limit = 100,
  offset = 0,
): Promise<Evidence[]> {
  const query = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return request<Evidence[]>(`/api/evidence?${query.toString()}`);
}

export function submitEvidence(
  evidence: EvidenceSubmission,
  checkSourceAvailability = false,
): Promise<Evidence> {
  const query = new URLSearchParams();
  if (checkSourceAvailability) {
    query.set("check_source_availability", "true");
  }
  const suffix = query.size ? `?${query.toString()}` : "";
  return request<Evidence>(`/api/evidence${suffix}`, {
    method: "POST",
    body: JSON.stringify(evidence),
  });
}

export function verifyClaims(
  verification: VerificationRequest,
): Promise<VerificationReport> {
  return request<VerificationReport>("/api/evidence/verify", {
    method: "POST",
    body: JSON.stringify(verification),
  });
}

export function listFeedItems(limit = 50, offset = 0): Promise<FeedItem[]> {
  const query = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return request<FeedItem[]>(`/api/feed?${query.toString()}`);
}

export function submitFeedItem(item: FeedItemSubmission): Promise<FeedItem> {
  return request<FeedItem>("/api/feed", {
    method: "POST",
    body: JSON.stringify(item),
  });
}

export function listResearchRuns(
  limit = 20,
  ticker?: string,
): Promise<ResearchRunSummary[]> {
  const query = new URLSearchParams({ limit: String(limit) });
  if (ticker) {
    query.set("ticker", ticker);
  }
  return request<ResearchRunSummary[]>(`/api/research-runs?${query.toString()}`);
}

export function startResearchRun(
  run: ResearchRunRequest,
): Promise<ResearchRunSummary> {
  return request<ResearchRunSummary>("/api/research-runs", {
    method: "POST",
    body: JSON.stringify(run),
  });
}

export function getResearchRun(
  executionId: string,
): Promise<ResearchRunSummary> {
  return request<ResearchRunSummary>(
    `/api/research-runs/${encodeURIComponent(executionId)}`,
  );
}

export function getResearchReport(
  executionId: string,
): Promise<ResearchReportResponse> {
  return request<ResearchReportResponse>(
    `/api/research-runs/${encodeURIComponent(executionId)}/report`,
  );
}

export function getResearchEvidence(executionId: string): Promise<Evidence[]> {
  return request<Evidence[]>(
    `/api/research-runs/${encodeURIComponent(executionId)}/evidence`,
  );
}

export function rerunAfterMarketShock(
  feedItemId: string,
  baselineRunId: string,
): Promise<ResearchRunSummary> {
  return request<ResearchRunSummary>(
    `/api/market-shocks/${encodeURIComponent(feedItemId)}/rerun`,
    {
      method: "POST",
      body: JSON.stringify({ baseline_run_id: baselineRunId }),
    },
  );
}

export function getMarketShock(feedItemId: string): Promise<MarketShockDetails> {
  return request<MarketShockDetails>(
    `/api/market-shocks/${encodeURIComponent(feedItemId)}`,
  );
}

export function getPortfolio(
  portfolioId = "default",
): Promise<PortfolioView> {
  const query = new URLSearchParams({ portfolio_id: portfolioId });
  return request<PortfolioView>(`/api/portfolio?${query.toString()}`);
}

export function createPortfolio(
  portfolio: PortfolioCreateRequest,
): Promise<PortfolioView> {
  return request<PortfolioView>("/api/portfolio", {
    method: "POST",
    body: JSON.stringify(portfolio),
  });
}

export function updatePaperPosition(
  position: PositionUpsertRequest,
): Promise<PortfolioView> {
  return request<PortfolioView>("/api/portfolio/positions", {
    method: "POST",
    body: JSON.stringify(position),
  });
}

export function recordPortfolioHistory(
  requestBody: PortfolioHistoryUpdateRequest,
): Promise<PortfolioView> {
  return request<PortfolioView>("/api/portfolio/history", {
    method: "POST",
    body: JSON.stringify(requestBody),
  });
}

export function proposePositionSize(
  requestBody: {
    portfolio_id: string;
    ticker: string;
    sector: string;
    price: number;
    requested_allocation_pct: number;
  },
): Promise<PositionSizeProposal> {
  return request<PositionSizeProposal>(
    "/api/portfolio/positions/proposal",
    {
      method: "POST",
      body: JSON.stringify(requestBody),
    },
  );
}

export function analyzePortfolio(
  requestBody: RiskAnalysisRequest,
): Promise<PortfolioRiskReport> {
  return request<PortfolioRiskReport>("/api/portfolio/risk", {
    method: "POST",
    body: JSON.stringify(requestBody),
  });
}

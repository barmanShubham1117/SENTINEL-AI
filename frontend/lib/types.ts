export type HealthResponse = {
  status: "ok";
  service: string;
};

export type DataQuality = {
  missing_data: boolean;
  missing_fields: string[];
  dropped_rows: number;
  warnings: string[];
};

export type CompanyInfo = {
  symbol: string;
  name: string | null;
  exchange: string | null;
  currency: string | null;
  sector: string | null;
  industry: string | null;
  website: string | null;
};

export type QuoteResponse = {
  symbol: string;
  company: CompanyInfo;
  price: number;
  change: number | null;
  change_percent: number | null;
  price_type: "latest_available_close";
  source: string;
  retrieved_at: string;
  market_timestamp: string;
  data_quality: DataQuality;
};

export type OHLCVBar = {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number | null;
};

export type HistoryResponse = {
  symbol: string;
  period: string;
  interval: string;
  bars: OHLCVBar[];
  source: string;
  retrieved_at: string;
  market_timestamp: string;
  data_quality: DataQuality;
};

export type Evidence = {
  evidence_id: string;
  source_name: string;
  source_type: string;
  source_url: string | null;
  publisher: string | null;
  title: string | null;
  document_date: string | null;
  published_at: string | null;
  retrieved_at: string;
  content: string;
  source_reliability: "high" | "medium" | "low" | "unknown";
  reliability_reason: string | null;
  verification_status: "pending" | "verified" | "flagged";
  prompt_injection_flags: string[];
  source_availability: {
    status:
      | "not_checked"
      | "available"
      | "unavailable"
      | "blocked"
      | "unknown";
    checked_at: string | null;
    http_status: number | null;
    reason_code: string | null;
  };
};

export type EvidenceSubmission = {
  source_name: string;
  source_type: string;
  source_url?: string;
  content: string;
  publisher?: string;
  title?: string;
  document_date?: string;
};

export type VerificationStatus =
  | "supported"
  | "partially_supported"
  | "contradicted"
  | "unverified"
  | "suspicious"
  | "insufficient_evidence";

export type VerificationRequest = {
  claims: {
    claim_id: string;
    text: string;
    claim_type:
      | "fact"
      | "interpretation"
      | "assumption"
      | "hypothesis"
      | "estimate"
      | "opinion";
    evidence_ids: string[];
  }[];
  additional_evidence_ids?: string[];
};

export type VerificationReport = {
  report_id: string;
  created_at: string;
  summary: string;
  claims: {
    claim_id: string;
    claim_text: string;
    claim_type: string;
    evidence_ids: string[];
    status: VerificationStatus;
    supporting_evidence_ids: string[];
    contradicting_evidence_ids: string[];
    explanation: string;
    confidence: number;
    source_reliability: {
      evidence_id: string;
      source_name: string;
      source_url: string | null;
      document_date: string | null;
      retrieved_at: string;
      source_reliability: "high" | "medium" | "low" | "unknown";
      reliability_reason: string | null;
      source_availability: Evidence["source_availability"];
      prompt_injection_flags: string[];
    }[];
  }[];
  suspicious_evidence_ids: string[];
  warnings: string[];
};

export type RiskMetric = {
  value: number | null;
  reason: string | null;
};

export type PortfolioHistoryPoint = {
  timestamp: string;
  value: number;
  drawdown_pct: number;
};

export type PaperPosition = {
  ticker: string;
  sector: string;
  quantity: number;
  average_cost: number;
  current_price: number;
  price_history: { timestamp: string; close: number }[];
};

export type PaperPortfolio = {
  portfolio_id: string;
  currency: string;
  paper_trading_only: true;
  cash_balance: number;
  positions: PaperPosition[];
  history: { timestamp: string; value: number }[];
  created_at: string;
  updated_at: string;
};

export type PositionExposure = {
  ticker: string;
  sector: string;
  quantity: number;
  current_price: number;
  market_value: number;
  allocation_pct: number;
  cost_basis: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
};

export type PortfolioRiskReport = {
  portfolio_id: string;
  currency: string;
  paper_trading_only: true;
  as_of: string;
  portfolio_value: number;
  invested_market_value: number;
  cash_balance: number;
  position_exposures: PositionExposure[];
  sector_exposures: {
    sector: string;
    market_value: number;
    allocation_pct: number;
    position_count: number;
  }[];
  concentration: {
    hhi: number | null;
    effective_position_count: number | null;
    reason: string | null;
  };
  annualized_volatility_pct: RiskMetric;
  maximum_drawdown_pct: RiskMetric;
  historical_values: PortfolioHistoryPoint[];
  correlation_risk: {
    average_absolute_correlation: number | null;
    maximum_absolute_correlation: number | null;
    pairs: {
      ticker_a: string;
      ticker_b: string;
      correlation: number;
    }[];
    reason: string | null;
  };
  stress_scenarios: {
    name: string;
    description: string;
    position_impacts: {
      ticker: string;
      shock_pct: number;
      pnl: number;
      value_after: number;
    }[];
    portfolio_pnl: number;
    loss_amount: number;
    loss_pct: number;
    portfolio_value_after: number;
  }[];
  risk_limits: {
    max_single_stock_allocation_pct: number;
    max_sector_allocation_pct: number;
    max_portfolio_drawdown_pct: number;
    max_positions: number;
  };
  limit_violations: {
    code: string;
    message: string;
    actual_pct: number | null;
    limit_pct: number | null;
  }[];
  warnings: string[];
};

export type PortfolioView = {
  portfolio: PaperPortfolio;
  risk: PortfolioRiskReport;
};

export type PortfolioCreateRequest = {
  portfolio_id: string;
  currency: string;
  cash_balance: number;
};

export type PortfolioHistoryUpdateRequest = {
  portfolio_id: string;
  observations: { timestamp: string; value: number }[];
};

export type PositionUpsertRequest = {
  portfolio_id: string;
  ticker: string;
  sector: string;
  quantity: number;
  current_price: number;
};

export type PositionSizeProposal = {
  ticker: string;
  sector: string;
  requested_allocation_pct: number;
  price: number;
  shares_to_add: number;
  notional_value: number;
  resulting_position_allocation_pct: number;
  resulting_sector_allocation_pct: number;
  remaining_cash: number;
};

export type StressScenario = {
  name: string;
  description: string;
  ticker_shocks_pct?: Record<string, number>;
  sector_shocks_pct?: Record<string, number>;
  default_shock_pct?: number;
};

export type RiskAnalysisRequest = {
  portfolio_id: string;
  scenarios: StressScenario[];
};

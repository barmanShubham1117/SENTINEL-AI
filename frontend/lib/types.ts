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
  model_metadata: LLMMetadata | null;
};

export type LLMMetadata = {
  provider: string;
  model: string;
  latency_ms: number;
  token_usage: {
    input_tokens: number | null;
    output_tokens: number | null;
    total_tokens: number | null;
  } | null;
};

export type SeriesPoint = {
  timestamp: string;
  value: number;
};

export type SeriesMetric = {
  values: SeriesPoint[] | null;
  reason: string | null;
};

export type ScalarMetric = {
  value: number | null;
  reason: string | null;
};

export type MacdMetric = {
  values: {
    timestamp: string;
    macd: number;
    signal: number;
    histogram: number;
  }[] | null;
  reason: string | null;
};

export type QuantAnalysis = {
  symbol: string;
  benchmark_symbol: string | null;
  calculation_period: {
    start: string;
    end: string;
    observations: number;
    benchmark_observations: number;
  };
  annualization_assumptions: {
    trading_days_per_year: number;
    risk_free_rate: number;
  };
  indicator_assumptions: {
    return_method: string;
    moving_average_windows: [number, number];
    rsi_period: number;
    macd_fast_period: number;
    macd_slow_period: number;
    macd_signal_period: number;
  };
  daily_returns: SeriesMetric;
  cumulative_returns: SeriesMetric;
  moving_average_20: SeriesMetric;
  moving_average_50: SeriesMetric;
  rsi: SeriesMetric;
  macd: MacdMetric;
  annualized_volatility: ScalarMetric;
  maximum_drawdown: ScalarMetric;
  beta: ScalarMetric;
  correlation: ScalarMetric;
  sharpe_ratio: ScalarMetric;
  warnings: string[];
};

export type ResearchStatementKind =
  | "fact"
  | "interpretation"
  | "assumption"
  | "hypothesis"
  | "unknown";

export type ResearchStatement = {
  kind: ResearchStatementKind;
  text: string;
  evidence_ids: string[];
};

export type ResearchOutputBase = {
  summary: ResearchStatement;
  unknowns: string[];
  warnings: string[];
};

export type EquityResearchOutput = ResearchOutputBase & {
  fundamentals: ResearchStatement[];
  revenue_profit_trends: ResearchStatement[];
  financial_ratios: ResearchStatement[];
  public_filings: ResearchStatement[];
  company_news: ResearchStatement[];
};

export type MacroStrategyOutput = ResearchOutputBase & {
  rbi_monetary_policy: ResearchStatement[];
  inflation: ResearchStatement[];
  interest_rates: ResearchStatement[];
  economic_developments: ResearchStatement[];
  sector_implications: ResearchStatement[];
};

export type BullResearchOutput = ResearchOutputBase & {
  supporting_arguments: ResearchStatement[];
  catalysts: ResearchStatement[];
  assumptions: ResearchStatement[];
  invalidation_signals: ResearchStatement[];
};

export type BearResearchOutput = ResearchOutputBase & {
  financial_weaknesses: ResearchStatement[];
  competitive_threats: ResearchStatement[];
  valuation_concerns: ResearchStatement[];
  macroeconomic_vulnerabilities: ResearchStatement[];
  downside_scenarios: ResearchStatement[];
  counter_evidence: ResearchStatement[];
};

export type CROStatement = {
  kind:
    | "fact"
    | "interpretation"
    | "hypothesis"
    | "qualified_unverified"
    | "unknown";
  text: string;
  evidence_ids: string[];
  verification_claim_ids: string[];
  qualification: string;
};

export type CROForecast = {
  ticker: string;
  forecast_horizon: string;
  expected_direction: "up" | "flat" | "down" | "insufficient_data";
  probability: number | null;
  probability_basis: "subjective_uncalibrated_model_estimate";
  probability_unavailable_reason: string;
  benchmark: string;
  expected_outperformance_pct: number | null;
  outperformance_unavailable_reason: string;
  confidence_label: "low" | "medium" | "high";
  uncertainty: string;
  rationale: CROStatement;
  supporting_factors: CROStatement[];
  counterarguments: CROStatement[];
  invalidation_conditions: CROStatement[];
};

export type CROReport = {
  ticker: string;
  research_stance: "positive" | "balanced" | "cautious" | "insufficient_data";
  summary: CROStatement;
  agreement_status: "identified" | "none" | "insufficient_input";
  agreements: {
    topic: string;
    agents: string[];
    statement: CROStatement;
  }[];
  disagreement_status: "identified" | "none" | "insufficient_input";
  disagreements: {
    topic: string;
    bull_position: CROStatement;
    bear_position: CROStatement;
    synthesis: CROStatement;
  }[];
  strongest_supporting_factors: CROStatement[];
  strongest_opposing_factors: CROStatement[];
  qualified_claims: CROStatement[];
  forecast: CROForecast;
  unknowns: string[];
  limitations: string[];
  risk_disclosures: string[];
  probability_calibrated: false;
  returns_guaranteed: false;
  evidence_references: string[];
};

export type FeedScenario =
  | "real_event"
  | "unverified_allegation"
  | "prompt_injected_document";

export type FeedItem = {
  feed_item_id: string;
  scenario: FeedScenario;
  ticker: string | null;
  source_name: string;
  source_url: string | null;
  title: string;
  document_date: string | null;
  content: string;
  created_at: string;
  prompt_injection_flags: string[];
};

export type FeedItemSubmission = {
  scenario: FeedScenario;
  ticker?: string;
  source_name: string;
  source_url?: string;
  title: string;
  document_date?: string;
  content: string;
};

export type AgentName =
  | "equity_research"
  | "macro_strategy"
  | "bull_researcher"
  | "bear_researcher"
  | "verification"
  | "cro";

export type AgentRunState = {
  status: "not_started" | "running" | "completed" | "failed";
  metadata: LLMMetadata | null;
  error_code: string | null;
};

export type ResearchRunStatus = "queued" | "running" | "completed" | "failed";
export type ResearchRunStage =
  | "queued"
  | "loading_market_data"
  | "preverifying_sources"
  | "running_equity_and_macro"
  | "running_bull_and_bear"
  | "verifying_claims"
  | "synthesizing_report"
  | "completed"
  | "failed";

export type ResearchRunSummary = {
  execution_id: string;
  ticker: string;
  benchmark_symbol: string;
  status: ResearchRunStatus;
  stage: ResearchRunStage;
  progress_percent: number;
  agent_states: Record<AgentName, AgentRunState>;
  created_at: string;
  updated_at: string;
  forecast_direction: string | null;
  forecast_probability: number | null;
  error_message: string | null;
};

export type FeedDisposition = {
  feed_item_id: string;
  evidence_id: string;
  scenario: FeedScenario;
  disposition:
    | "included_as_unverified_context"
    | "excluded_unverified_allegation"
    | "isolated_prompt_injection";
  explanation: string;
};

export type ForecastComparison = {
  previous_run_id: string;
  previous_direction: string;
  current_direction: string;
  previous_probability: number | null;
  current_probability: number | null;
  probability_change_percentage_points: number | null;
  direction_changed: boolean;
  confidence_changed: boolean;
  explanation: string[];
};

export type ResearchRunRequest = {
  ticker: string;
  benchmark_symbol?: string;
  forecast_horizon?: string;
  history_period?: "6mo" | "1y" | "2y" | "5y";
  feed_item_ids?: string[];
  baseline_run_id?: string;
};

export type ResearchReportResponse = {
  execution_id: string;
  ticker: string;
  created_at: string;
  market_quote: QuoteResponse;
  quantitative_analysis: QuantAnalysis;
  equity_research: EquityResearchOutput;
  macro_strategy: MacroStrategyOutput;
  bull_research: BullResearchOutput;
  bear_research: BearResearchOutput;
  report: CROReport;
  verification_report: VerificationReport;
  previous_forecast: CROForecast | null;
  forecast_comparison: ForecastComparison | null;
  evidence_ids: string[];
};

export type MarketShockDetails = {
  feed_item: FeedItem;
  latest_run: ResearchRunSummary | null;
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

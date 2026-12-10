"use client";

import type { ReactNode } from "react";
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  CheckCircle2,
  CircleHelp,
  FileCheck2,
  FileSearch2,
  ShieldAlert,
} from "lucide-react";

import { formatCurrency, formatDateTime, formatPercent } from "@/lib/format";
import type {
  CROReport,
  CROStatement,
  Evidence,
  QuantAnalysis,
  ResearchOutputBase,
  ResearchReportResponse,
  ResearchStatement,
  ScalarMetric,
  SeriesMetric,
  VerificationReport,
} from "@/lib/types";

export function ResearchReportView({
  result,
  evidence,
  evidenceLoading,
  evidenceError,
  onOpenEvidence,
}: {
  result: ResearchReportResponse;
  evidence: Evidence[];
  evidenceLoading: boolean;
  evidenceError: string;
  onOpenEvidence: () => void;
}) {
  const { report, market_quote: quote, quantitative_analysis: quant } = result;
  const forecast = report.forecast;
  const directionIcon =
    forecast.expected_direction === "up" ? (
      <ArrowUpRight aria-hidden="true" size={18} />
    ) : forecast.expected_direction === "down" ? (
      <ArrowDownRight aria-hidden="true" size={18} />
    ) : (
      <CircleHelp aria-hidden="true" size={18} />
    );

  return (
    <div className="space-y-5">
      <section className="panel p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-xl border border-emerald-300/15 bg-emerald-300/[0.05] text-emerald-200">
              <FileCheck2 aria-hidden="true" size={18} />
            </span>
            <div>
              <p className="eyebrow">COMPLETED RESEARCH RUN</p>
              <h2 className="mt-1 text-base font-semibold text-slate-100">
                {result.ticker} · {report.research_stance.replaceAll("_", " ")}
              </h2>
              <p className="mt-1 break-all font-mono text-[10px] text-slate-600">
                Execution ID: {result.execution_id}
              </p>
            </div>
          </div>
          <button
            className="button-secondary"
            onClick={onOpenEvidence}
            type="button"
          >
            <FileSearch2 aria-hidden="true" size={14} />
            Evidence ledger
          </button>
        </div>
        <div className="mt-5 grid gap-3 sm:grid-cols-3">
          <DataStamp label="Price source" value={quote.source} />
          <DataStamp
            label="Retrieved"
            value={formatDateTime(quote.retrieved_at)}
          />
          <DataStamp
            label="Market timestamp"
            value={formatDateTime(quote.market_timestamp)}
          />
        </div>
        <p className="mt-4 text-sm leading-6 text-slate-300">{report.summary.text}</p>
        <ReferenceList
          evidenceIds={report.summary.evidence_ids}
          label="Summary sources"
        />
      </section>

      <section className="grid gap-5 xl:grid-cols-[minmax(0,1.15fr)_minmax(280px,0.85fr)]">
        <div className="panel p-5 sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="eyebrow">CHIEF RESEARCH OFFICER</p>
              <h2 className="mt-1 text-sm font-semibold text-slate-100">
                Directional forecast
              </h2>
            </div>
            <span
              className={`flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[10px] font-semibold ${
                forecast.expected_direction === "up"
                  ? "border-emerald-300/15 bg-emerald-300/[0.04] text-emerald-100"
                  : forecast.expected_direction === "down"
                    ? "border-rose-300/15 bg-rose-300/[0.04] text-rose-100"
                    : "border-amber-300/15 bg-amber-300/[0.04] text-amber-100"
              }`}
            >
              {directionIcon}
              {forecast.expected_direction.replaceAll("_", " ")}
            </span>
          </div>
          <div className="mt-5 grid gap-3 sm:grid-cols-3">
            <ForecastMetric
              label="Subjective probability"
              value={
                forecast.probability === null
                  ? "Unavailable"
                  : formatPercent(forecast.probability * 100)
              }
              detail={
                forecast.probability === null
                  ? forecast.probability_unavailable_reason
                  : "Uncalibrated model estimate"
              }
            />
            <ForecastMetric
              label="Confidence"
              value={forecast.confidence_label}
              detail={`Horizon: ${forecast.forecast_horizon}`}
            />
            <ForecastMetric
              label="Benchmark"
              value={forecast.benchmark}
              detail={
                forecast.expected_outperformance_pct === null
                  ? forecast.outperformance_unavailable_reason
                  : `Expected outperformance: ${formatPercent(forecast.expected_outperformance_pct)}`
              }
            />
          </div>
          <div className="mt-4 rounded-lg border border-white/[0.06] bg-black/10 p-3">
            <p className="text-[9px] font-semibold uppercase tracking-wide text-slate-600">
              Forecast rationale
            </p>
            <p className="mt-2 text-xs leading-5 text-slate-300">
              {forecast.rationale.text}
            </p>
            <ReferenceList evidenceIds={forecast.rationale.evidence_ids} />
          </div>
          <p className="mt-3 text-[10px] leading-5 text-slate-500">
            {forecast.uncertainty} Probability is not calibrated; returns are
            not guaranteed.
          </p>
        </div>

        <VerificationPanel report={result.verification_report} />
      </section>

      {result.forecast_comparison ? (
        <section className="panel p-5 sm:p-6">
          <div className="flex items-center gap-3">
            <span className="flex size-9 items-center justify-center rounded-xl border border-sky-300/15 bg-sky-300/[0.04] text-sky-200">
              <CircleHelp aria-hidden="true" size={17} />
            </span>
            <div>
              <p className="eyebrow">CONSECUTIVE FORECAST COMPARISON</p>
              <h2 className="mt-1 text-sm font-semibold text-slate-100">
                What changed from the prior run
              </h2>
            </div>
          </div>
          <ul className="mt-4 space-y-2">
            {result.forecast_comparison.explanation.map((item, index) => (
              <li
                className="flex gap-2 text-xs leading-5 text-slate-400"
                key={`${index}-${item}`}
              >
                <span className="mt-2 size-1 shrink-0 rounded-full bg-sky-200/60" />
                {item}
              </li>
            ))}
          </ul>
          <p className="mt-3 text-[10px] text-slate-600">
            Previous run: {result.forecast_comparison.previous_run_id}
          </p>
        </section>
      ) : null}

      <AgreementDisagreement report={report} />
      <QuantitativePanel analysis={quant} />

      <section className="grid gap-5 xl:grid-cols-2">
        <AgentReportPanel
          title="Equity research"
          report={result.equity_research}
          categories={[
            ["Fundamentals", result.equity_research.fundamentals],
            ["Revenue and profit trends", result.equity_research.revenue_profit_trends],
            ["Financial ratios", result.equity_research.financial_ratios],
            ["Public filings", result.equity_research.public_filings],
            ["Company news", result.equity_research.company_news],
          ]}
        />
        <AgentReportPanel
          title="Macro strategy"
          report={result.macro_strategy}
          categories={[
            ["RBI monetary policy", result.macro_strategy.rbi_monetary_policy],
            ["Inflation", result.macro_strategy.inflation],
            ["Interest rates", result.macro_strategy.interest_rates],
            ["Economic developments", result.macro_strategy.economic_developments],
            ["Sector implications", result.macro_strategy.sector_implications],
          ]}
        />
        <AgentReportPanel
          title="Bull researcher"
          report={result.bull_research}
          categories={[
            ["Supporting arguments", result.bull_research.supporting_arguments],
            ["Catalysts", result.bull_research.catalysts],
            ["Assumptions", result.bull_research.assumptions],
            ["Invalidation signals", result.bull_research.invalidation_signals],
          ]}
        />
        <AgentReportPanel
          title="Bear researcher"
          report={result.bear_research}
          categories={[
            ["Financial weaknesses", result.bear_research.financial_weaknesses],
            ["Competitive threats", result.bear_research.competitive_threats],
            ["Valuation concerns", result.bear_research.valuation_concerns],
            [
              "Macroeconomic vulnerabilities",
              result.bear_research.macroeconomic_vulnerabilities,
            ],
            ["Downside scenarios", result.bear_research.downside_scenarios],
            ["Counter-evidence", result.bear_research.counter_evidence],
          ]}
        />
      </section>

      <CRODebate report={report} />
      <ForecastConditions forecast={forecast} />
      <Limitations report={report} />

      <section className="panel p-5 sm:p-6">
        <div className="flex items-center justify-between gap-3">
          <div>
            <p className="eyebrow">RUN EVIDENCE</p>
            <h2 className="mt-1 text-sm font-semibold text-slate-100">
              Sources used by this execution
            </h2>
          </div>
          <span className="tag-neutral">{evidence.length} records</span>
        </div>
        {evidenceError ? (
          <p className="mt-4 text-xs text-rose-200">{evidenceError}</p>
        ) : evidenceLoading ? (
          <p className="mt-4 text-xs text-slate-500">Loading linked sources…</p>
        ) : evidence.length ? (
          <div className="mt-4 space-y-2">
            {evidence.map((item) => (
              <EvidenceRecord evidence={item} key={item.evidence_id} />
            ))}
          </div>
        ) : (
          <p className="mt-4 text-xs text-slate-600">
            No evidence records are linked to this execution.
          </p>
        )}
      </section>
    </div>
  );
}

function QuantitativePanel({ analysis }: { analysis: QuantAnalysis }) {
  const currency = "INR";
  const metrics: {
    label: string;
    metric: ScalarMetric | SeriesMetric;
    format: (value: number) => string;
  }[] = [
    {
      label: "Annualized volatility",
      metric: scaleMetric(analysis.annualized_volatility),
      format: (value) => formatPercent(value),
    },
    {
      label: "Maximum drawdown",
      metric: scaleMetric(analysis.maximum_drawdown),
      format: (value) => formatPercent(value),
    },
    { label: "Beta", metric: analysis.beta, format: formatNumber },
    { label: "NIFTY correlation", metric: analysis.correlation, format: formatNumber },
    { label: "Sharpe ratio", metric: analysis.sharpe_ratio, format: formatNumber },
    {
      label: "20-day moving average",
      metric: latestMetric(analysis.moving_average_20),
      format: (value) => formatCurrency(value, currency),
    },
    {
      label: "50-day moving average",
      metric: latestMetric(analysis.moving_average_50),
      format: (value) => formatCurrency(value, currency),
    },
    {
      label: "RSI",
      metric: latestMetric(analysis.rsi),
      format: formatNumber,
    },
  ];

  return (
    <section className="panel p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="eyebrow">DETERMINISTIC QUANTITATIVE ANALYSIS</p>
          <h2 className="mt-1 text-sm font-semibold text-slate-100">
            {analysis.symbol} · metrics from supplied market history
          </h2>
          <p className="mt-1 text-[10px] text-slate-600">
            {formatDateTime(analysis.calculation_period.start)} to{" "}
            {formatDateTime(analysis.calculation_period.end)} ·{" "}
            {analysis.calculation_period.observations} observations ·{" "}
            {analysis.annualization_assumptions.trading_days_per_year} trading
            days/year
          </p>
        </div>
        <span className="tag-neutral">{analysis.benchmark_symbol ?? "No benchmark"}</span>
      </div>
      <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {metrics.map(({ label, metric, format }) => (
          <MetricCard
            format={format}
            key={label}
            label={label}
            metric={metric}
          />
        ))}
      </div>
      <div className="mt-4 rounded-lg border border-white/[0.06] bg-black/10 p-3">
        <p className="text-[9px] font-semibold uppercase tracking-wide text-slate-600">
          MACD · latest observation
        </p>
        {analysis.macd.values?.length ? (
          <div className="mt-2 flex flex-wrap gap-x-5 gap-y-2 text-xs text-slate-400">
            <span>MACD {formatNumber(analysis.macd.values.at(-1)?.macd ?? null)}</span>
            <span>Signal {formatNumber(analysis.macd.values.at(-1)?.signal ?? null)}</span>
            <span>
              Histogram {formatNumber(analysis.macd.values.at(-1)?.histogram ?? null)}
            </span>
          </div>
        ) : (
          <p className="mt-2 text-xs text-slate-500">
            {analysis.macd.reason ?? "Unavailable"}
          </p>
        )}
      </div>
      {analysis.warnings.length ? (
        <ul className="mt-4 space-y-1">
          {analysis.warnings.map((warning) => (
            <li
              className="flex gap-2 text-[10px] leading-5 text-amber-100/60"
              key={warning}
            >
              <AlertTriangle
                aria-hidden="true"
                className="mt-1 shrink-0 text-amber-200/70"
                size={12}
              />
              {warning}
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}

function AgentReportPanel({
  title,
  report,
  categories,
}: {
  title: string;
  report: ResearchOutputBase;
  categories: [string, ResearchStatement[]][];
}) {
  return (
    <section className="panel p-5 sm:p-6">
      <h2 className="text-sm font-semibold text-slate-100">{title}</h2>
      <p className="mt-3 text-xs leading-5 text-slate-300">{report.summary.text}</p>
      <ReferenceList evidenceIds={report.summary.evidence_ids} />
      <div className="mt-4 space-y-4">
        {categories.map(([label, statements]) => (
          <StatementGroup
            key={label}
            label={label}
            statements={statements}
          />
        ))}
      </div>
      {report.unknowns.length ? (
        <TextList label="Unknowns" items={report.unknowns} tone="muted" />
      ) : null}
      {report.warnings.length ? (
        <TextList label="Agent warnings" items={report.warnings} tone="warning" />
      ) : null}
    </section>
  );
}

function StatementGroup({
  label,
  statements,
}: {
  label: string;
  statements: ResearchStatement[];
}) {
  if (!statements.length) {
    return null;
  }
  return (
    <div>
      <p className="text-[9px] font-semibold uppercase tracking-wide text-slate-600">
        {label}
      </p>
      <div className="mt-2 space-y-2">
        {statements.map((statement, index) => (
          <div
            className="rounded-lg border border-white/[0.05] bg-black/10 p-3"
            key={`${statement.text}-${index}`}
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <p className="min-w-0 flex-1 text-xs leading-5 text-slate-300">
                {statement.text}
              </p>
              <span className="tag-neutral">{statement.kind}</span>
            </div>
            <ReferenceList evidenceIds={statement.evidence_ids} />
          </div>
        ))}
      </div>
    </div>
  );
}

function CRODebate({ report }: { report: CROReport }) {
  return (
    <section className="grid gap-5 lg:grid-cols-2">
      <DebateCard
        icon={<ArrowUpRight aria-hidden="true" size={16} />}
        statements={report.strongest_supporting_factors}
        title="Strongest supporting factors"
        tone="positive"
      />
      <DebateCard
        icon={<ArrowDownRight aria-hidden="true" size={16} />}
        statements={report.strongest_opposing_factors}
        title="Strongest opposing factors"
        tone="negative"
      />
    </section>
  );
}

function AgreementDisagreement({ report }: { report: CROReport }) {
  return (
    <section className="grid gap-5 lg:grid-cols-2">
      <section className="panel p-5 sm:p-6">
        <p className="eyebrow">CROSS-AGENT SYNTHESIS</p>
        <h2 className="mt-1 text-sm font-semibold text-slate-100">
          Areas of agreement
        </h2>
        <p className="mt-2 text-[10px] capitalize text-slate-600">
          Status: {report.agreement_status.replaceAll("_", " ")}
        </p>
        {report.agreements.length ? (
          <div className="mt-4 space-y-3">
            {report.agreements.map((agreement, index) => (
              <div
                className="rounded-lg border border-white/[0.05] bg-black/10 p-3"
                key={`${agreement.topic}-${index}`}
              >
                <p className="text-[9px] font-semibold uppercase tracking-wide text-slate-500">
                  {agreement.topic}
                </p>
                <p className="mt-2 text-xs leading-5 text-slate-300">
                  {agreement.statement.text}
                </p>
                <p className="mt-1 text-[9px] text-slate-600">
                  Agents: {agreement.agents.join(", ") || "Not specified"}
                </p>
                <ReferenceList
                  evidenceIds={agreement.statement.evidence_ids}
                />
              </div>
            ))}
          </div>
        ) : (
          <p className="mt-4 text-xs text-slate-600">
            No agreement was identified.
          </p>
        )}
      </section>

      <section className="panel p-5 sm:p-6">
        <p className="eyebrow">CROSS-AGENT SYNTHESIS</p>
        <h2 className="mt-1 text-sm font-semibold text-slate-100">
          Disagreements and resolution
        </h2>
        <p className="mt-2 text-[10px] capitalize text-slate-600">
          Status: {report.disagreement_status.replaceAll("_", " ")}
        </p>
        {report.disagreements.length ? (
          <div className="mt-4 space-y-3">
            {report.disagreements.map((item, index) => (
              <div
                className="rounded-lg border border-white/[0.05] bg-black/10 p-3"
                key={`${item.topic}-${index}`}
              >
                <p className="text-[9px] font-semibold uppercase tracking-wide text-slate-500">
                  {item.topic}
                </p>
                <p className="mt-2 text-[10px] leading-5 text-emerald-100/70">
                  Bull: {item.bull_position.text}
                </p>
                <p className="mt-1 text-[10px] leading-5 text-rose-100/70">
                  Bear: {item.bear_position.text}
                </p>
                <p className="mt-2 border-t border-white/[0.05] pt-2 text-xs leading-5 text-slate-300">
                  Synthesis: {item.synthesis.text}
                </p>
                <ReferenceList
                  evidenceIds={[
                    ...item.bull_position.evidence_ids,
                    ...item.bear_position.evidence_ids,
                    ...item.synthesis.evidence_ids,
                  ]}
                />
              </div>
            ))}
          </div>
        ) : (
          <p className="mt-4 text-xs text-slate-600">
            {report.disagreement_status === "none"
              ? "No disagreement was identified."
              : "There was insufficient input to assess disagreement."}
          </p>
        )}
      </section>
      {report.qualified_claims.length ? (
        <section className="panel p-5 lg:col-span-2 sm:p-6">
          <p className="eyebrow">QUALIFIED CLAIMS</p>
          <div className="mt-3 space-y-3">
            {report.qualified_claims.map((claim, index) => (
              <div key={`${claim.text}-${index}`}>
                <p className="text-xs leading-5 text-slate-300">{claim.text}</p>
                {claim.qualification ? (
                  <p className="mt-1 text-[10px] leading-5 text-amber-100/60">
                    {claim.qualification}
                  </p>
                ) : null}
                <ReferenceList evidenceIds={claim.evidence_ids} />
              </div>
            ))}
          </div>
        </section>
      ) : null}
    </section>
  );
}

function ForecastConditions({ forecast }: { forecast: CROReport["forecast"] }) {
  const sections: [string, CROStatement[]][] = [
    ["Supporting factors", forecast.supporting_factors],
    ["Counterarguments", forecast.counterarguments],
    ["Thesis invalidation conditions", forecast.invalidation_conditions],
  ];
  return (
    <section className="grid gap-5 lg:grid-cols-3">
      {sections.map(([title, statements]) => (
        <section className="panel p-5 sm:p-6" key={title}>
          <p className="eyebrow">FORECAST DETAIL</p>
          <h2 className="mt-1 text-sm font-semibold text-slate-100">{title}</h2>
          {statements.length ? (
            <div className="mt-4 space-y-3">
              {statements.map((statement, index) => (
                <div key={`${statement.text}-${index}`}>
                  <p className="text-xs leading-5 text-slate-300">
                    {statement.text}
                  </p>
                  {statement.qualification ? (
                    <p className="mt-1 text-[10px] leading-5 text-amber-100/60">
                      {statement.qualification}
                    </p>
                  ) : null}
                  <ReferenceList evidenceIds={statement.evidence_ids} />
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-4 text-xs text-slate-600">
              No items returned for this section.
            </p>
          )}
        </section>
      ))}
    </section>
  );
}

function DebateCard({
  title,
  statements,
  icon,
  tone,
}: {
  title: string;
  statements: CROStatement[];
  icon: ReactNode;
  tone: "positive" | "negative";
}) {
  return (
    <section className="panel p-5 sm:p-6">
      <div className="flex items-center gap-2">
        <span
          className={tone === "positive" ? "text-emerald-200" : "text-rose-200"}
        >
          {icon}
        </span>
        <h2 className="text-sm font-semibold text-slate-100">{title}</h2>
      </div>
      {statements.length ? (
        <div className="mt-4 space-y-3">
          {statements.map((statement, index) => (
            <div key={`${statement.text}-${index}`}>
              <p className="text-xs leading-5 text-slate-300">{statement.text}</p>
              <ReferenceList evidenceIds={statement.evidence_ids} />
              {statement.qualification ? (
                <p className="mt-1 text-[10px] leading-4 text-amber-100/60">
                  {statement.qualification}
                </p>
              ) : null}
            </div>
          ))}
        </div>
      ) : (
        <p className="mt-4 text-xs text-slate-600">No factors returned.</p>
      )}
    </section>
  );
}

function VerificationPanel({ report }: { report: VerificationReport }) {
  const counts = report.claims.reduce<Record<string, number>>((result, claim) => {
    result[claim.status] = (result[claim.status] ?? 0) + 1;
    return result;
  }, {});
  return (
    <section className="panel p-5 sm:p-6">
      <div className="flex items-center gap-3">
        <span className="flex size-9 items-center justify-center rounded-xl border border-emerald-300/15 bg-emerald-300/[0.04] text-emerald-200">
          <ShieldAlert aria-hidden="true" size={17} />
        </span>
        <div>
          <p className="eyebrow">VERIFICATION GATE</p>
          <h2 className="mt-1 text-sm font-semibold text-slate-100">
            {report.claims.length} claims assessed
          </h2>
        </div>
      </div>
      <p className="mt-3 text-xs leading-5 text-slate-400">{report.summary}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        {Object.entries(counts).map(([status, count]) => (
          <span className="tag-neutral" key={status}>
            {status.replaceAll("_", " ")} · {count}
          </span>
        ))}
        {report.suspicious_evidence_ids.map((id) => (
          <span
            className="rounded-full border border-amber-300/15 bg-amber-300/[0.04] px-2.5 py-1 text-[10px] text-amber-100/80"
            key={id}
          >
            suspicious · {id}
          </span>
        ))}
      </div>
      {report.warnings.length ? (
        <TextList label="Verification warnings" items={report.warnings} tone="warning" />
      ) : null}
      <details className="mt-4 border-t border-white/[0.06] pt-3">
        <summary className="cursor-pointer text-[10px] font-medium text-slate-500">
          Inspect claim verdicts
        </summary>
        <div className="mt-3 space-y-3">
          {report.claims.map((claim) => (
            <div
              className="rounded-lg border border-white/[0.05] bg-black/10 p-3"
              key={claim.claim_id}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[10px] font-semibold text-slate-400">
                  {claim.status.replaceAll("_", " ")}
                </span>
                <span className="text-[9px] text-slate-600">
                  Confidence {formatPercent(claim.confidence * 100)}
                </span>
              </div>
              <p className="mt-2 text-xs leading-5 text-slate-300">
                {claim.claim_text}
              </p>
              <p className="mt-1 text-[10px] leading-5 text-slate-500">
                {claim.explanation}
              </p>
              <ReferenceList
                evidenceIds={[
                  ...claim.supporting_evidence_ids,
                  ...claim.contradicting_evidence_ids,
                ]}
              />
            </div>
          ))}
        </div>
      </details>
      {report.model_metadata ? (
        <p className="mt-3 text-[9px] text-slate-600">
          Verification model {report.model_metadata.model} ·{" "}
          {report.model_metadata.latency_ms.toFixed(0)} ms
        </p>
      ) : null}
    </section>
  );
}

function Limitations({ report }: { report: CROReport }) {
  return (
    <section className="grid gap-5 lg:grid-cols-2">
      <TextPanel
        icon={<CircleHelp aria-hidden="true" size={16} />}
        items={report.unknowns}
        title="Unknowns and information gaps"
      />
      <TextPanel
        icon={<AlertTriangle aria-hidden="true" size={16} />}
        items={[...report.limitations, ...report.risk_disclosures]}
        title="Limitations and risk disclosures"
      />
    </section>
  );
}

function TextPanel({
  title,
  items,
  icon,
}: {
  title: string;
  items: string[];
  icon: ReactNode;
}) {
  return (
    <section className="panel p-5 sm:p-6">
      <div className="flex items-center gap-2 text-amber-200/80">
        {icon}
        <h2 className="text-sm font-semibold text-slate-100">{title}</h2>
      </div>
      <TextList items={items} tone="muted" />
    </section>
  );
}

function EvidenceRecord({ evidence }: { evidence: Evidence }) {
  return (
    <details className="rounded-xl border border-white/[0.06] bg-black/10 p-3">
      <summary className="flex cursor-pointer flex-wrap items-center justify-between gap-2">
        <span className="min-w-0">
          <span className="block truncate text-xs font-medium text-slate-300">
            {evidence.title ?? evidence.source_name}
          </span>
          <span className="mt-1 block text-[9px] text-slate-600">
            {evidence.source_name} · {evidence.source_type} ·{" "}
            {formatDateTime(evidence.retrieved_at)}
          </span>
        </span>
        <span className="tag-neutral">
          {evidence.prompt_injection_flags.length
            ? "Suspicious"
            : evidence.verification_status}
        </span>
      </summary>
      {evidence.source_url ? (
        <a
          className="mt-3 block break-all text-[10px] text-sky-200/70 underline"
          href={evidence.source_url}
          rel="noreferrer noopener"
          target="_blank"
        >
          {evidence.source_url}
        </a>
      ) : null}
      {evidence.prompt_injection_flags.length ? (
        <p className="mt-3 text-[10px] text-amber-100/70">
          Prompt-injection flags: {evidence.prompt_injection_flags.join(", ")}
        </p>
      ) : null}
      <pre className="mt-3 max-h-64 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-black/20 p-3 font-sans text-[10px] leading-5 text-slate-500">
        {evidence.content}
      </pre>
    </details>
  );
}

function MetricCard({
  label,
  metric,
  format,
}: {
  label: string;
  metric: ScalarMetric | SeriesMetric;
  format: (value: number) => string;
}) {
  const value = "value" in metric ? metric.value : metric.values?.at(-1)?.value;
  const reason = metric.reason;
  return (
    <div className="rounded-xl border border-white/[0.06] bg-black/10 p-3">
      <p className="text-[9px] uppercase tracking-wide text-slate-600">{label}</p>
      <p className="mt-2 text-sm font-semibold text-slate-200">
        {value === null || value === undefined ? "Unavailable" : format(value)}
      </p>
      {value === null || value === undefined ? (
        <p className="mt-1 text-[9px] leading-4 text-slate-600">
          {reason ?? "No value returned."}
        </p>
      ) : null}
    </div>
  );
}

function ForecastMetric({
  label,
  value,
  detail,
}: {
  label: string;
  value: string;
  detail: string;
}) {
  return (
    <div className="rounded-lg border border-white/[0.06] bg-black/10 p-3">
      <p className="text-[9px] uppercase tracking-wide text-slate-600">{label}</p>
      <p className="mt-2 text-base font-semibold capitalize text-slate-200">
        {value}
      </p>
      <p className="mt-1 text-[9px] leading-4 text-slate-600">{detail}</p>
    </div>
  );
}

function DataStamp({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-white/[0.06] bg-black/10 p-3">
      <p className="text-[9px] uppercase tracking-wide text-slate-600">{label}</p>
      <p className="mt-2 break-words text-xs font-medium text-slate-300">{value}</p>
    </div>
  );
}

function ReferenceList({
  evidenceIds,
  label = "Evidence",
}: {
  evidenceIds: string[];
  label?: string;
}) {
  if (!evidenceIds.length) {
    return null;
  }
  return (
    <div className="mt-2 flex flex-wrap items-center gap-1.5">
      <span className="text-[9px] text-slate-600">{label}:</span>
      {evidenceIds.map((id) => (
        <span
          className="rounded border border-white/[0.07] bg-white/[0.025] px-1.5 py-0.5 font-mono text-[9px] text-slate-500"
          key={id}
        >
          {id.slice(0, 8)}
        </span>
      ))}
    </div>
  );
}

function TextList({
  label,
  items,
  tone,
}: {
  label?: string;
  items: string[];
  tone: "muted" | "warning";
}) {
  if (!items.length) {
    return null;
  }
  return (
    <div className="mt-4">
      {label ? (
        <p className="text-[9px] font-semibold uppercase tracking-wide text-slate-600">
          {label}
        </p>
      ) : null}
      <ul className="mt-2 space-y-1.5">
        {items.map((item, index) => (
          <li
            className={`flex gap-2 text-[10px] leading-5 ${
              tone === "warning" ? "text-amber-100/65" : "text-slate-500"
            }`}
            key={`${item}-${index}`}
          >
            {tone === "warning" ? (
              <AlertTriangle
                aria-hidden="true"
                className="mt-1 shrink-0 text-amber-200/70"
                size={12}
              />
            ) : (
              <CheckCircle2
                aria-hidden="true"
                className="mt-1 shrink-0 text-slate-600"
                size={12}
              />
            )}
            {item}
          </li>
        ))}
      </ul>
    </div>
  );
}

function formatNumber(value: number | null): string {
  if (value === null || !Number.isFinite(value)) {
    return "Unavailable";
  }
  return value.toLocaleString("en-IN", {
    maximumFractionDigits: 3,
  });
}

function scaleMetric(metric: ScalarMetric): ScalarMetric {
  return {
    value: metric.value === null ? null : metric.value * 100,
    reason: metric.reason,
  };
}

function latestMetric(metric: SeriesMetric): ScalarMetric {
  const latest = metric.values?.at(-1);
  return {
    value: latest?.value ?? null,
    reason: metric.reason ?? (latest ? null : "No observations returned."),
  };
}

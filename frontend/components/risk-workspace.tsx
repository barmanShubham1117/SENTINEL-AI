"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  BarChart3,
  LoaderCircle,
  MoveRight,
  ShieldAlert,
  Siren,
} from "lucide-react";

import { analyzePortfolio, ApiError, getPortfolio } from "@/lib/api";
import { formatCurrency, formatDateTime, formatPercent } from "@/lib/format";
import type { PortfolioRiskReport, PortfolioView } from "@/lib/types";
import { RiskSummary } from "@/components/portfolio-workspace";

export function RiskWorkspace({
  onOpenPortfolio,
}: {
  onOpenPortfolio: () => void;
}) {
  const [portfolioId, setPortfolioId] = useState("default");
  const [view, setView] = useState<PortfolioView | null>(null);
  const [stressReport, setStressReport] = useState<PortfolioRiskReport | null>(
    null,
  );
  const [shock, setShock] = useState("");
  const [loading, setLoading] = useState(true);
  const [runningStress, setRunningStress] = useState(false);
  const [notFound, setNotFound] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [stressError, setStressError] = useState("");

  useEffect(() => {
    let active = true;
    getPortfolio("default")
      .then((result) => {
        if (active) {
          setView(result);
          setPortfolioId(result.portfolio.portfolio_id);
        }
      })
      .catch((error: unknown) => {
        if (active && error instanceof ApiError && error.status === 404) {
          setNotFound(true);
        } else if (active) {
          setErrorMessage(formatError(error));
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  async function runStress(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setRunningStress(true);
    setStressError("");
    setStressReport(null);
    try {
      setStressReport(
        await analyzePortfolio({
          portfolio_id: portfolioId.trim(),
          scenarios: [
            {
              name: "User-defined uniform shock",
              description:
                "A hypothetical uniform position-price shock entered by the user.",
              default_shock_pct: Number(shock),
            },
          ],
        }),
      );
    } catch (error) {
      setStressError(formatError(error));
    } finally {
      setRunningStress(false);
    }
  }

  if (loading) {
    return (
      <div className="panel flex min-h-64 items-center justify-center gap-2 text-sm text-slate-400">
        <LoaderCircle
          aria-hidden="true"
          className="animate-spin text-emerald-200"
          size={16}
        />
        Loading portfolio risk…
      </div>
    );
  }

  if (notFound) {
    return (
      <section className="panel flex min-h-72 flex-col items-center justify-center px-6 py-10 text-center">
        <ShieldAlert aria-hidden="true" className="text-amber-200" size={22} />
        <h2 className="mt-4 text-base font-semibold text-slate-100">
          No portfolio to analyze
        </h2>
        <p className="mt-2 max-w-md text-sm leading-6 text-slate-500">
          Risk metrics and stress losses need a saved paper portfolio. Create
          one using your own balance and supplied valuation marks.
        </p>
        <button
          className="button-primary mt-5"
          onClick={onOpenPortfolio}
          type="button"
        >
          Open paper portfolio
          <MoveRight aria-hidden="true" size={14} />
        </button>
      </section>
    );
  }

  if (!view) {
    return (
      <div className="rounded-xl border border-rose-300/15 bg-rose-300/[0.04] p-4 text-sm text-rose-100" role="alert">
        Risk report unavailable: {errorMessage || "No portfolio data returned."}
      </div>
    );
  }

  const risk = stressReport || view.risk;
  return (
    <div className="space-y-5">
      {errorMessage ? (
        <div
          className="rounded-xl border border-rose-300/15 bg-rose-300/[0.04] p-4 text-sm text-rose-100"
          role="alert"
        >
          {errorMessage}
        </div>
      ) : null}
      <RiskSummary view={{ portfolio: view.portfolio, risk }} />

      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.15fr)_minmax(320px,0.85fr)]">
        <section className="panel min-w-0 p-4 sm:p-5">
          <div className="flex items-center gap-3">
            <span className="flex size-9 items-center justify-center rounded-xl border border-white/10 bg-white/[0.03] text-slate-300">
              <BarChart3 aria-hidden="true" size={17} />
            </span>
            <div>
              <h2 className="text-sm font-semibold text-slate-100">
                Exposure and concentration
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                Position weights are calculated from the backend portfolio value.
              </p>
            </div>
          </div>

          <div className="mt-5 grid gap-3 sm:grid-cols-2">
            <ExposureCard
              label="Concentration index (HHI)"
              value={
                risk.concentration.hhi === null
                  ? "Unavailable"
                  : risk.concentration.hhi.toFixed(3)
              }
              detail={
                risk.concentration.reason ||
                `Effective positions: ${risk.concentration.effective_position_count?.toFixed(2) ?? "Unavailable"}`
              }
            />
            <ExposureCard
              label="Highest absolute correlation"
              value={
                risk.correlation_risk.maximum_absolute_correlation === null
                  ? "Unavailable"
                  : risk.correlation_risk.maximum_absolute_correlation.toFixed(3)
              }
              detail={
                risk.correlation_risk.reason ||
                `${risk.correlation_risk.pairs.length} aligned position pair(s)`
              }
            />
          </div>

          <h3 className="mt-6 text-xs font-semibold text-slate-300">
            Sector exposure
          </h3>
          {risk.sector_exposures.length === 0 ? (
            <p className="mt-3 text-xs text-slate-600">
              No positions to group by sector.
            </p>
          ) : (
            <div className="mt-3 space-y-3">
              {risk.sector_exposures.map((item) => (
                <div key={item.sector}>
                  <div className="mb-1.5 flex justify-between gap-3 text-xs">
                    <span className="truncate text-slate-400">{item.sector}</span>
                    <span className="shrink-0 tabular-nums text-slate-300">
                      {formatPercent(item.allocation_pct)}
                      <span className="ml-1 text-slate-600">
                        / {formatPercent(risk.risk_limits.max_sector_allocation_pct)}
                      </span>
                    </span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.06]">
                    <div
                      className={`h-full rounded-full ${
                        item.allocation_pct >
                        risk.risk_limits.max_sector_allocation_pct
                          ? "bg-rose-300"
                          : "bg-emerald-300/70"
                      }`}
                      style={{ width: `${Math.min(100, item.allocation_pct)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}

          <h3 className="mt-6 text-xs font-semibold text-slate-300">
            Pairwise correlations
          </h3>
          {risk.correlation_risk.pairs.length === 0 ? (
            <p className="mt-3 text-xs leading-5 text-slate-600">
              {risk.correlation_risk.reason || "No correlation pairs available."}
            </p>
          ) : (
            <div className="mt-3 divide-y divide-white/[0.05]">
              {risk.correlation_risk.pairs.map((pair) => (
                <div
                  className="flex justify-between gap-3 py-2 text-xs"
                  key={`${pair.ticker_a}-${pair.ticker_b}`}
                >
                  <span className="font-mono text-slate-400">
                    {pair.ticker_a} / {pair.ticker_b}
                  </span>
                  <span className="tabular-nums text-slate-200">
                    {pair.correlation.toFixed(3)}
                  </span>
                </div>
              ))}
            </div>
          )}

          <h3 className="mt-6 text-xs font-semibold text-slate-300">
            Supplied valuation history
          </h3>
          {risk.historical_values.length === 0 ? (
            <p className="mt-3 text-xs leading-5 text-slate-600">
              Historical volatility and drawdown require at least two
              caller-supplied portfolio-value observations.
            </p>
          ) : (
            <div className="mt-3 max-h-52 overflow-y-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="text-[9px] uppercase tracking-wide text-slate-600">
                    <th className="pb-2 font-medium">Timestamp</th>
                    <th className="pb-2 text-right font-medium">Value</th>
                    <th className="pb-2 text-right font-medium">Drawdown</th>
                  </tr>
                </thead>
                <tbody>
                  {[...risk.historical_values].reverse().map((point) => (
                    <tr
                      className="border-t border-white/[0.05]"
                      key={point.timestamp}
                    >
                      <td className="py-2 text-slate-500">
                        {formatDateTime(point.timestamp)}
                      </td>
                      <td className="py-2 text-right tabular-nums text-slate-300">
                        {formatCurrency(point.value, risk.currency)}
                      </td>
                      <td className="py-2 text-right tabular-nums text-slate-400">
                        {formatPercent(point.drawdown_pct)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="panel p-4 sm:p-5">
          <div className="flex items-center gap-3">
            <span className="flex size-9 items-center justify-center rounded-xl border border-amber-300/15 bg-amber-300/[0.04] text-amber-200">
              <Siren aria-hidden="true" size={17} />
            </span>
            <div>
              <h2 className="text-sm font-semibold text-slate-100">
                Scenario stress test
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                A hypothetical shock, not a forecast.
              </p>
            </div>
          </div>
          <form className="mt-5 space-y-3" onSubmit={runStress}>
            <label className="block">
              <span className="mb-1.5 block text-[10px] font-medium text-slate-500">
                Paper portfolio ID
              </span>
              <input
                className="input-dark w-full px-3"
                onChange={(event) => setPortfolioId(event.target.value)}
                required
                value={portfolioId}
              />
            </label>
            <label className="block">
              <span className="mb-1.5 block text-[10px] font-medium text-slate-500">
                Uniform price shock (%)
              </span>
              <input
                className="input-dark w-full px-3"
                max="100"
                min="-100"
                onChange={(event) => setShock(event.target.value)}
                placeholder="Enter a hypothetical change, e.g. -10"
                required
                step="any"
                type="number"
                value={shock}
              />
            </label>
            <p className="text-[10px] leading-5 text-slate-600">
              The entered assumption is applied to every held position. Cash is
              unchanged. The backend returns position-level impact and total loss.
            </p>
            {stressError ? (
              <p className="text-xs text-rose-200" role="alert">
                {stressError}
              </p>
            ) : null}
            <button
              className="button-secondary w-full"
              disabled={runningStress || !shock}
              type="submit"
            >
              {runningStress ? (
                <LoaderCircle
                  aria-hidden="true"
                  className="animate-spin"
                  size={14}
                />
              ) : (
                <Siren aria-hidden="true" size={14} />
              )}
              {runningStress ? "Running scenario" : "Run hypothetical scenario"}
            </button>
          </form>

          {stressReport?.stress_scenarios.map((scenario) => (
            <div
              className="mt-4 rounded-xl border border-amber-300/15 bg-amber-300/[0.035] p-4"
              key={scenario.name}
            >
              <div className="flex items-center justify-between gap-3">
                <p className="text-xs font-semibold text-amber-100">
                  {scenario.name}
                </p>
                <span className="tag-neutral">Hypothetical</span>
              </div>
              <p className="mt-1 text-[10px] leading-5 text-slate-500">
                {scenario.description}
              </p>
              <div className="mt-3 grid grid-cols-2 gap-3">
                <StressMetric
                  label="Portfolio loss"
                  value={formatCurrency(scenario.loss_amount, risk.currency)}
                />
                <StressMetric
                  label="Loss vs. portfolio"
                  value={formatPercent(scenario.loss_pct)}
                />
                <StressMetric
                  label="Scenario P&L"
                  value={formatCurrency(scenario.portfolio_pnl, risk.currency)}
                />
                <StressMetric
                  label="Value after shock"
                  value={formatCurrency(
                    scenario.portfolio_value_after,
                    risk.currency,
                  )}
                />
              </div>
              <div className="mt-3 space-y-1 border-t border-white/[0.06] pt-3">
                {scenario.position_impacts.map((impact) => (
                  <div
                    className="flex justify-between gap-3 text-[10px]"
                    key={impact.ticker}
                  >
                    <span className="font-mono text-slate-500">
                      {impact.ticker} · {formatPercent(impact.shock_pct)}
                    </span>
                    <span
                      className={
                        impact.pnl < 0 ? "text-rose-200" : "text-emerald-200"
                      }
                    >
                      {formatCurrency(impact.pnl, risk.currency)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </section>
      </div>

      <section className="panel p-4 sm:p-5">
        <div className="flex items-center gap-2 text-xs font-semibold text-slate-300">
          <AlertTriangle aria-hidden="true" className="text-amber-200" size={14} />
          Risk interpretation
        </div>
        <p className="mt-2 text-xs leading-5 text-slate-500">
          Volatility, drawdown, and correlation are historical calculations
          based only on the supplied data. Scenario losses are arithmetic
          outcomes under the entered shock, not a prediction or a maximum-loss
          guarantee.
        </p>
        <p className="mt-2 text-[10px] text-slate-600">
          Risk report as of {formatDateTime(risk.as_of)} · Paper trading only
        </p>
      </section>
    </div>
  );
}

function ExposureCard({
  label,
  value,
  detail,
}: {
  label: string;
  value: string;
  detail: string;
}) {
  return (
    <div className="rounded-xl border border-white/[0.07] bg-black/10 p-3">
      <p className="text-[10px] text-slate-600">{label}</p>
      <p className="mt-1 text-base font-semibold tabular-nums text-slate-200">
        {value}
      </p>
      <p className="mt-1 text-[10px] leading-4 text-slate-600">{detail}</p>
    </div>
  );
}

function StressMetric({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-[9px] uppercase tracking-wide text-slate-600">{label}</p>
      <p className="mt-1 break-words text-xs font-semibold tabular-nums text-slate-200">
        {value}
      </p>
    </div>
  );
}

function formatError(error: unknown): string {
  if (error instanceof ApiError) {
    return `${error.message}${error.code ? ` (${error.code})` : ""}`;
  }
  return error instanceof Error ? error.message : "An unexpected error occurred.";
}

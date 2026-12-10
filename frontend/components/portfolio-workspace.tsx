"use client";

import {
  useEffect,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  AlertTriangle,
  BriefcaseBusiness,
  LoaderCircle,
  Plus,
  RefreshCw,
  Wallet,
} from "lucide-react";

import {
  ApiError,
  createPortfolio,
  getPortfolio,
  proposePositionSize,
  recordPortfolioHistory,
  updatePaperPosition,
} from "@/lib/api";
import { formatCurrency, formatDateTime, formatPercent } from "@/lib/format";
import type { PortfolioView } from "@/lib/types";

export function PortfolioWorkspace() {
  const [portfolioId, setPortfolioId] = useState("default");
  const [view, setView] = useState<PortfolioView | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const [startingCash, setStartingCash] = useState("");
  const [ticker, setTicker] = useState("");
  const [sector, setSector] = useState("");
  const [quantity, setQuantity] = useState("");
  const [currentPrice, setCurrentPrice] = useState("");
  const [positionMessage, setPositionMessage] = useState("");
  const [positionError, setPositionError] = useState("");

  const [historyValue, setHistoryValue] = useState("");
  const [historyMessage, setHistoryMessage] = useState("");
  const [historyError, setHistoryError] = useState("");
  const hasTodayValuation = view?.portfolio.history.some(
    (point) =>
      new Date(point.timestamp).toISOString().slice(0, 10) ===
      new Date().toISOString().slice(0, 10),
  ) ?? false;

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

  async function reload() {
    setLoading(true);
    setErrorMessage("");
    try {
      const result = await getPortfolio(portfolioId);
      setView(result);
      setNotFound(false);
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        setView(null);
        setNotFound(true);
      } else {
        setErrorMessage(formatError(error));
      }
    } finally {
      setLoading(false);
    }
  }

  async function initializePortfolio(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setErrorMessage("");
    try {
      const result = await createPortfolio({
        portfolio_id: portfolioId.trim() || "default",
        currency: "INR",
        cash_balance: Number(startingCash),
      });
      setView(result);
      setPortfolioId(result.portfolio.portfolio_id);
      setNotFound(false);
      setStartingCash("");
    } catch (error) {
      setErrorMessage(formatError(error));
    } finally {
      setBusy(false);
    }
  }

  async function savePosition(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setPositionError("");
    setPositionMessage("");
    try {
      const result = await updatePaperPosition({
        portfolio_id: portfolioId,
        ticker: ticker.trim(),
        sector: sector.trim(),
        quantity: Number(quantity),
        current_price: Number(currentPrice),
      });
      setView(result);
      setPositionMessage(
        `Paper position snapshot saved for ${ticker.trim().toUpperCase()}.`,
      );
      setTicker("");
      setSector("");
      setQuantity("");
      setCurrentPrice("");
    } catch (error) {
      setPositionError(formatError(error));
    } finally {
      setBusy(false);
    }
  }

  async function addHistory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setHistoryError("");
    setHistoryMessage("");
    try {
      const result = await recordPortfolioHistory({
        portfolio_id: portfolioId,
        observations: [
          {
            timestamp: new Date().toISOString(),
            value: Number(historyValue),
          },
        ],
      });
      setView(result);
      setHistoryValue("");
      setHistoryMessage("User-supplied valuation observation recorded.");
    } catch (error) {
      setHistoryError(formatError(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      {errorMessage ? (
        <ErrorNotice
          message={errorMessage}
          title="Portfolio request failed"
        />
      ) : null}

      {loading ? (
        <LoadingCard label="Loading paper portfolio…" />
      ) : view ? (
        <>
          <section className="panel flex flex-wrap items-center justify-between gap-4 p-4 sm:p-5">
            <div className="flex items-center gap-3">
              <span className="flex size-10 items-center justify-center rounded-xl border border-emerald-300/15 bg-emerald-300/[0.05] text-emerald-200">
                <BriefcaseBusiness aria-hidden="true" size={18} />
              </span>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-sm font-semibold text-slate-100">
                    Portfolio {view.portfolio.portfolio_id}
                  </h2>
                  <span className="tag-neutral">PAPER ONLY</span>
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  Updated {formatDateTime(view.portfolio.updated_at)} · All prices
                  are caller-supplied marks.
                </p>
              </div>
            </div>
            <button
              className="button-secondary"
              disabled={loading}
              onClick={() => void reload()}
              type="button"
            >
              <RefreshCw aria-hidden="true" size={14} />
              Refresh
            </button>
          </section>

          <RiskSummary view={view} />

          <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.1fr)_minmax(340px,0.9fr)]">
            <section className="panel min-w-0 p-4 sm:p-5">
              <div className="flex items-center gap-3">
                <span className="flex size-9 items-center justify-center rounded-xl border border-white/10 bg-white/[0.03] text-slate-300">
                  <Wallet aria-hidden="true" size={17} />
                </span>
                <div>
                  <h2 className="text-sm font-semibold text-slate-100">
                    Position records
                  </h2>
                  <p className="mt-1 text-xs text-slate-500">
                    Set target total shares; this only updates a paper record.
                  </p>
                </div>
              </div>

              {view.portfolio.positions.length === 0 ? (
                <p className="mt-5 rounded-lg border border-dashed border-white/10 p-4 text-xs leading-5 text-slate-500">
                  No positions recorded. A zero-position portfolio is valid;
                  add a paper snapshot when ready.
                </p>
              ) : (
                <div className="mt-5 overflow-x-auto">
                  <table className="w-full min-w-[600px] text-left text-xs">
                    <thead>
                      <tr className="border-b border-white/[0.07] text-[9px] uppercase tracking-[0.12em] text-slate-600">
                        <th className="pb-3 pr-3 font-medium">Position</th>
                        <th className="pb-3 pr-3 text-right font-medium">Shares</th>
                        <th className="pb-3 pr-3 text-right font-medium">Mark</th>
                        <th className="pb-3 pr-3 text-right font-medium">Value</th>
                        <th className="pb-3 pr-3 text-right font-medium">
                          Unrealized P&amp;L
                        </th>
                        <th className="pb-3 text-right font-medium">Weight</th>
                      </tr>
                    </thead>
                    <tbody>
                      {view.risk.position_exposures.map((position) => (
                        <tr
                          className="border-b border-white/[0.05] last:border-0"
                          key={position.ticker}
                        >
                          <td className="py-3 pr-3">
                            <span className="block font-mono font-semibold text-slate-200">
                              {position.ticker}
                            </span>
                            <span className="mt-1 block text-[10px] text-slate-600">
                              {position.sector}
                            </span>
                          </td>
                          <td className="py-3 pr-3 text-right tabular-nums text-slate-300">
                            {position.quantity.toLocaleString("en-IN")}
                          </td>
                          <td className="py-3 pr-3 text-right tabular-nums text-slate-400">
                            {formatCurrency(position.current_price, view.portfolio.currency)}
                          </td>
                          <td className="py-3 pr-3 text-right tabular-nums text-slate-300">
                            {formatCurrency(position.market_value, view.portfolio.currency)}
                          </td>
                          <td
                            className={`py-3 pr-3 text-right tabular-nums ${
                              position.unrealized_pnl < 0
                                ? "text-rose-200"
                                : "text-emerald-200"
                            }`}
                          >
                            {formatCurrency(
                              position.unrealized_pnl,
                              view.portfolio.currency,
                            )}
                          </td>
                          <td className="py-3 text-right tabular-nums text-slate-300">
                            {formatPercent(position.allocation_pct)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <form className="mt-5 border-t border-white/[0.07] pt-5" onSubmit={savePosition}>
                <p className="mb-3 text-xs font-semibold text-slate-300">
                  Add or update a position
                </p>
                <div className="grid gap-3 sm:grid-cols-2">
                  <InputField label="NSE ticker">
                    <input
                      className="input-dark w-full px-3 uppercase"
                      onChange={(event) => setTicker(event.target.value)}
                      placeholder="RELIANCE.NS"
                      required
                      value={ticker}
                    />
                  </InputField>
                  <InputField label="Sector">
                    <input
                      className="input-dark w-full px-3"
                      onChange={(event) => setSector(event.target.value)}
                      placeholder="Energy"
                      required
                      value={sector}
                    />
                  </InputField>
                  <InputField label="Target total shares">
                    <input
                      className="input-dark w-full px-3"
                      min="1"
                      onChange={(event) => setQuantity(event.target.value)}
                      required
                      step="1"
                      type="number"
                      value={quantity}
                    />
                  </InputField>
                  <InputField label="Current price mark (user supplied)">
                    <input
                      className="input-dark w-full px-3"
                      min="0.01"
                      onChange={(event) => setCurrentPrice(event.target.value)}
                      required
                      step="any"
                      type="number"
                      value={currentPrice}
                    />
                  </InputField>
                </div>
                <p className="mt-3 text-[10px] leading-5 text-slate-600">
                  Increasing shares reduces paper cash at the supplied mark;
                  reducing shares adds paper cash. No order is placed.
                </p>
                {positionError ? (
                  <p className="mt-3 text-xs text-rose-200" role="alert">
                    {positionError}
                  </p>
                ) : null}
                {positionMessage ? (
                  <p className="mt-3 text-xs text-emerald-200" role="status">
                    {positionMessage}
                  </p>
                ) : null}
                <button
                  className="button-primary mt-4 w-full"
                  disabled={
                    busy ||
                    !ticker.trim() ||
                    !sector.trim() ||
                    !quantity ||
                    !currentPrice
                  }
                  type="submit"
                >
                  {busy ? (
                    <LoaderCircle
                      aria-hidden="true"
                      className="animate-spin"
                      size={15}
                    />
                  ) : (
                    <Plus aria-hidden="true" size={15} />
                  )}
                  Save paper position
                </button>
              </form>
            </section>

            <div className="space-y-5">
              <PaperSizeProposal
                currency={view.portfolio.currency}
                portfolioId={portfolioId}
              />
              <form className="panel p-4 sm:p-5" onSubmit={addHistory}>
                <h2 className="text-sm font-semibold text-slate-100">
                  Record portfolio valuation
                </h2>
                <p className="mt-1 text-xs leading-5 text-slate-500">
                  Add a supplied total value to calculate historical volatility
                  and drawdown. It is not independently verified.
                </p>
                <p className="mt-2 text-[10px] leading-4 text-slate-600">
                  The backend accepts one valuation per UTC day.
                </p>
                <div className="mt-4 flex gap-2">
                  <input
                    aria-label="Portfolio value observation"
                    className="input-dark min-w-0 flex-1 px-3"
                    min="0.01"
                    onChange={(event) => setHistoryValue(event.target.value)}
                    placeholder="Portfolio value"
                    required
                    step="any"
                    type="number"
                    value={historyValue}
                  />
                  <button
                    aria-label="Record valuation"
                    className="button-secondary"
                    disabled={busy || !historyValue || hasTodayValuation}
                    type="submit"
                  >
                    {busy ? (
                      <LoaderCircle
                        aria-hidden="true"
                        className="animate-spin"
                        size={14}
                      />
                    ) : (
                      <Plus aria-hidden="true" size={14} />
                    )}
                    Record
                  </button>
                </div>
                {hasTodayValuation ? (
                  <p className="mt-2 text-xs text-amber-100/70" role="status">
                    Today&apos;s UTC valuation is already recorded.
                  </p>
                ) : null}
                {historyError ? (
                  <p className="mt-3 text-xs text-rose-200" role="alert">
                    {historyError}
                  </p>
                ) : null}
                {historyMessage ? (
                  <p className="mt-3 text-xs text-emerald-200" role="status">
                    {historyMessage}
                  </p>
                ) : null}
              </form>
            </div>
          </div>
        </>
      ) : (
        <section className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(300px,0.65fr)]">
          <div className="panel flex min-h-64 flex-col items-center justify-center px-6 py-10 text-center">
            <span className="flex size-11 items-center justify-center rounded-xl border border-emerald-300/15 bg-emerald-300/[0.05] text-emerald-200">
              <BriefcaseBusiness aria-hidden="true" size={18} />
            </span>
            <h2 className="mt-4 text-base font-semibold text-slate-100">
              {notFound ? "No paper portfolio yet" : "Connect to your portfolio"}
            </h2>
            <p className="mt-2 max-w-md text-sm leading-6 text-slate-500">
              Create a local paper-only record. Starting cash is an explicit
              input; prices and portfolio values are caller supplied, not live
              quotes.
            </p>
            {notFound ? (
              <form
                className="mt-6 grid w-full max-w-sm gap-3 text-left"
                onSubmit={initializePortfolio}
              >
                <InputField label="Portfolio ID">
                  <input
                    className="input-dark w-full px-3"
                    onChange={(event) => setPortfolioId(event.target.value)}
                    required
                    value={portfolioId}
                  />
                </InputField>
                <InputField label="Starting cash (INR)">
                  <input
                    className="input-dark w-full px-3"
                    min="0.01"
                    onChange={(event) => setStartingCash(event.target.value)}
                    required
                    step="any"
                    type="number"
                    value={startingCash}
                  />
                </InputField>
                <button
                  className="button-primary mt-1 w-full"
                  disabled={busy || !startingCash}
                  type="submit"
                >
                  {busy ? (
                    <LoaderCircle
                      aria-hidden="true"
                      className="animate-spin"
                      size={15}
                    />
                  ) : (
                    <Plus aria-hidden="true" size={15} />
                  )}
                  Create paper portfolio
                </button>
              </form>
            ) : null}
          </div>
          <section className="panel p-5">
            <p className="eyebrow">RISK LIMITS</p>
            <h3 className="mt-2 text-sm font-semibold text-slate-200">
              Backend-enforced controls
            </h3>
            <div className="mt-4 space-y-3">
              <LimitRow label="Single stock" value="Backend-configured" />
              <LimitRow label="Sector" value="Backend-configured" />
              <LimitRow label="Historical drawdown" value="Backend-configured" />
              <LimitRow label="Open positions" value="Backend-configured" />
            </div>
            <p className="mt-4 text-[10px] leading-5 text-slate-600">
              Limits are set by backend environment configuration. A saved risk
              report is the source of truth.
            </p>
          </section>
        </section>
      )}
    </div>
  );
}

export function RiskSummary({ view }: { view: PortfolioView }) {
  const { portfolio, risk } = view;
  return (
    <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <MetricCard
        label="Portfolio value"
        value={formatCurrency(risk.portfolio_value, risk.currency)}
        detail={`${formatCurrency(risk.cash_balance, risk.currency)} paper cash`}
      />
      <MetricCard
        label="Annualized volatility"
        value={metricValue(risk.annualized_volatility_pct.value)}
        detail={
          risk.annualized_volatility_pct.reason ||
          "252-session annualization, sample standard deviation"
        }
      />
      <MetricCard
        label="Maximum drawdown (loss magnitude)"
        value={metricValue(risk.maximum_drawdown_pct.value)}
        detail={
          risk.maximum_drawdown_pct.reason ||
          `Configured limit ${formatPercent(risk.risk_limits.max_portfolio_drawdown_pct)}`
        }
      />
      <MetricCard
        label="Invested exposure"
        value={formatCurrency(risk.invested_market_value, risk.currency)}
        detail={`${risk.position_exposures.length} recorded position(s)`}
      />
      {risk.limit_violations.length > 0 ? (
        <div className="rounded-xl border border-rose-300/20 bg-rose-300/[0.04] p-4 sm:col-span-2 xl:col-span-4">
          <p className="flex items-center gap-2 text-xs font-semibold text-rose-100">
            <AlertTriangle aria-hidden="true" size={14} />
            Risk limit violations · {risk.limit_violations.length}
          </p>
          <ul className="mt-2 space-y-1">
            {risk.limit_violations.map((violation, index) => (
              <li
                className="text-xs leading-5 text-rose-100/70"
                key={`${violation.code}-${index}`}
              >
                {violation.message}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      {risk.warnings.length > 0 ? (
        <div className="rounded-xl border border-amber-300/15 bg-amber-300/[0.035] p-4 sm:col-span-2 xl:col-span-4">
          <p className="text-xs font-semibold text-amber-100">Risk warnings</p>
          <ul className="mt-2 space-y-1">
            {risk.warnings.map((warning, index) => (
              <li
                className="text-xs leading-5 text-amber-100/60"
                key={`${index}-${warning}`}
              >
                {warning}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <div className="sr-only">
        Paper trading only: {String(portfolio.paper_trading_only)}
      </div>
    </section>
  );
}

function PaperSizeProposal({
  portfolioId,
  currency,
}: {
  portfolioId: string;
  currency: string;
}) {
  const [ticker, setTicker] = useState("");
  const [sector, setSector] = useState("");
  const [price, setPrice] = useState("");
  const [allocation, setAllocation] = useState("");
  const [proposal, setProposal] = useState<{
    shares_to_add: number;
    notional_value: number;
    resulting_position_allocation_pct: number;
    resulting_sector_allocation_pct: number;
    remaining_cash: number;
  } | null>(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [loading, setLoading] = useState(false);

  async function calculate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setErrorMessage("");
    setProposal(null);
    try {
      setProposal(
        await proposePositionSize({
          portfolio_id: portfolioId,
          ticker: ticker.trim(),
          sector: sector.trim(),
          price: Number(price),
          requested_allocation_pct: Number(allocation),
        }),
      );
    } catch (error) {
      setErrorMessage(formatError(error));
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="panel p-4 sm:p-5">
      <h2 className="text-sm font-semibold text-slate-100">
        Position size proposal
      </h2>
      <p className="mt-1 text-xs leading-5 text-slate-500">
        Calculates an incremental target allocation and rounds down to whole
        shares. It does not submit an order.
      </p>
      <form className="mt-4 space-y-3" onSubmit={calculate}>
        <p className="text-[10px] text-slate-600">Portfolio: {portfolioId}</p>
        <div className="grid gap-3 sm:grid-cols-2">
          <InputField label="Ticker">
            <input
              className="input-dark w-full px-3 uppercase"
              onChange={(event) => setTicker(event.target.value)}
              required
              value={ticker}
            />
          </InputField>
          <InputField label="Sector">
            <input
              className="input-dark w-full px-3"
              onChange={(event) => setSector(event.target.value)}
              required
              value={sector}
            />
          </InputField>
          <InputField label="User-supplied price">
            <input
              className="input-dark w-full px-3"
              min="0.01"
              onChange={(event) => setPrice(event.target.value)}
              required
              step="any"
              type="number"
              value={price}
            />
          </InputField>
          <InputField label="Requested incremental allocation (%)">
            <input
              className="input-dark w-full px-3"
              max="100"
              min="0.01"
              onChange={(event) => setAllocation(event.target.value)}
              required
              step="any"
              type="number"
              value={allocation}
            />
          </InputField>
        </div>
        {errorMessage ? (
          <p className="text-xs text-rose-200" role="alert">
            {errorMessage}
          </p>
        ) : null}
        <button className="button-secondary w-full" disabled={loading} type="submit">
          {loading ? (
            <LoaderCircle
              aria-hidden="true"
              className="animate-spin"
              size={14}
            />
          ) : (
            <Plus aria-hidden="true" size={14} />
          )}
          {loading ? "Calculating" : "Calculate size"}
        </button>
      </form>
      {proposal ? (
        <div className="mt-4 rounded-lg border border-emerald-300/15 bg-emerald-300/[0.035] p-3">
          <p className="text-xs font-semibold text-emerald-100">
            Backend proposal · {proposal.shares_to_add.toLocaleString("en-IN")} shares
          </p>
          <p className="mt-2 text-xs leading-5 text-slate-400">
            Notional {formatCurrency(proposal.notional_value, currency)} · stock
            exposure {formatPercent(proposal.resulting_position_allocation_pct)} ·
            sector exposure {formatPercent(proposal.resulting_sector_allocation_pct)}
          </p>
          <p className="mt-1 text-[10px] text-slate-600">
            Remaining paper cash: {formatCurrency(proposal.remaining_cash, currency)}
          </p>
        </div>
      ) : null}
    </section>
  );
}

function MetricCard({
  label,
  value,
  detail,
}: {
  label: string;
  value: string;
  detail: string;
}) {
  return (
    <section className="panel min-w-0 p-4">
      <p className="eyebrow">{label}</p>
      <p className="mt-2 break-words text-base font-semibold tabular-nums text-slate-100">
        {value}
      </p>
      <p className="mt-1 text-[10px] leading-4 text-slate-600">{detail}</p>
    </section>
  );
}

function InputField({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <label className="block min-w-0">
      <span className="mb-1.5 block text-[10px] font-medium text-slate-500">
        {label}
      </span>
      {children}
    </label>
  );
}

function LimitRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between border-t border-white/[0.06] pt-3 text-xs">
      <span className="text-slate-500">{label}</span>
      <span className="font-mono text-slate-300">{value}</span>
    </div>
  );
}

function LoadingCard({ label }: { label: string }) {
  return (
    <div className="panel flex min-h-64 items-center justify-center gap-2 text-sm text-slate-400">
      <LoaderCircle
        aria-hidden="true"
        className="animate-spin text-emerald-200"
        size={16}
      />
      {label}
    </div>
  );
}

function ErrorNotice({ message, title }: { message: string; title: string }) {
  return (
    <div
      className="rounded-xl border border-rose-300/15 bg-rose-300/[0.04] p-4 text-xs text-rose-100"
      role="alert"
    >
      <p className="font-semibold">{title}</p>
      <p className="mt-1 text-rose-100/70">{message}</p>
    </div>
  );
}

function metricValue(value: number | null): string {
  return value === null ? "Unavailable" : formatPercent(value);
}

function formatError(error: unknown): string {
  if (error instanceof ApiError) {
    return `${error.message}${error.code ? ` (${error.code})` : ""}`;
  }
  return error instanceof Error ? error.message : "An unexpected error occurred.";
}

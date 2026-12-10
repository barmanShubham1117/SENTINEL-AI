"use client";

import {
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  BarChart3,
  Clock3,
  Database,
  LoaderCircle,
  Search,
  Sparkles,
} from "lucide-react";

import { getHistory, getQuote } from "@/lib/api";
import { formatCurrency, formatDateTime, formatPercent } from "@/lib/format";
import type { HistoryResponse, QuoteResponse } from "@/lib/types";

const periods = [
  { value: "1mo", label: "1M" },
  { value: "3mo", label: "3M" },
  { value: "6mo", label: "6M" },
  { value: "1y", label: "1Y" },
  { value: "5y", label: "5Y" },
];

function normalizeTicker(value: string): string {
  const ticker = value.trim().toUpperCase();
  if (!ticker || ticker.includes(".")) {
    return ticker;
  }
  return `${ticker}.NS`;
}

function PriceChart({
  history,
  currency,
}: {
  history: HistoryResponse;
  currency: string | null;
}) {
  const bars = history.bars.filter(
    (bar) => Number.isFinite(bar.close) && bar.close > 0,
  );
  if (bars.length < 2) {
    return (
      <div className="flex h-64 items-center justify-center rounded-xl border border-dashed border-white/10 px-6 text-center text-sm text-slate-500">
        Price history is unavailable or has too few observations to draw a chart.
      </div>
    );
  }

  const width = 900;
  const height = 270;
  const padX = 12;
  const padY = 18;
  const values = bars.map((bar) => bar.close);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || max * 0.02 || 1;
  const points = values.map((value, index) => {
    const x = padX + (index / (values.length - 1)) * (width - padX * 2);
    const y =
      height -
      padY -
      ((value - min) / span) * (height - padY * 2);
    return [x, y] as const;
  });
  const path = points
    .map(([x, y], index) => `${index === 0 ? "M" : "L"}${x},${y}`)
    .join(" ");
  const areaPath = `${path} L${points[points.length - 1][0]},${height} L${points[0][0]},${height} Z`;
  const firstDate = new Date(bars[0].timestamp);
  const lastDate = new Date(bars[bars.length - 1].timestamp);

  return (
    <div>
      <div className="flex items-start justify-between text-xs text-slate-500">
        <span>
          High{" "}
          <strong className="ml-1 font-medium text-slate-300">
            {formatCurrency(max, currency)}
          </strong>
        </span>
        <span>
          Low{" "}
          <strong className="ml-1 font-medium text-slate-300">
            {formatCurrency(min, currency)}
          </strong>
        </span>
      </div>
      <svg
        aria-label={`${history.symbol} historical closing prices`}
        className="mt-4 h-64 w-full overflow-visible"
        preserveAspectRatio="none"
        role="img"
        viewBox={`0 0 ${width} ${height}`}
      >
        <defs>
          <linearGradient id="price-fill" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="#9ee6bf" stopOpacity="0.22" />
            <stop offset="100%" stopColor="#9ee6bf" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[0.25, 0.5, 0.75].map((fraction) => (
          <line
            key={fraction}
            x1="0"
            x2={width}
            y1={height * fraction}
            y2={height * fraction}
            stroke="#ffffff"
            strokeOpacity="0.07"
            strokeDasharray="3 7"
          />
        ))}
        <path d={areaPath} fill="url(#price-fill)" />
        <path
          d={path}
          fill="none"
          stroke="#9ee6bf"
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth="2.4"
          vectorEffect="non-scaling-stroke"
        />
        <circle
          cx={points[points.length - 1][0]}
          cy={points[points.length - 1][1]}
          r="4"
          fill="#9ee6bf"
        />
      </svg>
      <div className="mt-2 flex justify-between text-[11px] text-slate-500">
        <span>{formatDateTime(firstDate.toISOString())}</span>
        <span>{formatDateTime(lastDate.toISOString())}</span>
      </div>
    </div>
  );
}

export function MarketWorkspace() {
  const [tickerInput, setTickerInput] = useState("");
  const [ticker, setTicker] = useState("");
  const [period, setPeriod] = useState("1y");
  const [quote, setQuote] = useState<QuoteResponse | null>(null);
  const [history, setHistory] = useState<HistoryResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const requestSequence = useRef(0);

  async function loadMarketData(
    requestedTicker: string,
    requestedPeriod: string,
  ) {
    const requestId = ++requestSequence.current;
    setLoading(true);
    setErrorMessage("");
    setQuote(null);
    setHistory(null);
    try {
      const [nextQuote, nextHistory] = await Promise.all([
        getQuote(requestedTicker),
        getHistory(requestedTicker, requestedPeriod),
      ]);
      if (requestId === requestSequence.current) {
        setQuote(nextQuote);
        setHistory(nextHistory);
      }
    } catch (error) {
      if (requestId === requestSequence.current) {
        setErrorMessage(
          error instanceof Error
            ? error.message
            : "Market data could not be loaded.",
        );
      }
    } finally {
      if (requestId === requestSequence.current) {
        setLoading(false);
      }
    }
  }

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalized = normalizeTicker(tickerInput);
    if (!normalized) {
      setErrorMessage("Enter an NSE ticker to search.");
      return;
    }
    setTicker(normalized);
    void loadMarketData(normalized, period);
  }

  function changePeriod(nextPeriod: string) {
    setPeriod(nextPeriod);
    if (ticker) {
      void loadMarketData(ticker, nextPeriod);
    }
  }

  const change = quote?.change_percent ?? null;

  return (
    <div className="space-y-5">
      <section className="panel p-4 sm:p-5">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="eyebrow">MARKET COVERAGE</p>
            <h2 className="mt-1 text-lg font-semibold text-slate-100">
              Explore an NSE-listed company
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              Search a symbol to load provider-sourced quote and price history.
            </p>
          </div>
          <form
            className="flex w-full gap-2 md:max-w-md"
            onSubmit={search}
            role="search"
          >
            <label className="sr-only" htmlFor="ticker-search">
              NSE ticker symbol
            </label>
            <div className="relative min-w-0 flex-1">
              <Search
                aria-hidden="true"
                className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-500"
                size={17}
              />
              <input
                autoComplete="off"
                className="input-dark w-full pl-10 uppercase"
                id="ticker-search"
                onChange={(event) => setTickerInput(event.target.value)}
                placeholder="RELIANCE or RELIANCE.NS"
                value={tickerInput}
              />
            </div>
            <button
              aria-label={loading ? "Loading market data" : "Search market data"}
              className="button-primary"
              disabled={loading}
              type="submit"
            >
              {loading ? (
                <LoaderCircle aria-hidden="true" className="animate-spin" size={16} />
              ) : (
                <Search aria-hidden="true" size={16} />
              )}
              <span className="hidden sm:inline">
                {loading ? "Loading" : "Search"}
              </span>
            </button>
          </form>
        </div>
      </section>

      {errorMessage ? (
        <div
          aria-live="polite"
          className="flex items-start gap-3 rounded-xl border border-rose-400/20 bg-rose-400/5 p-4 text-sm text-rose-200"
          role="alert"
        >
          <AlertTriangle aria-hidden="true" className="mt-0.5 shrink-0" size={17} />
          <div>
            <p className="font-medium">Market data request failed</p>
            <p className="mt-1 text-rose-200/70">{errorMessage}</p>
          </div>
        </div>
      ) : null}

      {loading ? (
        <div className="panel flex min-h-72 items-center justify-center gap-3 text-sm text-slate-400">
          <LoaderCircle
            aria-hidden="true"
            className="animate-spin text-emerald-300"
            size={18}
          />
          Fetching quote and history from the backend…
        </div>
      ) : quote && history ? (
        <>
          <section className="panel p-5 sm:p-6">
            <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-md border border-white/10 bg-white/[0.03] px-2 py-1 font-mono text-xs font-semibold tracking-wide text-slate-200">
                    {quote.symbol}
                  </span>
                  <span className="tag-neutral">
                    Latest available close · not live
                  </span>
                </div>
                <h2 className="mt-3 text-2xl font-semibold tracking-tight text-white sm:text-3xl">
                  {quote.company.name || "Company name unavailable"}
                </h2>
                <p className="mt-1 text-sm text-slate-500">
                  {[quote.company.exchange, quote.company.sector]
                    .filter(Boolean)
                    .join(" · ") || "Company details unavailable"}
                </p>
              </div>
              <div className="text-left lg:text-right">
                <p className="text-3xl font-semibold tracking-tight text-white tabular-nums">
                  {formatCurrency(quote.price, quote.company.currency)}
                </p>
                <p
                  className={`mt-1 inline-flex items-center gap-1 text-sm tabular-nums ${
                    change === null
                      ? "text-slate-500"
                      : change >= 0
                        ? "text-emerald-300"
                        : "text-rose-300"
                  }`}
                >
                  {change === null ? null : change >= 0 ? (
                    <ArrowUpRight aria-hidden="true" size={15} />
                  ) : (
                    <ArrowDownRight aria-hidden="true" size={15} />
                  )}
                  {change === null
                    ? "Change unavailable"
                    : `${quote.change === null ? "" : formatCurrency(quote.change, quote.company.currency)} (${formatPercent(change)})`}
                </p>
              </div>
            </div>

            <div className="mt-6 grid gap-3 border-t border-white/[0.07] pt-4 sm:grid-cols-3">
              <SourceMeta
                icon={<Database aria-hidden="true" size={14} />}
                label="Data source"
                value={quote.source}
              />
              <SourceMeta
                icon={<Clock3 aria-hidden="true" size={14} />}
                label="Retrieved"
                value={formatDateTime(quote.retrieved_at)}
              />
              <SourceMeta
                icon={<Clock3 aria-hidden="true" size={14} />}
                label="Market timestamp"
                value={formatDateTime(quote.market_timestamp)}
              />
            </div>
          </section>

          <div className="grid gap-5 xl:grid-cols-[minmax(0,1.7fr)_minmax(280px,0.8fr)]">
            <section className="panel p-4 sm:p-6">
              <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="eyebrow">PRICE HISTORY</p>
                  <h3 className="mt-1 text-base font-semibold text-slate-100">
                    {history.symbol} · daily close
                  </h3>
                </div>
                <div
                  aria-label="Select historical period"
                  className="flex rounded-lg border border-white/10 bg-black/20 p-1"
                  role="group"
                >
                  {periods.map((option) => (
                    <button
                      aria-pressed={period === option.value}
                      className={`rounded-md px-2.5 py-1.5 text-[11px] font-semibold transition-colors ${
                        period === option.value
                          ? "bg-emerald-300/15 text-emerald-200"
                          : "text-slate-500 hover:text-slate-200"
                      }`}
                      key={option.value}
                      onClick={() => changePeriod(option.value)}
                      type="button"
                    >
                      {option.label}
                    </button>
                  ))}
                </div>
              </div>
              <PriceChart
                currency={quote.company.currency}
                history={history}
              />
              <p className="mt-4 text-[11px] leading-5 text-slate-500">
                Source: {history.source}. Period: {history.period}, interval:{" "}
                {history.interval}. Retrieved {formatDateTime(history.retrieved_at)}.
                Historical prices are not a live quote or a forecast.
              </p>
              <DataQualityNote warnings={history.data_quality.warnings} />
            </section>

            <section className="panel p-5">
              <div className="flex items-center gap-2">
                <BarChart3 aria-hidden="true" className="text-emerald-200" size={17} />
                <div>
                  <p className="eyebrow">QUANTITATIVE SNAPSHOT</p>
                  <h3 className="mt-1 text-base font-semibold text-slate-100">
                    Metrics not exposed
                  </h3>
                </div>
              </div>
              <p className="mt-4 text-sm leading-6 text-slate-400">
                The connected API currently has no quantitative-analysis
                endpoint. Returns, moving averages, RSI, volatility, beta, and
                Sharpe are not shown here rather than estimated in the browser.
              </p>
              <div className="mt-5 space-y-3">
                {["Returns & moving averages", "RSI & MACD", "Volatility & drawdown", "Beta & Sharpe"].map(
                  (label) => (
                    <div
                      className="flex items-center justify-between border-t border-white/[0.06] pt-3 text-xs"
                      key={label}
                    >
                      <span className="text-slate-400">{label}</span>
                      <span className="text-slate-600">Unavailable</span>
                    </div>
                  ),
                )}
              </div>
            </section>
          </div>

          <div className="grid gap-4 md:grid-cols-3">
            <MiniMetric
              label="Observations"
              value={history.bars.length.toLocaleString("en-IN")}
              detail="Provider-returned daily bars"
            />
            <MiniMetric
              label="Latest market timestamp"
              value={formatDateTime(history.market_timestamp)}
              detail="Timestamp supplied by the market data provider"
            />
            <MiniMetric
              label="Data quality"
              value={
                history.data_quality.missing_data
                  ? "Incomplete"
                  : "No missing fields flagged"
              }
              detail={
                history.data_quality.missing_fields.length
                  ? `Missing: ${history.data_quality.missing_fields.join(", ")}`
                  : "Provider quality checks"
              }
            />
          </div>
        </>
      ) : !ticker ? (
        <section className="panel flex min-h-80 flex-col items-center justify-center px-6 py-12 text-center">
          <div className="flex size-12 items-center justify-center rounded-2xl border border-emerald-300/15 bg-emerald-300/[0.06] text-emerald-200">
            <Sparkles aria-hidden="true" size={21} />
          </div>
          <h3 className="mt-5 text-lg font-semibold text-slate-100">
            Start with a company symbol
          </h3>
          <p className="mt-2 max-w-md text-sm leading-6 text-slate-500">
            Enter a company ticker such as RELIANCE or RELIANCE.NS. SENTINEL
            will request the latest available close and historical data from
            the configured backend provider.
          </p>
          <p className="mt-4 text-xs text-slate-600">
            Provider data can be delayed, incomplete, or unavailable.
          </p>
        </section>
      ) : null}
    </div>
  );
}

function SourceMeta({
  icon,
  label,
  value,
}: {
  icon: ReactNode;
  label: string;
  value: string;
}) {
  return (
    <div className="min-w-0">
      <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-600">
        {icon}
        {label}
      </p>
      <p className="mt-1 break-words text-xs text-slate-300">{value}</p>
    </div>
  );
}

function MiniMetric({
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
      <p className="mt-2 break-words text-sm font-medium text-slate-200">{value}</p>
      <p className="mt-1 text-xs leading-5 text-slate-600">{detail}</p>
    </section>
  );
}

function DataQualityNote({ warnings }: { warnings: string[] }) {
  if (warnings.length === 0) {
    return null;
  }
  return (
    <div className="mt-4 rounded-lg border border-amber-300/15 bg-amber-300/[0.04] p-3">
      <p className="flex items-center gap-2 text-xs font-semibold text-amber-100">
        <AlertTriangle aria-hidden="true" size={14} />
        Provider data quality notes
      </p>
      <ul className="mt-2 space-y-1">
        {warnings.map((warning) => (
          <li className="text-xs leading-5 text-amber-100/60" key={warning}>
            {warning}
          </li>
        ))}
      </ul>
    </div>
  );
}

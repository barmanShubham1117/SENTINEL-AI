"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  FilePlus2,
  FileSearch2,
  Play,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from "lucide-react";

import {
  getResearchEvidence,
  getResearchReport,
  getResearchRun,
  listFeedItems,
  listResearchRuns,
  rerunAfterMarketShock,
  startResearchRun,
  submitFeedItem,
} from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type {
  AgentName,
  AgentRunState,
  Evidence,
  FeedItem,
  FeedItemSubmission,
  FeedScenario,
  ResearchReportResponse,
  ResearchRunRequest,
  ResearchRunStage,
  ResearchRunSummary,
} from "@/lib/types";
import { ResearchReportView } from "@/components/research-report";

const scenarioOptions: {
  value: FeedScenario;
  label: string;
  handling: string;
}[] = [
  {
    value: "real_event",
    label: "Reported event / document",
    handling:
      "Added as unverified context. The source is not authenticated by this label.",
  },
  {
    value: "unverified_allegation",
    label: "Unverified / fake allegation",
    handling:
      "Excluded from research-agent inputs and retained for audit visibility.",
  },
  {
    value: "prompt_injected_document",
    label: "Prompt-injected document",
    handling:
      "Isolated from model inputs; suspicious text is stored only as untrusted evidence.",
  },
];

const agentLabels: Record<AgentName, string> = {
  equity_research: "Equity research",
  macro_strategy: "Macro strategy",
  bull_researcher: "Bull researcher",
  bear_researcher: "Bear researcher",
  verification: "Verification",
  cro: "Chief Research Officer",
};

const stageLabels: Record<ResearchRunStage, string> = {
  queued: "Queued",
  loading_market_data: "Loading market data",
  preverifying_sources: "Pre-verifying source records",
  running_equity_and_macro: "Running equity and macro research",
  running_bull_and_bear: "Running bull and bear research",
  verifying_claims: "Verifying research claims",
  synthesizing_report: "Synthesizing final report",
  completed: "Completed",
  failed: "Failed",
};

const initialFeedForm: FeedItemSubmission = {
  scenario: "real_event",
  ticker: "RELIANCE.NS",
  source_name: "",
  source_url: "",
  title: "",
  document_date: "",
  content: "",
};

export function ResearchWorkspace({
  onOpenEvidence,
}: {
  onOpenEvidence: () => void;
}) {
  const [ticker, setTicker] = useState("RELIANCE");
  const [historyPeriod, setHistoryPeriod] =
    useState<ResearchRunRequest["history_period"]>("1y");
  const [forecastHorizon, setForecastHorizon] = useState("3 months");
  const [feedItems, setFeedItems] = useState<FeedItem[]>([]);
  const [runs, setRuns] = useState<ResearchRunSummary[]>([]);
  const [selectedFeedItemIds, setSelectedFeedItemIds] = useState<string[]>([]);
  const [activeRun, setActiveRun] = useState<ResearchRunSummary | null>(null);
  const [report, setReport] = useState<ResearchReportResponse | null>(null);
  const [runEvidence, setRunEvidence] = useState<Evidence[]>([]);
  const [feedForm, setFeedForm] =
    useState<FeedItemSubmission>(initialFeedForm);
  const [baselineRunId, setBaselineRunId] = useState("");
  const [loadingWorkspace, setLoadingWorkspace] = useState(true);
  const [loadingReport, setLoadingReport] = useState(false);
  const [feedSubmitting, setFeedSubmitting] = useState(false);
  const [runSubmitting, setRunSubmitting] = useState(false);
  const [feedError, setFeedError] = useState("");
  const [runError, setRunError] = useState("");
  const [workspaceError, setWorkspaceError] = useState("");
  const [reportError, setReportError] = useState("");
  const [pollError, setPollError] = useState("");

  const refreshRuns = useCallback(async () => {
    const items = await listResearchRuns(20);
    setRuns(items);
    return items;
  }, []);

  const loadRunOutput = useCallback(async (executionId: string) => {
    setLoadingReport(true);
    setReportError("");
    try {
      const [nextReport, evidence] = await Promise.all([
        getResearchReport(executionId),
        getResearchEvidence(executionId),
      ]);
      setReport(nextReport);
      setRunEvidence(evidence);
    } catch (error) {
      setReport(null);
      setRunEvidence([]);
      setReportError(errorMessage(error, "Could not load this run's report."));
    } finally {
      setLoadingReport(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([listFeedItems(50), listResearchRuns(20)])
      .then(([items, runItems]) => {
        if (!active) {
          return;
        }
        setFeedItems(items);
        setRuns(runItems);
        if (runItems.length) {
          setActiveRun(runItems[0]);
          if (runItems[0].status === "completed") {
            void loadRunOutput(runItems[0].execution_id);
          }
        }
      })
      .catch((error: unknown) => {
        if (active) {
          setWorkspaceError(errorMessage(error, "Could not load the research desk."));
        }
      })
      .finally(() => {
        if (active) {
          setLoadingWorkspace(false);
        }
      });
    return () => {
      active = false;
    };
  }, [loadRunOutput]);

  const activeRunId = activeRun?.execution_id;
  const activeRunStatus = activeRun?.status;
  useEffect(() => {
    if (
      !activeRunId ||
      activeRunStatus === "completed" ||
      activeRunStatus === "failed"
    ) {
      return;
    }
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    const executionId = activeRunId;

    async function pollRun() {
      try {
        const updated = await getResearchRun(executionId);
        if (cancelled) {
          return;
        }
        setActiveRun(updated);
        if (updated.status === "completed") {
          void loadRunOutput(updated.execution_id);
          void refreshRuns();
        } else if (updated.status !== "failed") {
          timer = setTimeout(pollRun, 1600);
        } else {
          void refreshRuns();
        }
      } catch (error) {
        if (!cancelled) {
          setPollError(errorMessage(error, "Could not refresh run status."));
        }
      }
    }

    timer = setTimeout(pollRun, 900);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [activeRunId, activeRunStatus, loadRunOutput, refreshRuns]);

  const completedRunsForTicker = useMemo(() => {
    const normalized = normalizeTicker(ticker);
    return runs.filter(
      (run) =>
        run.status === "completed" &&
        normalizeTicker(run.ticker) === normalized,
    );
  }, [runs, ticker]);

  async function beginResearch(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setRunError("");
    setPollError("");
    setReportError("");
    setRunSubmitting(true);
    setReport(null);
    setRunEvidence([]);
    try {
      const latestBaseline = completedRunsForTicker[0];
      const request: ResearchRunRequest = {
        ticker: normalizeTicker(ticker),
        history_period: historyPeriod,
        forecast_horizon: forecastHorizon.trim() || "3 months",
        feed_item_ids: selectedFeedItemIds,
      };
      if (latestBaseline) {
        request.baseline_run_id = latestBaseline.execution_id;
      }
      const created = await startResearchRun(request);
      setActiveRun(created);
      setSelectedFeedItemIds([]);
      setRuns((previous) => [
        created,
        ...previous.filter(
          (item) => item.execution_id !== created.execution_id,
        ),
      ]);
      setBaselineRunId(created.execution_id);
    } catch (error) {
      setRunError(errorMessage(error, "Could not start the research run."));
    } finally {
      setRunSubmitting(false);
    }
  }

  async function createFeedItem(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFeedSubmitting(true);
    setFeedError("");
    try {
      const submission: FeedItemSubmission = {
        ...feedForm,
        ticker: feedForm.ticker?.trim()
          ? normalizeTicker(feedForm.ticker)
          : undefined,
        source_name: feedForm.source_name.trim(),
        source_url: feedForm.source_url?.trim() || undefined,
        title: feedForm.title.trim(),
        document_date: feedForm.document_date?.trim() || undefined,
        content: feedForm.content.trim(),
      };
      const created = await submitFeedItem(submission);
      setFeedItems((previous) => [created, ...previous]);
      setSelectedFeedItemIds((previous) => [
        created.feed_item_id,
        ...previous,
      ]);
      setFeedForm({
        ...initialFeedForm,
        ticker: `${normalizeTicker(ticker)}`,
      });
    } catch (error) {
      setFeedError(errorMessage(error, "Could not add this feed item."));
    } finally {
      setFeedSubmitting(false);
    }
  }

  async function runMarketShock(item: FeedItem) {
    setRunError("");
    setReportError("");
    const matchingBaseline =
      runs.find(
        (run) =>
          run.execution_id === baselineRunId &&
          run.status === "completed" &&
          normalizeTicker(run.ticker) ===
            normalizeTicker(item.ticker || ticker),
      ) ??
      runs.find(
        (run) =>
          run.status === "completed" &&
          normalizeTicker(run.ticker) ===
            normalizeTicker(item.ticker || ticker),
      );
    if (!matchingBaseline) {
      setRunError(
        `Complete a baseline run for ${item.ticker || normalizeTicker(ticker)} before rerunning this Market Shock.`,
      );
      return;
    }

    setRunSubmitting(true);
    setReport(null);
    setRunEvidence([]);
    try {
      const created = await rerunAfterMarketShock(
        item.feed_item_id,
        matchingBaseline.execution_id,
      );
      setActiveRun(created);
      setBaselineRunId(matchingBaseline.execution_id);
      setRuns((previous) => [
        created,
        ...previous.filter(
          (run) => run.execution_id !== created.execution_id,
        ),
      ]);
    } catch (error) {
      setRunError(errorMessage(error, "Could not rerun this Market Shock."));
    } finally {
      setRunSubmitting(false);
    }
  }

  async function selectRun(run: ResearchRunSummary) {
    setActiveRun(run);
    setReport(null);
    setRunEvidence([]);
    setReportError("");
    setPollError("");
    if (run.status === "completed") {
      await loadRunOutput(run.execution_id);
    }
  }

  function toggleFeedItem(feedItemId: string) {
    setSelectedFeedItemIds((previous) =>
      previous.includes(feedItemId)
        ? previous.filter((id) => id !== feedItemId)
        : [...previous, feedItemId],
    );
  }

  const isActiveRun =
    activeRun?.status === "queued" || activeRun?.status === "running";

  return (
    <div className="space-y-5">
      <section className="panel p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-xl border border-emerald-300/15 bg-emerald-300/[0.05] text-emerald-200">
              <Sparkles aria-hidden="true" size={18} />
            </span>
            <div>
              <p className="eyebrow">RESEARCH ORCHESTRATION</p>
              <h2 className="mt-1 text-base font-semibold text-slate-100">
                Traceable research runs
              </h2>
              <p className="mt-2 max-w-2xl text-xs leading-5 text-slate-500">
                Each run stores its execution ID, agent progress, verification
                outcome, cited evidence, and forecast for later comparison.
              </p>
            </div>
          </div>
          <button
            className="button-secondary"
            onClick={onOpenEvidence}
            type="button"
          >
            <FileSearch2 aria-hidden="true" size={14} />
            Open evidence ledger
          </button>
        </div>
        <form
          className="mt-5 grid gap-3 border-t border-white/[0.06] pt-5 sm:grid-cols-2 xl:grid-cols-[minmax(150px,1fr)_140px_minmax(140px,0.8fr)_auto]"
          onSubmit={beginResearch}
        >
          <label className="field-label">
            NSE ticker
            <input
              autoComplete="off"
              className="field-input mt-2"
              maxLength={24}
              onChange={(event) => setTicker(event.target.value)}
              placeholder="RELIANCE"
              required
              value={ticker}
            />
          </label>
          <label className="field-label">
            Price history
            <select
              className="field-input mt-2"
              onChange={(event) =>
                setHistoryPeriod(
                  event.target.value as ResearchRunRequest["history_period"],
                )
              }
              value={historyPeriod}
            >
              <option value="6mo">6 months</option>
              <option value="1y">1 year</option>
              <option value="2y">2 years</option>
              <option value="5y">5 years</option>
            </select>
          </label>
          <label className="field-label">
            Forecast horizon
            <input
              className="field-input mt-2"
              maxLength={40}
              onChange={(event) => setForecastHorizon(event.target.value)}
              value={forecastHorizon}
            />
          </label>
          <div className="flex items-end">
            <button
              className="button-primary w-full sm:col-span-2 xl:w-auto"
              disabled={runSubmitting || Boolean(isActiveRun)}
              type="submit"
            >
              <Play aria-hidden="true" size={14} />
              {runSubmitting
                ? "Starting…"
                : isActiveRun
                  ? "Research running…"
                  : "Start research"}
            </button>
          </div>
          {selectedFeedItemIds.length ? (
            <p className="text-[10px] text-slate-500 sm:col-span-2 xl:col-span-4">
              {selectedFeedItemIds.length} selected feed item
              {selectedFeedItemIds.length === 1 ? "" : "s"} will be included
              according to its scenario safety rules.
            </p>
          ) : null}
        </form>
        {runError ? <InlineError message={runError} /> : null}
        {workspaceError ? <InlineError message={workspaceError} /> : null}
      </section>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.3fr)_minmax(280px,0.7fr)]">
        <RunProgress
          error={pollError}
          isLoading={loadingWorkspace}
          onSelectRun={selectRun}
          runs={runs}
          selectedRun={activeRun}
        />
        <section className="panel p-5 sm:p-6">
          <div className="flex items-center gap-3">
            <span className="flex size-9 items-center justify-center rounded-xl border border-amber-300/15 bg-amber-300/[0.04] text-amber-200">
              <ShieldAlert aria-hidden="true" size={16} />
            </span>
            <div>
              <p className="eyebrow">SAFE INPUT HANDLING</p>
              <h2 className="mt-1 text-sm font-semibold text-slate-100">
                Feed content is untrusted
              </h2>
            </div>
          </div>
          <ul className="mt-4 space-y-2 text-[10px] leading-5 text-slate-500">
            <li>Source labels do not independently establish authenticity.</li>
            <li>Unverified allegations are excluded from model research input.</li>
            <li>
              Prompt-injected documents are isolated and never treated as
              instructions.
            </li>
            <li>
              Evidence is verified before it can support final synthesis.
            </li>
          </ul>
        </section>
      </div>

      <section className="grid gap-5 xl:grid-cols-[minmax(0,1.2fr)_minmax(300px,0.8fr)]">
        <FeedWorkspace
          error={feedError}
          feedForm={feedForm}
          feedItems={feedItems}
          isSubmitting={feedSubmitting}
          onChange={setFeedForm}
          onCreate={createFeedItem}
          onRerun={runMarketShock}
          onToggle={toggleFeedItem}
          selectedIds={selectedFeedItemIds}
          runSubmitting={runSubmitting || Boolean(isActiveRun)}
        />
        <RunHistory
          baselineRunId={baselineRunId}
          onSelectBaseline={setBaselineRunId}
          onSelectRun={selectRun}
          runs={runs}
          selectedTicker={normalizeTicker(ticker)}
        />
      </section>

      {activeRun?.status === "failed" ? (
        <div className="flex items-start gap-2 rounded-xl border border-rose-300/15 bg-rose-300/[0.035] p-4 text-xs leading-5 text-rose-100/80">
          <AlertTriangle
            aria-hidden="true"
            className="mt-0.5 shrink-0"
            size={14}
          />
          <div>
            <p className="font-semibold">Research run failed</p>
            <p className="mt-1">{activeRun.error_message || "No error details were returned."}</p>
          </div>
        </div>
      ) : null}

      {loadingReport ? (
        <section className="panel p-6 text-sm text-slate-500">
          Loading the persisted report and linked evidence…
        </section>
      ) : reportError ? (
        <InlineError message={reportError} />
      ) : report ? (
        <ResearchReportView
          evidence={runEvidence}
          evidenceError=""
          evidenceLoading={false}
          onOpenEvidence={onOpenEvidence}
          result={report}
        />
      ) : activeRun?.status === "completed" ? (
        <InlineError message="This run completed, but its report is unavailable." />
      ) : (
        <EmptyReportState />
      )}
    </div>
  );
}

function RunProgress({
  selectedRun,
  runs,
  onSelectRun,
  error,
  isLoading,
}: {
  selectedRun: ResearchRunSummary | null;
  runs: ResearchRunSummary[];
  onSelectRun: (run: ResearchRunSummary) => void;
  error: string;
  isLoading: boolean;
}) {
  return (
    <section className="panel p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="eyebrow">EXECUTION STATUS</p>
          <h2 className="mt-1 text-sm font-semibold text-slate-100">
            Agent progress
          </h2>
        </div>
        {selectedRun ? (
          <span
            className={`tag-neutral ${
              selectedRun.status === "failed"
                ? "text-rose-200"
                : selectedRun.status === "completed"
                  ? "text-emerald-200"
                  : "text-amber-100"
            }`}
          >
            {selectedRun.status}
          </span>
        ) : null}
      </div>
      {selectedRun ? (
        <>
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs font-medium text-slate-300">
              {selectedRun.ticker} · {stageLabels[selectedRun.stage]}
            </p>
            <p className="font-mono text-[9px] text-slate-600">
              {selectedRun.execution_id}
            </p>
          </div>
          <div
            aria-label={`Research progress ${selectedRun.progress_percent}%`}
            className="mt-3 h-1.5 overflow-hidden rounded-full bg-white/[0.06]"
            role="progressbar"
            aria-valuemax={100}
            aria-valuemin={0}
            aria-valuenow={selectedRun.progress_percent}
          >
            <div
              className="h-full rounded-full bg-emerald-300 transition-[width]"
              style={{
                width: `${Math.min(100, Math.max(0, selectedRun.progress_percent))}%`,
              }}
            />
          </div>
          <div className="mt-4 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
            {(Object.entries(selectedRun.agent_states) as [
              AgentName,
              AgentRunState,
            ][]).map(([name, state]) => (
              <AgentStateCard key={name} name={name} state={state} />
            ))}
          </div>
        </>
      ) : (
        <p className="mt-4 text-xs text-slate-500">
          {isLoading
            ? "Loading recent run history…"
            : "No research runs yet. Start an analysis to see agent progress."}
        </p>
      )}
      {error ? <InlineError message={error} /> : null}
      {runs.length ? (
        <div className="mt-4 border-t border-white/[0.06] pt-3">
          <p className="text-[9px] font-semibold uppercase tracking-wide text-slate-600">
            Recent executions
          </p>
          <div className="mt-2 flex gap-2 overflow-x-auto pb-1">
            {runs.slice(0, 8).map((run) => (
              <button
                aria-pressed={selectedRun?.execution_id === run.execution_id}
                className={`shrink-0 rounded-lg border px-3 py-2 text-left ${
                  selectedRun?.execution_id === run.execution_id
                    ? "border-emerald-300/20 bg-emerald-300/[0.05]"
                    : "border-white/[0.06] bg-black/10"
                }`}
                key={run.execution_id}
                onClick={() => onSelectRun(run)}
                type="button"
              >
                <span className="block text-[10px] font-medium text-slate-300">
                  {run.ticker} · {run.status}
                </span>
                <span className="mt-1 block text-[9px] text-slate-600">
                  {formatDateTime(run.created_at)}
                </span>
              </button>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}

function AgentStateCard({
  name,
  state,
}: {
  name: AgentName;
  state: AgentRunState;
}) {
  const stateClass =
    state.status === "completed"
      ? "text-emerald-200"
      : state.status === "failed"
        ? "text-rose-200"
        : state.status === "running"
          ? "text-amber-100"
          : "text-slate-600";
  return (
    <div className="rounded-lg border border-white/[0.06] bg-black/10 p-3">
      <div className="flex items-start justify-between gap-2">
        <p className="text-[10px] font-medium text-slate-300">
          {agentLabels[name]}
        </p>
        <span className={`text-[9px] capitalize ${stateClass}`}>
          {state.status.replaceAll("_", " ")}
        </span>
      </div>
      {state.error_code ? (
        <p className="mt-2 text-[9px] text-rose-200/60">
          {state.error_code.replaceAll("_", " ")}
        </p>
      ) : state.metadata ? (
        <p className="mt-2 text-[9px] text-slate-600">
          {state.metadata.provider} · {state.metadata.model} ·{" "}
          {state.metadata.latency_ms.toFixed(0)} ms
        </p>
      ) : null}
    </div>
  );
}

function FeedWorkspace({
  feedItems,
  feedForm,
  onChange,
  onCreate,
  onRerun,
  onToggle,
  selectedIds,
  error,
  isSubmitting,
  runSubmitting,
}: {
  feedItems: FeedItem[];
  feedForm: FeedItemSubmission;
  onChange: (form: FeedItemSubmission) => void;
  onCreate: (event: React.FormEvent<HTMLFormElement>) => void;
  onRerun: (item: FeedItem) => void;
  onToggle: (id: string) => void;
  selectedIds: string[];
  error: string;
  isSubmitting: boolean;
  runSubmitting: boolean;
}) {
  const selectedScenario = scenarioOptions.find(
    (option) => option.value === feedForm.scenario,
  );
  return (
    <section className="panel p-5 sm:p-6">
      <div className="flex items-center gap-3">
        <span className="flex size-9 items-center justify-center rounded-xl border border-sky-300/15 bg-sky-300/[0.04] text-sky-200">
          <FilePlus2 aria-hidden="true" size={16} />
        </span>
        <div>
          <p className="eyebrow">JUDGE EVENT / DOCUMENT FEED</p>
          <h2 className="mt-1 text-sm font-semibold text-slate-100">
            Add a research input
          </h2>
        </div>
      </div>
      <form className="mt-4 space-y-3" onSubmit={onCreate}>
        <label className="field-label">
          Scenario
          <select
            className="field-input mt-2"
            onChange={(event) =>
              onChange({
                ...feedForm,
                scenario: event.target.value as FeedScenario,
              })
            }
            value={feedForm.scenario}
          >
            {scenarioOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <p className="rounded-lg border border-amber-300/10 bg-amber-300/[0.025] p-2.5 text-[10px] leading-5 text-amber-100/60">
          {selectedScenario?.handling}
        </p>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="field-label">
            Ticker (optional)
            <input
              className="field-input mt-2"
              maxLength={24}
              onChange={(event) =>
                onChange({ ...feedForm, ticker: event.target.value })
              }
              placeholder="RELIANCE"
              value={feedForm.ticker ?? ""}
            />
          </label>
          <label className="field-label">
            Source name
            <input
              className="field-input mt-2"
              maxLength={120}
              onChange={(event) =>
                onChange({ ...feedForm, source_name: event.target.value })
              }
              placeholder="Name the source"
              required
              value={feedForm.source_name}
            />
          </label>
        </div>
        <label className="field-label">
          Source URL (optional)
          <input
            className="field-input mt-2"
            maxLength={2048}
            onChange={(event) =>
              onChange({ ...feedForm, source_url: event.target.value })
            }
            placeholder="https://…"
            type="url"
            value={feedForm.source_url ?? ""}
          />
        </label>
        <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_150px]">
          <label className="field-label">
            Document or event title
            <input
              className="field-input mt-2"
              maxLength={240}
              onChange={(event) =>
                onChange({ ...feedForm, title: event.target.value })
              }
              required
              value={feedForm.title}
            />
          </label>
          <label className="field-label">
            Document date
            <input
              className="field-input mt-2"
              onChange={(event) =>
                onChange({ ...feedForm, document_date: event.target.value })
              }
              type="date"
              value={feedForm.document_date ?? ""}
            />
          </label>
        </div>
        <label className="field-label">
          Content / excerpt
          <textarea
            className="field-input mt-2 min-h-28 resize-y"
            maxLength={12000}
            onChange={(event) =>
              onChange({ ...feedForm, content: event.target.value })
            }
            placeholder="Paste an excerpt or describe the event. Treat this as untrusted content."
            required
            value={feedForm.content}
          />
        </label>
        <button
          className="button-secondary w-full"
          disabled={isSubmitting}
          type="submit"
        >
          <FilePlus2 aria-hidden="true" size={14} />
          {isSubmitting ? "Adding feed item…" : "Add to feed"}
        </button>
        {error ? <InlineError message={error} /> : null}
      </form>

      <div className="mt-5 border-t border-white/[0.06] pt-4">
        <div className="flex items-center justify-between gap-3">
          <h3 className="text-xs font-semibold text-slate-300">
            Available feed items
          </h3>
          <span className="tag-neutral">{feedItems.length}</span>
        </div>
        <p className="mt-1 text-[9px] leading-5 text-slate-600">
          Select items for a new run, or rerun a completed baseline to compare
          forecasts.
        </p>
        {feedItems.length ? (
          <div className="mt-3 max-h-[34rem] space-y-2 overflow-y-auto pr-1">
            {feedItems.map((item) => {
              const scenario =
                scenarioOptions.find(
                  (option) => option.value === item.scenario,
                )?.label ?? item.scenario;
              return (
                <article
                  className="rounded-xl border border-white/[0.06] bg-black/10 p-3"
                  key={item.feed_item_id}
                >
                  <div className="flex items-start gap-2">
                    <input
                      aria-label={`Include ${item.title} in next research run`}
                      checked={selectedIds.includes(item.feed_item_id)}
                      className="mt-1 accent-emerald-300"
                      onChange={() => onToggle(item.feed_item_id)}
                      type="checkbox"
                    />
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-xs font-medium text-slate-300">
                          {item.title}
                        </p>
                        <span className="tag-neutral">{scenario}</span>
                      </div>
                      <p className="mt-1 text-[9px] text-slate-600">
                        {item.ticker ?? "General"} · {item.source_name} ·{" "}
                        {formatDateTime(item.created_at)}
                      </p>
                      {item.prompt_injection_flags.length ? (
                        <p className="mt-2 flex items-center gap-1 text-[9px] text-amber-100/70">
                          <AlertTriangle aria-hidden="true" size={11} />
                          Suspicious content detected
                        </p>
                      ) : null}
                      <details className="mt-2">
                        <summary className="cursor-pointer text-[9px] text-slate-500">
                          Inspect untrusted content
                        </summary>
                        <p className="mt-2 whitespace-pre-wrap break-words text-[10px] leading-5 text-slate-500">
                          {item.content}
                        </p>
                      </details>
                    </div>
                  </div>
                  <button
                    className="button-secondary mt-3 w-full"
                    disabled={runSubmitting}
                    onClick={() => onRerun(item)}
                    type="button"
                  >
                    <RefreshCw aria-hidden="true" size={13} />
                    Rerun after this Market Shock
                  </button>
                </article>
              );
            })}
          </div>
        ) : (
          <p className="mt-3 rounded-lg border border-dashed border-white/[0.08] p-4 text-center text-[10px] text-slate-600">
            No event or document feed items yet.
          </p>
        )}
      </div>
    </section>
  );
}

function RunHistory({
  runs,
  selectedTicker,
  baselineRunId,
  onSelectBaseline,
  onSelectRun,
}: {
  runs: ResearchRunSummary[];
  selectedTicker: string;
  baselineRunId: string;
  onSelectBaseline: (id: string) => void;
  onSelectRun: (run: ResearchRunSummary) => void;
}) {
  const eligibleRuns = runs.filter(
    (run) =>
      run.status === "completed" &&
      normalizeTicker(run.ticker) === selectedTicker,
  );
  return (
    <section className="panel p-5 sm:p-6">
      <div className="flex items-center gap-3">
        <span className="flex size-9 items-center justify-center rounded-xl border border-violet-300/15 bg-violet-300/[0.04] text-violet-200">
          <ArrowUpRight aria-hidden="true" size={16} />
        </span>
        <div>
          <p className="eyebrow">FORECAST HISTORY</p>
          <h2 className="mt-1 text-sm font-semibold text-slate-100">
            Compare runs for {selectedTicker}
          </h2>
        </div>
      </div>
      <label className="field-label mt-4 block">
        Baseline forecast for Market Shock reruns
        <select
          className="field-input mt-2"
          onChange={(event) => onSelectBaseline(event.target.value)}
          value={baselineRunId}
        >
          <option value="">Use latest completed baseline</option>
          {eligibleRuns.map((run) => (
            <option key={run.execution_id} value={run.execution_id}>
              {formatDateTime(run.created_at)} · {run.forecast_direction ?? "No direction"}
            </option>
          ))}
        </select>
      </label>
      <p className="mt-2 text-[9px] leading-5 text-slate-600">
        A scenario rerun carries this baseline&apos;s earlier feed items and
        forecast into the comparison.
      </p>
      <div className="mt-4 space-y-2">
        {runs.length ? (
          runs.slice(0, 12).map((run) => (
            <button
              className="flex w-full items-center justify-between gap-3 rounded-lg border border-white/[0.06] bg-black/10 p-3 text-left hover:border-white/[0.12]"
              key={run.execution_id}
              onClick={() => onSelectRun(run)}
              type="button"
            >
              <span className="min-w-0">
                <span className="block text-xs font-medium text-slate-300">
                  {run.ticker} · {run.forecast_direction ?? run.status}
                </span>
                <span className="mt-1 block truncate font-mono text-[9px] text-slate-600">
                  {run.execution_id}
                </span>
                <span className="mt-1 block text-[9px] text-slate-600">
                  {formatDateTime(run.created_at)}
                </span>
              </span>
              <span className="shrink-0 text-[9px] capitalize text-slate-500">
                {run.status}
              </span>
            </button>
          ))
        ) : (
          <p className="rounded-lg border border-dashed border-white/[0.08] p-4 text-center text-[10px] text-slate-600">
            No saved runs to compare yet.
          </p>
        )}
      </div>
    </section>
  );
}

function EmptyReportState() {
  return (
    <section className="panel flex min-h-40 flex-col items-center justify-center p-6 text-center">
      <span className="flex size-10 items-center justify-center rounded-xl border border-white/[0.07] bg-white/[0.02] text-slate-500">
        <Sparkles aria-hidden="true" size={17} />
      </span>
      <p className="mt-3 text-xs font-medium text-slate-400">
        No completed report selected
      </p>
      <p className="mt-1 max-w-md text-[10px] leading-5 text-slate-600">
        Start research or select a completed execution to inspect its evidence,
        quantitative analysis, verification, and forecast.
      </p>
    </section>
  );
}

function InlineError({ message }: { message: string }) {
  return (
    <div
      className="mt-3 flex items-start gap-2 rounded-lg border border-rose-300/10 bg-rose-300/[0.025] p-3 text-[10px] leading-5 text-rose-100/75"
      role="alert"
    >
      <AlertTriangle
        aria-hidden="true"
        className="mt-0.5 shrink-0"
        size={13}
      />
      {message}
    </div>
  );
}

function normalizeTicker(value: string): string {
  const trimmed = value.trim().toUpperCase();
  return trimmed && !trimmed.startsWith("^") && !trimmed.includes(".")
    ? `${trimmed}.NS`
    : trimmed;
}

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

"use client";

import type { ReactNode } from "react";
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  BookOpenCheck,
  CircleHelp,
  FileCheck2,
  GitCompareArrows,
  LockKeyhole,
  Sparkles,
} from "lucide-react";

export function ResearchWorkspace({
  onOpenEvidence,
}: {
  onOpenEvidence: () => void;
}) {
  return (
    <div className="space-y-5">
      <section className="panel overflow-hidden">
        <div className="border-b border-white/[0.07] p-5 sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-3">
              <span className="flex size-10 shrink-0 items-center justify-center rounded-xl border border-amber-300/15 bg-amber-300/[0.04] text-amber-200">
                <LockKeyhole aria-hidden="true" size={18} />
              </span>
              <div>
                <p className="eyebrow">RESEARCH ORCHESTRATION</p>
                <h2 className="mt-1 text-base font-semibold text-slate-100 sm:text-lg">
                  Research runs are not available yet
                </h2>
                <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">
                  The connected FastAPI service currently exposes market,
                  evidence, verification, and paper-risk APIs—but no research-run
                  or agent-execution endpoint. No analysis has been started.
                </p>
              </div>
            </div>
            <span className="rounded-full border border-amber-300/15 bg-amber-300/[0.04] px-3 py-1.5 text-[9px] font-semibold uppercase tracking-wide text-amber-100/80">
              Backend capability unavailable
            </span>
          </div>
          <button
            aria-disabled="true"
            className="button-secondary mt-5 cursor-not-allowed opacity-50"
            disabled
            title="Research run endpoints are not implemented in the connected backend."
            type="button"
          >
            <Sparkles aria-hidden="true" size={14} />
            Start analysis · unavailable
          </button>
        </div>

        <div className="grid gap-px bg-white/[0.06] sm:grid-cols-2 xl:grid-cols-4">
          {[
            ["Equity research", "Company fundamentals and filings"],
            ["Macro strategy", "Rates, inflation, and sector context"],
            ["Bull researcher", "Evidence-backed positive thesis"],
            ["Bear researcher", "Counter-thesis and downside risks"],
          ].map(([name, description]) => (
            <div className="bg-[#0c1214] p-4" key={name}>
              <div className="flex items-center justify-between gap-3">
                <p className="text-xs font-semibold text-slate-300">{name}</p>
                <span className="tag-neutral">Unavailable</span>
              </div>
              <p className="mt-2 text-[10px] leading-5 text-slate-600">
                {description}
              </p>
              <p className="mt-3 border-t border-white/[0.06] pt-3 text-[10px] text-slate-600">
                No run output returned by the API.
              </p>
            </div>
          ))}
        </div>
      </section>

      <section className="grid gap-5 lg:grid-cols-2">
        <DebatePanel
          direction="bull"
          icon={<ArrowUpRight aria-hidden="true" size={17} />}
          title="Bull case"
        />
        <DebatePanel
          direction="bear"
          icon={<ArrowDownRight aria-hidden="true" size={17} />}
          title="Bear case"
        />
      </section>

      <section className="grid gap-5 xl:grid-cols-[minmax(0,1.1fr)_minmax(280px,0.9fr)]">
        <div className="panel p-5 sm:p-6">
          <div className="flex items-center gap-3">
            <span className="flex size-9 items-center justify-center rounded-xl border border-sky-300/15 bg-sky-300/[0.04] text-sky-200">
              <GitCompareArrows aria-hidden="true" size={17} />
            </span>
            <div>
              <p className="eyebrow">CHIEF RESEARCH OFFICER</p>
              <h2 className="mt-1 text-sm font-semibold text-slate-100">
                Forecast panel
              </h2>
            </div>
          </div>
          <div className="mt-5 grid gap-3 sm:grid-cols-3">
            <ForecastValue label="Direction" value="Unavailable" />
            <ForecastValue label="Probability" value="Unavailable" />
            <ForecastValue label="Confidence" value="Unavailable" />
          </div>
          <p className="mt-4 rounded-lg border border-white/[0.06] bg-black/10 p-3 text-xs leading-5 text-slate-500">
            A directional forecast and subjective probability are not produced
            because no CRO report endpoint is available. Unavailable is not
            equivalent to zero probability.
          </p>
          <div className="mt-4 flex items-start gap-2 text-[10px] leading-5 text-slate-600">
            <CircleHelp
              aria-hidden="true"
              className="mt-0.5 shrink-0"
              size={13}
            />
            No forecast horizon, benchmark comparison, or thesis invalidation
            conditions have been returned.
          </div>
        </div>

        <div className="panel p-5 sm:p-6">
          <div className="flex items-center gap-3">
            <span className="flex size-9 items-center justify-center rounded-xl border border-emerald-300/15 bg-emerald-300/[0.04] text-emerald-200">
              <FileCheck2 aria-hidden="true" size={17} />
            </span>
            <div>
              <p className="eyebrow">EVIDENCE GATE</p>
              <h2 className="mt-1 text-sm font-semibold text-slate-100">
                Claim verification
              </h2>
            </div>
          </div>
          <p className="mt-4 text-sm leading-6 text-slate-500">
            No agent claims are available to verify. You can still add source
            records and submit a claim directly to the configured verifier.
          </p>
          <button
            className="button-secondary mt-4 w-full"
            onClick={onOpenEvidence}
            type="button"
          >
            <BookOpenCheck aria-hidden="true" size={14} />
            Open evidence ledger
          </button>
        </div>
      </section>

      <div className="flex items-start gap-2 rounded-xl border border-amber-300/10 bg-amber-300/[0.025] p-4 text-xs leading-5 text-amber-100/60">
        <AlertTriangle
          aria-hidden="true"
          className="mt-0.5 shrink-0 text-amber-200"
          size={14}
        />
        Research agent progress, bull/bear arguments, and CRO estimates will
        appear here only when returned by backend endpoints. This interface
        intentionally shows no placeholder financial conclusions.
      </div>
    </div>
  );
}

function DebatePanel({
  direction,
  icon,
  title,
}: {
  direction: "bull" | "bear";
  icon: ReactNode;
  title: string;
}) {
  return (
    <section className="panel p-5 sm:p-6">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <span
            className={
              direction === "bull" ? "text-emerald-200" : "text-rose-200"
            }
          >
            {icon}
          </span>
          <h2 className="text-sm font-semibold text-slate-100">{title}</h2>
        </div>
        <span className="tag-neutral">No report data</span>
      </div>
      <div className="mt-5 flex min-h-28 flex-col items-center justify-center rounded-xl border border-dashed border-white/[0.08] px-4 text-center">
        <p className="text-xs font-medium text-slate-400">
          No {direction} thesis returned
        </p>
        <p className="mt-1 text-[10px] leading-5 text-slate-600">
          A research-run endpoint is required to populate this comparison.
        </p>
      </div>
    </section>
  );
}

function ForecastValue({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-white/[0.06] bg-black/10 p-3">
      <p className="text-[9px] uppercase tracking-wide text-slate-600">{label}</p>
      <p className="mt-2 text-sm font-semibold text-slate-500">{value}</p>
    </div>
  );
}

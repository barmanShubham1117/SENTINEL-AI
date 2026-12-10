"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  BriefcaseBusiness,
  ChartNoAxesCombined,
  FileSearch2,
  ShieldAlert,
  ShieldCheck,
  Workflow,
} from "lucide-react";

import { MarketWorkspace } from "@/components/market-workspace";
import { EvidenceWorkspace } from "@/components/evidence-workspace";
import { PortfolioWorkspace } from "@/components/portfolio-workspace";
import { RiskWorkspace } from "@/components/risk-workspace";
import { ResearchWorkspace } from "@/components/research-workspace";
import { getHealth } from "@/lib/api";
import type { HealthResponse } from "@/lib/types";

type Workspace = "overview" | "research" | "evidence" | "risk" | "portfolio";

const navigation: {
  id: Workspace;
  label: string;
  icon: typeof Activity;
}[] = [
  { id: "overview", label: "Market overview", icon: ChartNoAxesCombined },
  { id: "research", label: "Research desk", icon: Workflow },
  { id: "evidence", label: "Evidence ledger", icon: FileSearch2 },
  { id: "risk", label: "Risk analytics", icon: ShieldAlert },
  { id: "portfolio", label: "Paper portfolio", icon: BriefcaseBusiness },
];

const headings: Record<Workspace, { title: string; subtitle: string }> = {
  overview: {
    title: "Research overview",
    subtitle: "Market context and data quality at a glance.",
  },
  research: {
    title: "Research desk",
    subtitle: "Structured agent analysis and thesis review.",
  },
  evidence: {
    title: "Evidence ledger",
    subtitle: "Source records, citations, and verification outcomes.",
  },
  risk: {
    title: "Risk analytics",
    subtitle: "Portfolio exposure, historical risk, and scenarios.",
  },
  portfolio: {
    title: "Paper portfolio",
    subtitle: "A sandbox for position sizing and risk review.",
  },
};

export function Dashboard() {
  const [workspace, setWorkspace] = useState<Workspace>("overview");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState("");
  const [healthLoading, setHealthLoading] = useState(false);

  async function retryHealth() {
    setHealthLoading(true);
    setHealthError("");
    try {
      setHealth(await getHealth());
    } catch (error) {
      setHealthError(
        error instanceof Error ? error.message : "API unavailable",
      );
    } finally {
      setHealthLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    getHealth()
      .then((response) => {
        if (active) {
          setHealth(response);
          setHealthError("");
        }
      })
      .catch((error: unknown) => {
        if (active) {
          setHealthError(
            error instanceof Error ? error.message : "API unavailable",
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const heading = headings[workspace];

  return (
    <main className="min-h-screen bg-[#070b0d] text-slate-100">
      <div className="mx-auto flex min-h-screen w-full max-w-[1680px]">
        <aside className="hidden w-[248px] shrink-0 flex-col border-r border-white/[0.07] bg-[#090e10] px-4 py-5 lg:flex">
          <Link
            aria-label="SENTINEL AI overview"
            className="flex items-center gap-3 px-2 py-2"
            href="/"
          >
            <span className="flex size-9 items-center justify-center rounded-xl border border-emerald-300/20 bg-emerald-300/[0.08] text-emerald-200">
              <ShieldCheck aria-hidden="true" size={19} />
            </span>
            <span>
              <span className="block text-xs font-bold tracking-[0.19em] text-white">
                SENTINEL
              </span>
              <span className="mt-0.5 block text-[9px] tracking-[0.22em] text-slate-600">
                RESEARCH TERMINAL
              </span>
            </span>
          </Link>

          <div className="mt-10 px-3">
            <p className="eyebrow">WORKSPACE</p>
          </div>
          <nav aria-label="Main navigation" className="mt-3 space-y-1">
            {navigation.map(({ id, label, icon: Icon }) => (
              <button
                aria-current={workspace === id ? "page" : undefined}
                className={`nav-item w-full ${
                  workspace === id ? "nav-item-active" : ""
                }`}
                key={id}
                onClick={() => setWorkspace(id)}
                type="button"
              >
                <Icon aria-hidden="true" size={17} />
                <span>{label}</span>
                {id === "research" ? (
                  <span className="ml-auto rounded bg-white/[0.04] px-1.5 py-0.5 text-[9px] text-slate-600">
                    API
                  </span>
                ) : null}
              </button>
            ))}
          </nav>

          <div className="mt-auto rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
            <div className="flex items-center gap-2">
              <span
                className={`size-1.5 rounded-full ${
                  health
                    ? "bg-emerald-300"
                    : healthError
                      ? "bg-rose-300"
                      : "animate-pulse bg-amber-300"
                }`}
              />
              <p className="text-[11px] font-medium text-slate-300">
                {health ? "API connected" : healthError ? "API unavailable" : "Connecting"}
              </p>
            </div>
            <p className="mt-2 text-[10px] leading-4 text-slate-600">
              {health?.service ||
                healthError ||
                "Checking FastAPI health endpoint"}
            </p>
            {healthError ? (
              <button
              className="mt-2 text-[10px] font-medium text-emerald-200/80 hover:text-emerald-100 disabled:opacity-50"
              disabled={healthLoading}
              onClick={() => void retryHealth()}
              type="button"
              >
              {healthLoading ? "Checking…" : "Retry connection"}
              </button>
            ) : null}
            <p className="mt-3 border-t border-white/[0.06] pt-3 text-[9px] font-semibold uppercase tracking-[0.14em] text-amber-200/70">
              Research support only
            </p>
          </div>
        </aside>

        <div className="min-w-0 flex-1">
          <header className="sticky top-0 z-10 border-b border-white/[0.07] bg-[#070b0d]/90 px-4 py-4 backdrop-blur-xl sm:px-7 lg:px-10">
            <div className="flex items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-emerald-200/70">
                    SENTINEL AI
                  </span>
                  <span className="text-slate-700">/</span>
                  <span className="text-[10px] text-slate-500">
                    {heading.title}
                  </span>
                </div>
                <h1 className="mt-1 text-lg font-semibold tracking-tight text-white sm:text-xl">
                  {heading.title}
                </h1>
              </div>
              <div className="hidden items-center gap-2 rounded-full border border-white/[0.08] bg-white/[0.025] px-3 py-2 text-[10px] text-slate-400 sm:flex">
                <Activity aria-hidden="true" size={13} />
                NSE · Historical data
              </div>
            </div>
            <nav
              aria-label="Mobile navigation"
              className="mt-4 flex gap-1 overflow-x-auto pb-0.5 lg:hidden"
            >
              {navigation.map(({ id, label, icon: Icon }) => (
                <button
                  aria-current={workspace === id ? "page" : undefined}
                  className={`mobile-nav-item ${
                    workspace === id ? "mobile-nav-item-active" : ""
                  }`}
                  key={id}
                  onClick={() => setWorkspace(id)}
                  type="button"
                >
                  <Icon aria-hidden="true" size={14} />
                  {label}
                </button>
              ))}
            </nav>
          </header>

          <div className="px-4 py-6 sm:px-7 sm:py-8 lg:px-10">
            <div className="mb-5 max-w-3xl">
              <p className="text-sm leading-6 text-slate-500">
                {heading.subtitle}
              </p>
            </div>
            {workspace === "overview" ? (
              <MarketWorkspace />
            ) : workspace === "evidence" ? (
              <EvidenceWorkspace />
            ) : workspace === "risk" ? (
              <RiskWorkspace onOpenPortfolio={() => setWorkspace("portfolio")} />
            ) : workspace === "portfolio" ? (
              <PortfolioWorkspace />
            ) : (
              <ResearchWorkspace onOpenEvidence={() => setWorkspace("evidence")} />
            )}
          </div>

          <footer className="mx-4 border-t border-white/[0.06] py-5 text-[10px] leading-5 text-slate-600 sm:mx-7 lg:mx-10">
            SENTINEL AI is a research-support tool, not investment advice.
            Market data may be delayed or incomplete. Verify important claims
            with original sources.
          </footer>
        </div>
      </div>
    </main>
  );
}

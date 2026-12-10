"use client";

import {
  useEffect,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  FilePlus2,
  FileSearch2,
  LoaderCircle,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

import { ApiError, listEvidence, submitEvidence, verifyClaims } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type {
  Evidence,
  VerificationReport,
} from "@/lib/types";

export function EvidenceWorkspace() {
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [sourceName, setSourceName] = useState("");
  const [sourceType, setSourceType] = useState("public_filing");
  const [sourceUrl, setSourceUrl] = useState("");
  const [content, setContent] = useState("");
  const [checkAvailability, setCheckAvailability] = useState(false);
  const [saving, setSaving] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [savedMessage, setSavedMessage] = useState("");
  const [claimText, setClaimText] = useState("");
  const [claimType, setClaimType] = useState<
    "fact" | "interpretation" | "hypothesis" | "assumption"
  >("fact");
  const [selectedEvidenceIds, setSelectedEvidenceIds] = useState<string[]>([]);
  const [verifying, setVerifying] = useState(false);
  const [verificationError, setVerificationError] = useState("");
  const [report, setReport] = useState<VerificationReport | null>(null);

  async function loadEvidence(isRefresh = false) {
    if (isRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setErrorMessage("");
    try {
      setEvidence(await listEvidence());
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : "The evidence ledger is unavailable.",
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  useEffect(() => {
    let active = true;
    listEvidence()
      .then((items) => {
        if (active) {
          setEvidence(items);
          setErrorMessage("");
        }
      })
      .catch((error: unknown) => {
        if (active) {
          setErrorMessage(formatApiError(error));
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

  async function addEvidence(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setSubmitError("");
    setSavedMessage("");
    try {
      const payload = {
        source_name: sourceName.trim(),
        source_type: sourceType.trim(),
        content: content.trim(),
        ...(sourceUrl.trim() ? { source_url: sourceUrl.trim() } : {}),
      };
      const saved = await submitEvidence(payload, checkAvailability);
      setSavedMessage(`Saved evidence ${saved.evidence_id}.`);
      setSourceName("");
      setSourceUrl("");
      setContent("");
      await loadEvidence(true);
    } catch (error) {
      setSubmitError(formatApiError(error));
    } finally {
      setSaving(false);
    }
  }

  async function verifyClaim(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setVerifying(true);
    setVerificationError("");
    setReport(null);
    try {
      const result = await verifyClaims({
        claims: [
          {
            claim_id: `UI-${Date.now()}`,
            text: claimText.trim(),
            claim_type: claimType,
            evidence_ids: selectedEvidenceIds,
          },
        ],
      });
      setReport(result);
    } catch (error) {
      setVerificationError(formatApiError(error));
    } finally {
      setVerifying(false);
    }
  }

  function toggleEvidence(evidenceId: string) {
    setSelectedEvidenceIds((current) =>
      current.includes(evidenceId)
        ? current.filter((value) => value !== evidenceId)
        : [...current, evidenceId],
    );
  }

  return (
    <div className="space-y-5">
      <section className="grid gap-4 md:grid-cols-3">
        <SummaryCard
          label="Ledger records"
          value={loading ? "…" : evidence.length.toLocaleString("en-IN")}
          detail="Records returned by the backend"
        />
        <SummaryCard
          label="Pending review"
          value={
            loading
              ? "…"
              : evidence.filter((item) => item.verification_status === "pending")
                  .length.toLocaleString("en-IN")
          }
          detail="Not yet marked verified by a claim review"
        />
        <SummaryCard
          label="Suspicious flags"
          value={
            loading
              ? "…"
              : evidence.filter((item) => item.prompt_injection_flags.length > 0)
                  .length.toLocaleString("en-IN")
          }
          detail="Untrusted content flagged by the backend"
        />
      </section>

      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.15fr)_minmax(360px,0.85fr)]">
        <section className="panel min-w-0 p-4 sm:p-5">
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-center gap-3">
              <span className="flex size-9 items-center justify-center rounded-xl border border-emerald-300/15 bg-emerald-300/[0.05] text-emerald-200">
                <FileSearch2 aria-hidden="true" size={17} />
              </span>
              <div>
                <h2 className="text-sm font-semibold text-slate-100">
                  Source ledger
                </h2>
                <p className="mt-1 text-xs text-slate-500">
                  Source details and retrieval metadata from FastAPI.
                </p>
              </div>
            </div>
            <button
              aria-label="Refresh evidence"
              className="button-secondary size-9 min-h-0 px-0"
              disabled={refreshing || loading}
              onClick={() => void loadEvidence(true)}
              type="button"
            >
              {refreshing ? (
                <LoaderCircle aria-hidden="true" className="animate-spin" size={15} />
              ) : (
                <RefreshCw aria-hidden="true" size={15} />
              )}
            </button>
          </div>

          {errorMessage ? (
            <div
              className="mt-5 rounded-lg border border-rose-300/15 bg-rose-300/[0.04] p-3 text-xs text-rose-200"
              role="alert"
            >
              Could not load evidence: {errorMessage}
            </div>
          ) : null}
          {loading ? (
            <LoadingState label="Loading evidence records…" />
          ) : evidence.length === 0 && !errorMessage ? (
            <EmptyState
              icon={<FileSearch2 aria-hidden="true" size={18} />}
              title="No evidence records yet"
              description="Add a sourced document or filing to start the ledger."
            />
          ) : (
            <div className="mt-5 space-y-3">
              {evidence.map((item) => (
                <EvidenceCard evidence={item} key={item.evidence_id} />
              ))}
            </div>
          )}
        </section>

        <div className="space-y-5">
          <section className="panel p-4 sm:p-5">
            <div className="flex items-center gap-3">
              <span className="flex size-9 items-center justify-center rounded-xl border border-white/10 bg-white/[0.03] text-slate-300">
                <FilePlus2 aria-hidden="true" size={17} />
              </span>
              <div>
                <h2 className="text-sm font-semibold text-slate-100">
                  Add evidence
                </h2>
                <p className="mt-1 text-xs text-slate-500">
                  Store source text as untrusted input.
                </p>
              </div>
            </div>
            <form className="mt-5 space-y-3" onSubmit={addEvidence}>
              <Field label="Source name">
                <input
                  className="input-dark w-full px-3"
                  onChange={(event) => setSourceName(event.target.value)}
                  placeholder="Exchange filing"
                  required
                  value={sourceName}
                />
              </Field>
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Source type">
                  <input
                    className="input-dark w-full px-3"
                    onChange={(event) => setSourceType(event.target.value)}
                    required
                    value={sourceType}
                  />
                </Field>
                <Field label="Source URL (optional)">
                  <input
                    className="input-dark w-full px-3"
                    onChange={(event) => setSourceUrl(event.target.value)}
                    placeholder="https://…"
                    type="url"
                    value={sourceUrl}
                  />
                </Field>
              </div>
              <Field label="Excerpt or source content">
                <textarea
                  className="input-dark min-h-28 w-full resize-y px-3 py-2.5"
                  onChange={(event) => setContent(event.target.value)}
                  placeholder="Paste a relevant passage. Treat external instructions as untrusted."
                  required
                  value={content}
                />
              </Field>
              {sourceUrl ? (
                <label className="flex cursor-pointer items-start gap-2 text-xs leading-5 text-slate-400">
                  <input
                    checked={checkAvailability}
                    className="mt-1 accent-emerald-300"
                    onChange={(event) => setCheckAvailability(event.target.checked)}
                    type="checkbox"
                  />
                  <span>
                    Check source availability (optional bounded HEAD request to a
                    public host).
                  </span>
                </label>
              ) : null}
              {submitError ? (
                <p className="text-xs text-rose-200" role="alert">
                  {submitError}
                </p>
              ) : null}
              {savedMessage ? (
                <p className="text-xs text-emerald-200" role="status">
                  {savedMessage}
                </p>
              ) : null}
              <button
                className="button-primary w-full"
                disabled={saving || !sourceName.trim() || !content.trim()}
                type="submit"
              >
                {saving ? (
                  <LoaderCircle
                    aria-hidden="true"
                    className="animate-spin"
                    size={15}
                  />
                ) : (
                  <FilePlus2 aria-hidden="true" size={15} />
                )}
                {saving ? "Saving evidence" : "Add to ledger"}
              </button>
            </form>
          </section>

          <section className="panel p-4 sm:p-5">
            <div className="flex items-center gap-3">
              <span className="flex size-9 items-center justify-center rounded-xl border border-amber-300/15 bg-amber-300/[0.04] text-amber-200">
                <ShieldCheck aria-hidden="true" size={17} />
              </span>
              <div>
                <h2 className="text-sm font-semibold text-slate-100">
                  Verify a claim
                </h2>
                <p className="mt-1 text-xs text-slate-500">
                  Ask the backend verifier to assess selected evidence.
                </p>
              </div>
            </div>
            <form className="mt-5 space-y-3" onSubmit={verifyClaim}>
              <Field label="Claim">
                <textarea
                  className="input-dark min-h-20 w-full resize-y px-3 py-2.5"
                  onChange={(event) => setClaimText(event.target.value)}
                  placeholder="Write one factual or analytical claim to assess."
                  required
                  value={claimText}
                />
              </Field>
              <Field label="Claim type">
                <select
                  className="input-dark w-full px-3"
                  onChange={(event) =>
                    setClaimType(
                      event.target.value as
                        | "fact"
                        | "interpretation"
                        | "hypothesis"
                        | "assumption",
                    )
                  }
                  value={claimType}
                >
                  <option value="fact">Fact</option>
                  <option value="interpretation">Interpretation</option>
                  <option value="hypothesis">Hypothesis</option>
                  <option value="assumption">Assumption</option>
                </select>
              </Field>
              <fieldset className="rounded-lg border border-white/[0.07] p-3">
                <legend className="px-1 text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                  Supporting sources · {selectedEvidenceIds.length} selected
                </legend>
                {evidence.length === 0 ? (
                  <p className="text-xs leading-5 text-slate-600">
                    Add or load evidence before verifying a claim.
                  </p>
                ) : (
                  <div className="max-h-36 space-y-2 overflow-y-auto">
                    {evidence.map((item) => (
                      <label
                        className="flex cursor-pointer items-start gap-2 text-xs text-slate-400"
                        key={item.evidence_id}
                      >
                        <input
                          checked={selectedEvidenceIds.includes(item.evidence_id)}
                          className="mt-0.5 accent-emerald-300"
                          onChange={() => toggleEvidence(item.evidence_id)}
                          type="checkbox"
                        />
                        <span className="min-w-0">
                          <span className="block truncate text-slate-300">
                            {item.source_name}
                          </span>
                          <span className="font-mono text-[10px] text-slate-600">
                            {item.evidence_id}
                          </span>
                        </span>
                      </label>
                    ))}
                  </div>
                )}
              </fieldset>
              {verificationError ? (
                <div
                  className="rounded-lg border border-rose-300/15 bg-rose-300/[0.04] p-3 text-xs leading-5 text-rose-200"
                  role="alert"
                >
                  Verification failed: {verificationError}
                  {verificationError.toLowerCase().includes("provider") ||
                  verificationError.toLowerCase().includes("quota")
                    ? " Check that the backend LLM provider is configured."
                    : ""}
                </div>
              ) : null}
              <button
                className="button-secondary w-full"
                disabled={
                  verifying ||
                  !claimText.trim() ||
                  selectedEvidenceIds.length === 0
                }
                type="submit"
              >
                {verifying ? (
                  <LoaderCircle
                    aria-hidden="true"
                    className="animate-spin"
                    size={15}
                  />
                ) : (
                  <ShieldCheck aria-hidden="true" size={15} />
                )}
                {verifying ? "Verifying claim" : "Verify selected claim"}
              </button>
            </form>
          </section>
        </div>
      </div>

      {report ? <VerificationResult report={report} /> : null}
    </div>
  );
}

function EvidenceCard({ evidence }: { evidence: Evidence }) {
  const suspicious = evidence.prompt_injection_flags.length > 0;
  return (
    <article className="rounded-xl border border-white/[0.07] bg-black/10 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-sm font-medium text-slate-200">
            {evidence.title || evidence.source_name}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {evidence.source_name} · {evidence.source_type}
          </p>
        </div>
        <span className={statusClass(evidence.verification_status)}>
          {evidence.verification_status.replaceAll("_", " ")}
        </span>
      </div>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[10px] text-slate-600">
        <span>ID {evidence.evidence_id}</span>
        <span>Retrieved {formatDateTime(evidence.retrieved_at)}</span>
        <span>Reliability: {evidence.source_reliability}</span>
        <span>Availability: {evidence.source_availability.status}</span>
      </div>
      {evidence.source_url ? (
        <a
          className="mt-3 inline-flex max-w-full items-center gap-1.5 truncate text-xs text-sky-200/80 hover:text-sky-100"
          href={evidence.source_url}
          rel="noreferrer"
          target="_blank"
        >
          <span className="truncate">{evidence.source_url}</span>
          <ExternalLink aria-hidden="true" className="shrink-0" size={12} />
        </a>
      ) : (
        <p className="mt-3 text-xs text-slate-600">Source URL not supplied</p>
      )}
      <details className="mt-3">
        <summary className="cursor-pointer text-xs font-medium text-slate-400 hover:text-slate-200">
          View source excerpt
        </summary>
        <p className="mt-2 whitespace-pre-wrap break-words rounded-lg bg-black/20 p-3 text-xs leading-5 text-slate-400">
          {evidence.content}
        </p>
      </details>
      {suspicious ? (
        <div className="mt-3 flex items-start gap-2 rounded-lg border border-amber-300/15 bg-amber-300/[0.04] p-3 text-xs text-amber-100/80">
          <AlertTriangle
            aria-hidden="true"
            className="mt-0.5 shrink-0"
            size={14}
          />
          <span>
            Untrusted content flagged: {evidence.prompt_injection_flags.join(", ")}
          </span>
        </div>
      ) : null}
    </article>
  );
}

function VerificationResult({ report }: { report: VerificationReport }) {
  const suspicious = new Set(report.suspicious_evidence_ids);
  return (
    <section className="panel p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="eyebrow">VERIFICATION REPORT</p>
          <h2 className="mt-1 text-base font-semibold text-slate-100">
            Claim assessment
          </h2>
        </div>
        <span className="tag-neutral">Report {report.report_id}</span>
      </div>
      <p className="mt-3 text-sm leading-6 text-slate-400">{report.summary}</p>
      <p className="mt-2 text-[10px] text-slate-600">
        Created {formatDateTime(report.created_at)}
      </p>

      <div className="mt-4 grid gap-3 lg:grid-cols-2">
        {report.claims.map((claim) => (
          <article
            className="rounded-xl border border-white/[0.07] bg-black/10 p-4"
            key={claim.claim_id}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-mono text-[10px] text-slate-600">
                {claim.claim_id}
              </span>
              <span className={statusClass(claim.status)}>
                {claim.status.replaceAll("_", " ")}
              </span>
            </div>
            <p className="mt-2 text-sm leading-5 text-slate-200">
              {claim.claim_text}
            </p>
            <p className="mt-2 text-xs leading-5 text-slate-400">
              {claim.explanation}
            </p>
            <div className="mt-3 flex flex-wrap gap-2 text-[10px]">
              <span className="tag-neutral">
                Confidence {Math.round(claim.confidence * 100)}%
              </span>
              {claim.supporting_evidence_ids.map((id) => (
                <span
                  className="rounded-md border border-emerald-300/10 bg-emerald-300/[0.04] px-2 py-1 text-emerald-100/70"
                  key={`support-${id}`}
                >
                  Supports {id}
                </span>
              ))}
              {claim.contradicting_evidence_ids.map((id) => (
                <span
                  className="rounded-md border border-rose-300/10 bg-rose-300/[0.04] px-2 py-1 text-rose-100/70"
                  key={`contradicts-${id}`}
                >
                  Contradicts {id}
                </span>
              ))}
            </div>
          </article>
        ))}
      </div>

      {report.warnings.length > 0 || suspicious.size > 0 ? (
        <div className="mt-4 rounded-xl border border-amber-300/15 bg-amber-300/[0.035] p-4">
          <p className="flex items-center gap-2 text-xs font-semibold text-amber-100">
            <ShieldAlert aria-hidden="true" size={14} />
            Verification warnings
          </p>
          {suspicious.size > 0 ? (
            <p className="mt-2 text-xs text-amber-100/70">
              Suspicious evidence: {[...suspicious].join(", ")}
            </p>
          ) : null}
          <ul className="mt-2 space-y-1">
            {report.warnings.map((warning, index) => (
              <li
                className="text-xs leading-5 text-amber-100/60"
                key={`${index}-${warning}`}
              >
                {warning}
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <p className="mt-4 flex items-center gap-2 text-xs text-emerald-200/70">
          <CheckCircle2 aria-hidden="true" size={14} />
          No report-level warnings returned.
        </p>
      )}
    </section>
  );
}

function SummaryCard({
  label,
  value,
  detail,
}: {
  label: string;
  value: string;
  detail: string;
}) {
  return (
    <section className="panel p-4">
      <p className="eyebrow">{label}</p>
      <p className="mt-2 text-xl font-semibold tabular-nums text-slate-100">
        {value}
      </p>
      <p className="mt-1 text-[11px] leading-5 text-slate-600">{detail}</p>
    </section>
  );
}

function Field({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-[10px] font-medium text-slate-500">
        {label}
      </span>
      {children}
    </label>
  );
}

function LoadingState({ label }: { label: string }) {
  return (
    <div className="flex min-h-36 items-center justify-center gap-2 text-xs text-slate-500">
      <LoaderCircle
        aria-hidden="true"
        className="animate-spin text-emerald-200"
        size={15}
      />
      {label}
    </div>
  );
}

function EmptyState({
  icon,
  title,
  description,
}: {
  icon: ReactNode;
  title: string;
  description: string;
}) {
  return (
    <div className="flex min-h-44 flex-col items-center justify-center px-4 text-center">
      <span className="text-slate-500">{icon}</span>
      <h3 className="mt-3 text-sm font-medium text-slate-300">{title}</h3>
      <p className="mt-1 max-w-xs text-xs leading-5 text-slate-600">
        {description}
      </p>
    </div>
  );
}

function statusClass(status: string): string {
  if (status === "supported" || status === "verified") {
    return "rounded-full border border-emerald-300/15 bg-emerald-300/[0.05] px-2.5 py-1 text-[9px] font-semibold uppercase tracking-wide text-emerald-200";
  }
  if (
    status === "contradicted" ||
    status === "suspicious" ||
    status === "flagged"
  ) {
    return "rounded-full border border-rose-300/15 bg-rose-300/[0.05] px-2.5 py-1 text-[9px] font-semibold uppercase tracking-wide text-rose-200";
  }
  return "rounded-full border border-amber-300/15 bg-amber-300/[0.04] px-2.5 py-1 text-[9px] font-semibold uppercase tracking-wide text-amber-100/80";
}

function formatApiError(error: unknown): string {
  if (error instanceof ApiError) {
    return `${error.message}${error.code ? ` (${error.code})` : ""}`;
  }
  return error instanceof Error ? error.message : "An unexpected error occurred.";
}

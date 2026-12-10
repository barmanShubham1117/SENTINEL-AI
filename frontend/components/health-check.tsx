"use client";

import { useState } from "react";
import { CircleAlert, LoaderCircle, Radio } from "lucide-react";
import { getHealth } from "@/lib/api";

type ConnectionState = "idle" | "checking" | "connected" | "error";

export function HealthCheck() {
  const [state, setState] = useState<ConnectionState>("idle");
  const [service, setService] = useState("");
  const [errorMessage, setErrorMessage] = useState("");

  async function checkConnection() {
    setState("checking");
    setErrorMessage("");

    try {
      const health = await getHealth();
      setService(health.service);
      setState("connected");
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : "Could not connect to the API.",
      );
      setState("error");
    }
  }

  return (
    <div
      aria-live="polite"
      className="rounded-2xl border border-[#e8ebe4] bg-white px-4 py-4 sm:px-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span
            className={`flex size-9 items-center justify-center rounded-xl ${
              state === "connected"
                ? "bg-[#edf4e5] text-[#628044]"
                : state === "error"
                  ? "bg-[#fbefec] text-[#a85343]"
                  : "bg-[#f1f3ef] text-[#78847b]"
            }`}
          >
            {state === "checking" ? (
              <LoaderCircle aria-hidden="true" className="animate-spin" size={17} />
            ) : state === "error" ? (
              <CircleAlert aria-hidden="true" size={17} />
            ) : (
              <Radio aria-hidden="true" size={17} />
            )}
          </span>
          <div>
            <p className="text-xs font-semibold">Backend API</p>
            <p className="mt-0.5 text-[11px] text-[#849087]">
              {state === "checking"
                ? "Checking connection…"
                : state === "connected"
                  ? `${service} · healthy`
                  : state === "error"
                    ? errorMessage
                    : "Verify the local FastAPI service."}
            </p>
          </div>
        </div>
        <button
          className="rounded-full border border-[#dfe4dc] px-3.5 py-2 text-[10px] font-bold tracking-wide text-[#43564a] transition-colors hover:border-[#9ba995] hover:bg-[#f8f9f6] disabled:cursor-wait disabled:opacity-60"
          disabled={state === "checking"}
          onClick={() => void checkConnection()}
          type="button"
        >
          {state === "checking"
            ? "CHECKING"
            : state === "idle"
              ? "CHECK CONNECTION"
              : state === "connected"
                ? "CHECK AGAIN"
                : "RETRY"}
        </button>
      </div>
    </div>
  );
}

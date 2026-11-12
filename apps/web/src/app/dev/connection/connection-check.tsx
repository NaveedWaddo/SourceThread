"use client";

import { useEffect, useRef, useState } from "react";
import { checkConnection } from "@/lib/health/client";
import type { ConnectionResult } from "@/lib/health/client";
import { transportErrors } from "@/lib/health/contract";

type ViewState = { kind: "idle" | "checking" } | Exclude<ConnectionResult, { kind: "cancelled" }>;

function describe(state: ViewState): string {
  if (state.kind === "idle") return "Ready to check. No request has been sent yet.";
  if (state.kind === "checking") return "Checking the connection…";
  if (state.kind === "error") return transportErrors[state.code].message;
  if (state.kind !== "result") return "";
  const { readiness } = state;
  if (readiness.status === "ready") return "Connected. The API and database are ready.";
  if (readiness.checks.database === "unavailable") return "The API is reachable, but its database is unavailable.";
  return readiness.checks.schema === "missing"
    ? "The API is reachable, but its database schema has not been initialized."
    : "The API is reachable, but its database migration version does not match.";
}

export function ConnectionCheck() {
  const [state, setState] = useState<ViewState>({ kind: "idle" });
  const active = useRef<AbortController | null>(null);

  useEffect(() => () => {
    active.current?.abort();
    active.current = null;
  }, []);

  async function check() {
    if (active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setState({ kind: "checking" });
    try {
      const result = await checkConnection({ signal: controller.signal });
      if (active.current === controller && !controller.signal.aborted && result.kind !== "cancelled") setState(result);
    } finally {
      if (active.current === controller) active.current = null;
    }
  }

  const failed = state.kind === "error" || (state.kind === "result" && state.readiness.status === "not_ready");

  return (
    <section className="mt-8 rounded-xl border border-stone-300 bg-white/60 p-6" aria-label="Connection status">
      <p role="status" aria-live="polite" aria-atomic="true" className="leading-relaxed text-stone-800">{describe(state)}</p>
      {state.kind === "result" && state.requestId && (
        <p className="mt-3 break-all font-mono text-xs text-stone-500">Request ID: {state.requestId}</p>
      )}
      <button type="button" onClick={check} disabled={state.kind === "checking"}
        className="mt-6 rounded-lg bg-emerald-900 px-5 py-2.5 font-medium text-white focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-emerald-800 disabled:cursor-wait disabled:opacity-60">
        {state.kind === "checking" ? "Checking…" : failed ? "Retry" : "Check connection"}
      </button>
    </section>
  );
}

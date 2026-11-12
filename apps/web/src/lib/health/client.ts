import { parseReadiness, parseRequestId, parseTransportError } from "./contract.ts";
import type { Readiness, TransportErrorCode } from "./contract.ts";

export type ConnectionResult =
  | { kind: "result"; readiness: Readiness; requestId?: string }
  | { kind: "error"; code: TransportErrorCode }
  | { kind: "cancelled" };

export async function checkConnection({
  signal: callerSignal, fetcher = fetch, timeoutMs = 10_000,
}: { signal?: AbortSignal; fetcher?: typeof fetch; timeoutMs?: number } = {}): Promise<ConnectionResult> {
  if (callerSignal?.aborted) return { kind: "cancelled" };
  const timeout = new AbortController();
  const signal = AbortSignal.any(callerSignal ? [callerSignal, timeout.signal] : [timeout.signal]);
  const timer = setTimeout(() => timeout.abort(), timeoutMs);
  try {
    const response = await fetcher("/api/v1/health/ready", {
      method: "GET", cache: "no-store", headers: { Accept: "application/json" }, signal,
    });
    let value: unknown;
    try {
      value = await response.json();
    } catch (error) {
      if (signal.aborted) throw error;
      return { kind: "error", code: "INVALID_API_RESPONSE" };
    }
    if (callerSignal?.aborted) return { kind: "cancelled" };
    if (timeout.signal.aborted) return { kind: "error", code: "API_TIMEOUT" };
    const readiness = parseReadiness(value, response.status);
    if (readiness) return { kind: "result", readiness, requestId: parseRequestId(response.headers.get("x-request-id")) };
    return { kind: "error", code: parseTransportError(value, response.status) ?? "INVALID_API_RESPONSE" };
  } catch {
    if (callerSignal?.aborted) return { kind: "cancelled" };
    return { kind: "error", code: timeout.signal.aborted ? "API_TIMEOUT" : "API_UNAVAILABLE" };
  } finally {
    clearTimeout(timer);
  }
}

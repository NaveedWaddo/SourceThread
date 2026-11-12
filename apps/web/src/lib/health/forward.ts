import { validateApiOrigin } from "./config.ts";
import { parseReadiness, parseRequestId, transportErrors } from "./contract.ts";
import type { TransportErrorCode } from "./contract.ts";

function failure(code: TransportErrorCode): Response {
  const { status, message } = transportErrors[code];
  return Response.json({ error: { code, message } }, { status, headers: { "Cache-Control": "no-store" } });
}

export async function forwardReadiness(
  request: Request,
  rawOrigin: string | undefined,
  { fetcher = fetch, timeoutMs = 7_000 }: { fetcher?: typeof fetch; timeoutMs?: number } = {},
): Promise<Response> {
  let origin: string;
  try {
    origin = validateApiOrigin(rawOrigin);
  } catch {
    return failure("API_CONFIGURATION_ERROR");
  }
  if (request.signal.aborted) return failure("REQUEST_CANCELLED");
  const timeout = new AbortController();
  const timer = setTimeout(() => timeout.abort(), timeoutMs);
  const signal = AbortSignal.any([request.signal, timeout.signal]);
  try {
    const upstream = await fetcher(new URL("/api/v1/health/ready", origin), {
      method: "GET", cache: "no-store", redirect: "manual", credentials: "omit",
      headers: { Accept: "application/json" }, signal,
    });
    if (upstream.headers.get("content-type")?.split(";")[0].trim().toLowerCase() !== "application/json") {
      await upstream.body?.cancel();
      return failure("INVALID_API_RESPONSE");
    }
    let value: unknown;
    try {
      value = await upstream.json();
    } catch (error) {
      if (signal.aborted) throw error;
      return failure("INVALID_API_RESPONSE");
    }
    if (request.signal.aborted) return failure("REQUEST_CANCELLED");
    if (timeout.signal.aborted) return failure("API_TIMEOUT");
    const body = parseReadiness(value, upstream.status);
    if (!body) return failure("INVALID_API_RESPONSE");
    const headers: Record<string, string> = { "Cache-Control": "no-store" };
    const requestId = parseRequestId(upstream.headers.get("x-request-id"));
    if (requestId) headers["X-Request-ID"] = requestId;
    return Response.json(body, { status: upstream.status, headers });
  } catch {
    if (request.signal.aborted) return failure("REQUEST_CANCELLED");
    return failure(timeout.signal.aborted ? "API_TIMEOUT" : "API_UNAVAILABLE");
  } finally {
    clearTimeout(timer);
  }
}

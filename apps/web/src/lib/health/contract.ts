export type Readiness =
  | { status: "ready"; checks: { database: "ok"; schema: "ok" } }
  | { status: "not_ready"; checks: { database: "unavailable" } }
  | {
      status: "not_ready";
      checks: { database: "ok"; schema: "missing" | "revision_mismatch" };
    };

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

// Construct a fresh allowlisted object; upstream extra fields never reach the browser.
export function parseReadiness(value: unknown, httpStatus: number): Readiness | null {
  if (!isRecord(value) || !isRecord(value.checks)) return null;
  const { status, checks } = value;
  if (httpStatus === 200 && status === "ready" && checks.database === "ok" && checks.schema === "ok") {
    return { status: "ready", checks: { database: "ok", schema: "ok" } };
  }
  if (httpStatus !== 503 || status !== "not_ready") return null;
  if (checks.database === "unavailable" && checks.schema === undefined) {
    return { status: "not_ready", checks: { database: "unavailable" } };
  }
  if (checks.database === "ok" && (checks.schema === "missing" || checks.schema === "revision_mismatch")) {
    return { status: "not_ready", checks: { database: "ok", schema: checks.schema } };
  }
  return null;
}

export function parseRequestId(value: string | null): string | undefined {
  return value && /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value)
    ? value
    : undefined;
}

export const transportErrors = {
  API_UNAVAILABLE: { status: 502, message: "The API could not be reached." },
  API_TIMEOUT: { status: 504, message: "The API did not respond in time." },
  INVALID_API_RESPONSE: { status: 502, message: "The API returned an unexpected response." },
  API_CONFIGURATION_ERROR: { status: 500, message: "The connection check is not configured correctly." },
  REQUEST_CANCELLED: { status: 408, message: "The connection check was cancelled." },
} as const;

export type TransportErrorCode = keyof typeof transportErrors;

export function parseTransportError(value: unknown, status: number): TransportErrorCode | null {
  if (!isRecord(value) || !isRecord(value.error) || typeof value.error.code !== "string") return null;
  const code = value.error.code;
  if (!Object.hasOwn(transportErrors, code)) return null;
  const knownCode = code as TransportErrorCode;
  return transportErrors[knownCode].status === status ? knownCode : null;
}

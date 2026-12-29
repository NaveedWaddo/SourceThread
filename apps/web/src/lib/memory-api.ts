import "server-only";
import type { Access } from "./collections";
import { validateApiOrigin } from "./health/config";

export function memoryRequest(session: Access, path = "", method = "GET", payload?: object) {
  const url = new URL("/api/v1/me/memory" + path, validateApiOrigin(process.env.API_ORIGIN));
  return fetch(url, {
    method, cache: "no-store", redirect: "error", signal: AbortSignal.timeout(8000),
    headers: { Authorization: "Bearer " + session.token, Accept: "application/json",
      ...(payload && { "Content-Type": "application/json" }) },
    body: payload ? JSON.stringify(payload) : undefined,
  });
}

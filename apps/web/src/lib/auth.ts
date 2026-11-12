import "server-only";
import { cookies, headers } from "next/headers";
import { validateApiOrigin } from "@/lib/health/config";

const secure = process.env.NODE_ENV === "production";
const cookieName = secure ? "__Host-sourcethread_session" : "sourcethread_session";
const cookieOptions = { httpOnly: true, secure, sameSite: "lax" as const, path: "/" };

export async function readToken() {
  return (await cookies()).get(cookieName)?.value;
}

export async function storeSession(token: string, maxAge: number) {
  (await cookies()).set(cookieName, token, { ...cookieOptions, maxAge });
}

export async function clearSession() {
  (await cookies()).set(cookieName, "", { ...cookieOptions, maxAge: 0 });
}

export async function requireSameOrigin() {
  const request = await headers();
  const origin = request.get("origin");
  if (!origin || !URL.canParse(origin) || new URL(origin).host !== request.get("host")) {
    throw new Error("Invalid form origin.");
  }
}

type AccountPath = "/me" | "/auth/login" | "/auth/register" | "/auth/recover" | "/auth/logout";

export function accountRequest(path: AccountPath, token?: string, body?: Record<string, string>) {
  const url = new URL("/api/v1" + path, validateApiOrigin(process.env.API_ORIGIN));
  return fetch(url, {
    method: path === "/me" ? "GET" : "POST",
    headers: {
      Accept: "application/json",
      ...(token && { Authorization: "Bearer " + token }),
      ...(body && { "Content-Type": "application/json" }),
    },
    body: body && JSON.stringify(body),
    cache: "no-store", redirect: "error", signal: AbortSignal.timeout(10_000),
  });
}

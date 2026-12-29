import "server-only";
import { accountRequest, readToken } from "@/lib/auth";
import { validateApiOrigin } from "@/lib/health/config";

export type Collection = { id: string; name: string };
type CollectionPage = { items: Collection[]; next_before: string | null };
export type Access = { kind: "authenticated"; token: string; subject: string };
export type Problem = "signin" | "unavailable" | "missing" | "invalid" | "tooLarge" | "invalidFile";
type Result<T> = { ok: true; data: T } | { ok: false; problem: Problem };
export const isId = (value: unknown): value is string =>
  typeof value === "string" && /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(value);

export async function access(): Promise<Access | { kind: "signin" } | { kind: "unavailable" }> {
  const token = await readToken();
  if (!token) return { kind: "signin" };
  try {
    const response = await accountRequest("/me", token);
    if (response.status === 401) return { kind: "signin" };
    if (!response.ok) return { kind: "unavailable" };
    const user = await response.json();
    if (!isId(user?.id)) return { kind: "unavailable" };
    return { kind: "authenticated", token, subject: user.id };
  } catch {
    return { kind: "unavailable" };
  }
}

function isCollection(value: unknown): value is Collection {
  return typeof value === "object" && value !== null && "id" in value && isId(value.id)
    && "name" in value && typeof value.name === "string";
}

function isPage(value: unknown): value is CollectionPage {
  return typeof value === "object" && value !== null && "items" in value &&
    Array.isArray(value.items) && value.items.every(isCollection) && "next_before" in value &&
    (value.next_before === null || isId(value.next_before));
}

export async function request<T>(
  auth: Access, suffix: string, validate: (value: unknown) => value is T,
  mutation?: { method: "POST" | "PATCH"; name: string } | { method: "POST"; file: File }
    | { method: "POST"; query: string } | { method: "POST"; url: string }
    | { method: "POST" | "PATCH"; title: string } | { method: "DELETE" | "POST" },
): Promise<Result<T>> {
  try {
    const url = new URL("/api/v1/collections" + suffix, validateApiOrigin(process.env.API_ORIGIN));
    const headers = new Headers({ Authorization: "Bearer " + auth.token, Accept: "application/json" });
    let body: BodyInit | undefined;
    if (mutation && "file" in mutation) {
      headers.set("Content-Type", mutation.file.name.toLowerCase().endsWith(".pdf") ? "application/pdf" : "text/plain; charset=utf-8");
      headers.set("X-Filename", encodeURIComponent(mutation.file.name));
      body = mutation.file;
    } else if (mutation && ("name" in mutation || "query" in mutation || "url" in mutation || "title" in mutation)) {
      headers.set("Content-Type", "application/json");
      body = JSON.stringify("title" in mutation ? { title: mutation.title } : "query" in mutation ? { query: mutation.query } : "url" in mutation ? { url: mutation.url } : { name: mutation.name });
    }
    const response = await fetch(url, {
      method: mutation?.method ?? "GET",
      headers, body,
      cache: "no-store", redirect: "manual", signal: AbortSignal.timeout(8_000),
    });
    if (!response.ok) {
      const errors: Partial<Record<number, Problem>> = {
        401: "signin", 404: "missing", 409: "invalid", 413: "tooLarge", 415: "invalidFile",
        422: mutation && "file" in mutation ? "invalidFile" : "invalid",
      };
      return { ok: false, problem: errors[response.status] ?? "unavailable" };
    }
    const data: unknown = response.status === 204 ? null : await response.json();
    return validate(data) ? { ok: true, data } : { ok: false, problem: "unavailable" };
  } catch {
    return { ok: false, problem: "unavailable" };
  }
}

export function list(auth: Access, before?: string): Promise<Result<CollectionPage>> {
  if (before !== undefined && !isId(before)) return Promise.resolve({ ok: false, problem: "invalid" });
  return request(auth, before ? "?before=" + before : "", isPage);
}

export function open(auth: Access, id: string): Promise<Result<Collection>> {
  if (!isId(id)) return Promise.resolve({ ok: false, problem: "missing" });
  return request(auth, "/" + id, isCollection);
}

export function save(auth: Access, name: string, id: string | null): Promise<Result<Collection>> {
  if (id === null) return request(auth, "", isCollection, { method: "POST", name });
  if (!isId(id)) return Promise.resolve({ ok: false, problem: "missing" });
  return request(auth, "/" + id, isCollection, { method: "PATCH", name });
}

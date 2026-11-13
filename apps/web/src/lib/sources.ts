import "server-only";
import { isId, request, type Access } from "./collections";

export const sourceStatus = {
  queued: "Queued", processing: "Processing", ready: "Passages extracted", failed: "Processing failed",
} as const;
export type SourceItem = { kind: "text" | "pdf" | "web"; url: string | null; indexed_at: string | null; failure: string | null; id: string; filename: string; byte_size: number; status: keyof typeof sourceStatus; passage_count: number };
type Page = { items: SourceItem[]; next_before: string | null };

function isSource(value: unknown): value is SourceItem {
  return typeof value === "object" && value !== null &&
    "kind" in value && ["text", "pdf", "web"].includes(String(value.kind)) &&
    "url" in value && (value.url === null || typeof value.url === "string") &&
    "failure" in value && (value.failure === null || typeof value.failure === "string") &&
    "indexed_at" in value && (value.indexed_at === null || typeof value.indexed_at === "string") &&
    "id" in value && isId(value.id) && "filename" in value && typeof value.filename === "string" &&
    "byte_size" in value && typeof value.byte_size === "number" && Number.isSafeInteger(value.byte_size) &&
    "passage_count" in value && typeof value.passage_count === "number" && Number.isSafeInteger(value.passage_count) &&
    "status" in value && typeof value.status === "string" && Object.hasOwn(sourceStatus, value.status);
}

function isPage(value: unknown): value is Page {
  return typeof value === "object" && value !== null && "items" in value &&
    Array.isArray(value.items) && value.items.every(isSource) && "next_before" in value &&
    (value.next_before === null || isId(value.next_before));
}

export function listSources(session: Access, collection: string, before?: string) {
  if (!isId(collection) || (before !== undefined && !isId(before))) return { ok: false, problem: "invalid" } as const;
  return request(session, "/" + collection + "/sources" + (before ? "?before=" + before : ""), isPage);
}

export function uploadSource(session: Access, collection: string, file: File) {
  if (!isId(collection)) return { ok: false, problem: "missing" } as const;
  return request(session, "/" + collection + "/sources", isSource, { method: "POST", file });
}

export function importWeb(session: Access, collection: string, url: string) {
  if (!isId(collection)) return { ok: false, problem: "missing" } as const;
  return request(session, "/" + collection + "/sources/web", isSource, { method: "POST", url });
}

export type SourceOperation = "retry" | "refresh" | "delete";

export function manageSource(session: Access, collection: string, id: string, operation: SourceOperation) {
  if (!isId(collection) || !isId(id)) return { ok: false, problem: "missing" } as const;
  const path = "/" + collection + "/sources/" + id;
  if (operation === "delete") return request(session, path, (v): v is null => v === null, { method: "DELETE" });
  if (operation !== "retry" && operation !== "refresh") return { ok: false, problem: "invalid" } as const;
  return request(session, path + "/" + operation, isSource, { method: "POST" });
}

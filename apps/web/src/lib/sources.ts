import "server-only";
import { isId, request, type Access } from "./collections";

type SourceItem = { id: string; filename: string; byte_size: number; status: "uploaded" };
type Page = { items: SourceItem[]; next_before: string | null };

function isSource(value: unknown): value is SourceItem {
  return typeof value === "object" && value !== null &&
    "id" in value && isId(value.id) && "filename" in value && typeof value.filename === "string" &&
    "byte_size" in value && typeof value.byte_size === "number" && Number.isSafeInteger(value.byte_size) &&
    "status" in value && value.status === "uploaded";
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

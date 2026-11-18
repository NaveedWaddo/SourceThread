import "server-only";
import { isId, request, type Access } from "@/lib/collections";

type Passage = {
  page_number: number | null; citation_url: string | null;
  passage_id: string; filename: string; body: string; start_line: number; end_line: number;
};
type SearchResults = { items: Passage[] };

export type SearchState =
  | { kind: "idle" }
  | { kind: "error"; message: string }
  | { kind: "results"; query: string; items: Passage[] };

function isPassage(value: unknown): value is Passage {
  if (typeof value !== "object" || value === null) return false;
  return "passage_id" in value && isId(value.passage_id)
    && "page_number" in value && (value.page_number === null || (typeof value.page_number === "number" && value.page_number >= 1))
    && "citation_url" in value && (value.citation_url === null || typeof value.citation_url === "string")
    && "filename" in value && typeof value.filename === "string"
    && "body" in value && typeof value.body === "string"
    && "start_line" in value && typeof value.start_line === "number" && Number.isSafeInteger(value.start_line)
    && "end_line" in value && typeof value.end_line === "number" && Number.isSafeInteger(value.end_line)
    && value.start_line >= 1 && value.end_line >= value.start_line;
}

export function searchPassages(session: Access, id: string, query: string) {
  if (!isId(id)) return { ok: false, problem: "missing" } as const;
  return request(session, "/" + id + "/search", (value): value is SearchResults =>
    typeof value === "object" && value !== null && "items" in value
    && Array.isArray(value.items) && value.items.every(isPassage), { method: "POST", query });
}

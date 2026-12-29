import { isUuid } from "./questions.ts";

export type Note = { id: string; kind: "preference" | "background"; body: string };
export type MemorySettings = { enabled: boolean; items: Note[]; limit: number };

export function isMemorySettings(value: unknown): value is MemorySettings {
  if (!value || typeof value !== "object" || !("enabled" in value) || typeof value.enabled !== "boolean"
    || !("limit" in value) || typeof value.limit !== "number" || !Number.isInteger(value.limit) || value.limit < 1
    || !("items" in value) || !Array.isArray(value.items) || value.items.length > value.limit) return false;
  return value.items.every(note => note && isUuid(note.id)
    && (note.kind === "preference" || note.kind === "background")
    && typeof note.body === "string" && note.body.length > 0 && Array.from(note.body).length <= 240);
}

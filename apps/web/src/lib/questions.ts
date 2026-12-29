/** Browser-safe response contracts. Private bearer tokens stay in the server route. */
export type Part = { text: string; citations: string[] };
export type Citation = { label: string; passage_id: string; filename: string; body: string;
  page_number: number | null; citation_url: string | null; start_line: number; end_line: number };
export type Run = { id: string; collection_id: string; conversation_id: string; question: string; status: string; phase: string;
  mode?: "answer" | "investigate"; investigation_searches?: number; memory_used?: boolean;
  failure: string | null; model: string | null; model_id?: string | null; provider?: string | null; generated?: boolean;
  answer: { outcome: "answered" | "insufficient_evidence"; parts: Part[] } | null; citations: Citation[] };
export type Summary = { allowance: { remaining: number; limit: number; resets_at: string };
  index: { status: string } };
export type Pending = { key: string; question: string; runId?: string; conversation_id?: string | null; model_id?: string | null; mode?: "answer" | "investigate" };
export function isQuestionMode(value: unknown): value is "answer" | "investigate" {
  return value === "answer" || value === "investigate";
}
export type ModelMenu = { items: { id: string; name: string; provider: "azure_openai" | "bedrock" }[]; default_id: string | null };
export function isModelId(value: unknown): value is string {
  return typeof value === "string" && value.length <= 100 && /^[a-z][a-z0-9-]+$/.test(value);
}
export function isModelMenu(value: unknown): value is ModelMenu {
  if (!record(value) || !Array.isArray(value.items) || !value.items.every(item => record(item)
    && isModelId(item.id) && typeof item.name === "string" && ["azure_openai", "bedrock"].includes(String(item.provider)))) return false;
  return new Set(value.items.map(item => item.id)).size === value.items.length
    && (value.default_id === null || value.items.some(item => item.id === value.default_id));
}
export type Conversation = { id: string; collection_id: string; title: string; created_at: string };
export type Page<T> = { items: T[]; next_before: string | null };

export function isConversationPage(value: unknown): value is Page<Conversation> {
  return record(value) && (value.next_before === null || isUuid(value.next_before))
    && Array.isArray(value.items) && value.items.every(c => record(c) && isUuid(c.id)
      && isUuid(c.collection_id) && typeof c.title === "string" && typeof c.created_at === "string");
}
export function isHistory(value: unknown): value is Page<Run> {
  return record(value) && (value.next_before === null || isUuid(value.next_before))
    && Array.isArray(value.items) && value.items.every(isRun);
}

export function isUuid(value: unknown): value is string {
  return typeof value === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
}
function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
export function isRun(value: unknown): value is Run {
  if (!record(value) || !isUuid(value.id) || !isUuid(value.collection_id) || !isUuid(value.conversation_id)
    || typeof value.question !== "string" || typeof value.phase !== "string"
    || typeof value.status !== "string" || !["accepted", "queued", "running", "completed", "failed", "cancelled"].includes(value.status)
    || !(value.failure === null || typeof value.failure === "string")
    || !(value.model === null || typeof value.model === "string") || !Array.isArray(value.citations)) return false;
  if (value.model_id !== undefined && value.model_id !== null && !isModelId(value.model_id)) return false;
  if (value.provider !== undefined && value.provider !== null && !["azure_openai", "bedrock"].includes(String(value.provider))) return false;
  if (value.generated !== undefined && typeof value.generated !== "boolean") return false;
  if (value.memory_used !== undefined && typeof value.memory_used !== "boolean") return false;
  if (value.mode !== undefined && !isQuestionMode(value.mode)) return false;
  if (value.investigation_searches !== undefined && (!Number.isInteger(value.investigation_searches)
    || Number(value.investigation_searches) < 0 || Number(value.investigation_searches) > 2)) return false;
  if (!value.citations.every(c => record(c) && typeof c.label === "string" && isUuid(c.passage_id)
    && typeof c.filename === "string" && typeof c.body === "string"
    && (c.page_number === null || (Number.isInteger(c.page_number) && Number(c.page_number) > 0))
    && (c.citation_url === null || typeof c.citation_url === "string")
    && Number.isInteger(c.start_line) && Number(c.start_line) > 0
    && Number.isInteger(c.end_line) && Number(c.end_line) >= Number(c.start_line))) return false;
  if (value.answer === null) return value.status !== "completed";
  if (value.status !== "completed") return false;
  if (!record(value.answer) || !["answered", "insufficient_evidence"].includes(String(value.answer.outcome))
    || !Array.isArray(value.answer.parts)) return false;
  const labels = new Set(value.citations.map(c => c.label));
  return (value.answer.outcome === "answered" ? value.answer.parts.length > 0 : value.answer.parts.length === 0)
    && value.answer.parts.every(p => record(p) && typeof p.text === "string" && Array.isArray(p.citations)
      && p.citations.length > 0 && p.citations.every(id => typeof id === "string" && labels.has(id)));
}
export function isSummary(value: unknown): value is Summary {
  return record(value) && record(value.allowance) && record(value.index)
    && Number.isInteger(value.allowance.remaining) && Number(value.allowance.remaining) >= 0
    && Number.isInteger(value.allowance.limit) && Number(value.allowance.limit) > 0
    && typeof value.allowance.resets_at === "string" && Number.isFinite(Date.parse(value.allowance.resets_at))
    && typeof value.index.status === "string";
}
export function pendingFrom(value: string | null): Pending | null {
  if (!value) return null;
  try {
    const parsed: unknown = JSON.parse(value);
    if (record(parsed) && isUuid(parsed.key) && typeof parsed.question === "string"
      && parsed.question.length <= 4000 && (parsed.runId === undefined || isUuid(parsed.runId))
      && (parsed.mode === undefined || isQuestionMode(parsed.mode))
      && (parsed.model_id === undefined || parsed.model_id === null || isModelId(parsed.model_id))
      && (parsed.conversation_id === undefined || parsed.conversation_id === null || isUuid(parsed.conversation_id))) return parsed as Pending;
  } catch { /* An invalid stored draft cannot be submitted automatically. */ }
  return null;
}
export function active(status: string) { return status === "queued" || status === "running"; }

export function applyRunSnapshot(previous: Run[], next: Run): Run[] {
  const old = previous.find(run => run.id === next.id);
  // An in-flight active snapshot must not undo a confirmed Stop response.
  if (old && !active(old.status) && active(next.status)) return previous;
  return [next, ...previous.filter(run => run.id !== next.id)];
}

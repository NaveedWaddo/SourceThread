import { isRun, isUuid, type Run } from "./questions.ts";

export type Report = { id: string; run_id: string; title: string; created_at: string };
export type ReportDetail = Report & { run: Run };
export type ReportPage = { items: Report[]; next_before: string | null };
export type SaveReportState = { error?: string; id?: string };
const record = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null;

// Match the API's Unicode whitespace normalization and code-point limit, not UTF-16 units.
export function normalizeReportTitle(title: string): string {
  return title.replace(/^\p{White_Space}+|\p{White_Space}+$/gu, "");
}
export function validReportTitle(title: unknown): title is string {
  if (typeof title !== "string") return false;
  const points = Array.from(normalizeReportTitle(title));
  return points.length > 0 && points.length <= 120
    && points.every(point => point.codePointAt(0)! >= 32 && point.codePointAt(0) !== 127
      && !(point.codePointAt(0)! >= 0xd800 && point.codePointAt(0)! <= 0xdfff));
}
export function suggestedReportTitle(question: string): string {
  return Array.from(normalizeReportTitle(question.replaceAll("\n", " ").replaceAll("\r", " ").replaceAll("\t", " "))).slice(0, 120).join("");
}

export function isReport(value: unknown): value is Report {
  return record(value) && isUuid(value.id) && isUuid(value.run_id)
    && validReportTitle(value.title)
    && typeof value.created_at === "string" && Number.isFinite(Date.parse(value.created_at));
}
export function isReportDetail(value: unknown): value is ReportDetail {
  return isReport(value) && "run" in value && isRun(value.run) && value.run.id === value.run_id;
}
export function isReportPage(value: unknown): value is ReportPage {
  return record(value) && Array.isArray(value.items) && value.items.every(isReport)
    && (value.next_before === null || isUuid(value.next_before));
}

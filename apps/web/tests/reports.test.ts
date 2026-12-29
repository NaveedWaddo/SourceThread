import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";
import { isReportDetail, isReportPage, validReportTitle, suggestedReportTitle } from "../src/lib/report-contracts.ts";

const id = "11111111-1111-4111-8111-111111111111";
const other = "22222222-2222-4222-8222-222222222222";
const report = { id, run_id: id, title: "Cache comparison", created_at: "2026-12-05T00:00:00Z" };
const run = { id, collection_id: id, conversation_id: id, question: "What?", status: "completed", phase: "complete",
  failure: null, model: "Mini", answer: { outcome: "answered", parts: [{ text: "Evidence", citations: ["S1"] }] },
  citations: [{ label: "S1", passage_id: id, filename: "note.txt", body: "Evidence", page_number: null,
    citation_url: null, start_line: 1, end_line: 1 }] };

const cases: { name: string; unit: string; repeat: number; accepted: boolean }[] = JSON.parse(
  readFileSync(new URL("../../backend/tests/fixtures/report-titles.json", import.meta.url), "utf8"));
for (const sample of cases) test(`shared title contract: ${sample.name}`, () => {
  const title = sample.unit.repeat(sample.repeat);
  assert.equal(validReportTitle(title), sample.accepted);
  assert.equal(isReportPage({ items: [report, { ...report, id: other, title }], next_before: null }), sample.accepted);
  assert.equal(isReportDetail({ ...report, title, run }), sample.accepted);
});

test("suggested titles keep complete supplementary characters at the boundary", () => {
  const question = "a".repeat(119) + "📚" + "z";
  assert.equal(suggestedReportTitle(question), "a".repeat(119) + "📚");
  assert.equal(validReportTitle(suggestedReportTitle(question)), true);
});

test("report details require the matching canonical answer and resolvable citation labels", () => {
  assert.equal(isReportDetail({ ...report, run }), true);
  assert.equal(isReportDetail({ ...report, run: { ...run, id: other } }), false);
  assert.equal(isReportDetail({ ...report, run: { ...run, citations: [] } }), false);
});

test("invalidated reports remain readable without exposing a stale answer", () => {
  const invalidated = { ...run, status: "failed", phase: "failed", answer: null, citations: [] };
  assert.equal(isReportDetail({ ...report, run: invalidated }), true);
  assert.equal(isReportDetail({ ...report, run: { ...invalidated, answer: run.answer } }), false);
});

test("report pages reject malformed identifiers, dates and pagination", () => {
  assert.equal(isReportPage({ items: [report], next_before: id }), true);
  assert.equal(isReportPage({ items: [], next_before: null }), true);
  assert.equal(isReportPage({ items: [{ ...report, created_at: "invalid" }], next_before: null }), false);
  assert.equal(isReportPage({ items: [report], next_before: "bad" }), false);
  assert.equal(isReportPage({ items: [{ ...report, run_id: "bad" }], next_before: null }), false);
});

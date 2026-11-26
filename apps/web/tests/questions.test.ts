import assert from "node:assert/strict";
import test from "node:test";
import { active, isRun, pendingFrom } from "../src/lib/questions.ts";

const id = "c6e71d09-012e-4a85-8be0-ed8ee0dc220a";
const run = { id, collection_id: id, question: "What?", status: "completed", phase: "complete",
  failure: null, model: "GPT-5.4 mini", answer: { outcome: "answered", parts: [{ text: "Evidence", citations: ["S1"] }] },
  citations: [{ label: "S1", passage_id: id, filename: "note.txt", body: "Evidence", page_number: null,
    citation_url: null, start_line: 1, end_line: 2 }] };

test("answers must reference available citation labels", () => {
  assert.equal(isRun(run), true);
  assert.equal(isRun({ ...run, citations: [] }), false);
  assert.equal(isRun({ ...run, answer: null }), false);
  assert.equal(isRun({ ...run, answer: { outcome: "insufficient_evidence", parts: [] } }), true);
});
test("a saved uncertain submission preserves its original idempotency key", () => {
  const pending = { key: id, question: "What?" };
  assert.deepEqual(pendingFrom(JSON.stringify(pending)), pending);
  assert.equal(pendingFrom('{"key":"broken","question":"What?"}'), null);
  assert.equal(pendingFrom("not JSON"), null);
});
test("terminal states stop polling", () => {
  assert.equal(active("queued"), true);
  assert.equal(active("running"), true);
  for (const status of ["completed", "failed", "accepted"]) assert.equal(active(status), false);
});

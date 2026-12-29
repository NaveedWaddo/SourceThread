import assert from "node:assert/strict";
import test from "node:test";
import { isMemorySettings } from "../src/lib/memory.ts";
import { isRun } from "../src/lib/questions.ts";

const id = "11111111-1111-4111-8111-111111111111";
const note = { id, kind: "background", body: "📚".repeat(240) };
const settings = { enabled: false, limit: 6, items: [note] };

test("disabled memory can still be managed and uses Unicode code points", () => {
  assert.ok(isMemorySettings(settings));
  assert.ok(isMemorySettings({ ...settings, enabled: true, items: [] }));
  assert.equal(isMemorySettings({ ...settings, enabled: "false" }), false);
  for (const invalid of [{ kind: "tool" }, { body: note.body + "x" }, { id: "bad" }]) {
    assert.equal(isMemorySettings({ ...settings, items: [{ ...note, ...invalid }] }), false);
  }
});

test("history accepts legacy answers and only boolean memory indicators", () => {
  const run = { id, collection_id: id, conversation_id: id, question: "What?", status: "completed",
    phase: "complete", failure: null, model: "Mini", citations: [],
    answer: { outcome: "insufficient_evidence", parts: [] } };
  assert.ok(isRun(run));
  assert.ok(isRun({ ...run, memory_used: true }));
  assert.equal(isRun({ ...run, memory_used: "false" }), false);
});

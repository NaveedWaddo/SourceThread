import assert from "node:assert/strict";
import test from "node:test";
import { active, isRun, isHistory, isConversationPage, isModelMenu, pendingFrom } from "../src/lib/questions.ts";

const id = "c6e71d09-012e-4a85-8be0-ed8ee0dc220a";
test("investigation mode survives retry and rejects unsupported modes", () => {
  const saved = { key: id, question: "Compare evidence", mode: "investigate" };
  assert.deepEqual(pendingFrom(JSON.stringify(saved)), saved);
  assert.equal(pendingFrom(JSON.stringify({ ...saved, mode: "browse" })), null);
  assert.equal(isRun({ ...run, mode: "investigate", investigation_searches: 2 }), true);
  assert.equal(isRun({ ...run, mode: "browse" }), false);
  assert.equal(isRun({ ...run, investigation_searches: 3 }), false);
});
const run = { id, collection_id: id, conversation_id: id, question: "What?", status: "completed", phase: "complete",
  failure: null, model: "GPT-5.4 mini", answer: { outcome: "answered", parts: [{ text: "Evidence", citations: ["S1"] }] },
  citations: [{ label: "S1", passage_id: id, filename: "note.txt", body: "Evidence", page_number: null,
    citation_url: null, start_line: 1, end_line: 2 }] };

test("model choices require a valid default, unique identifiers and known providers", () => {
  const model = { id: "azure-gpt-54-mini", name: "Mini", provider: "azure_openai" };
  assert.equal(isModelMenu({ items: [model], default_id: model.id }), true);
  assert.equal(isModelMenu({ items: [], default_id: null }), true);
  assert.equal(isModelMenu({ items: [], default_id: model.id }), false);
  assert.equal(isModelMenu({ items: [model, model], default_id: model.id }), false);
  assert.equal(isModelMenu({ items: [{ ...model, provider: "custom" }], default_id: null }), false);
});

test("uncertain submissions preserve selected model without silently substituting it", () => {
  const saved = { key: id, question: "What?", model_id: "bedrock-nova-lite" };
  assert.deepEqual(pendingFrom(JSON.stringify(saved)), saved);
  assert.equal(pendingFrom(JSON.stringify({ ...saved, model_id: "https://untrusted.example" })), null);
  assert.equal(isRun({ ...run, model_id: "bedrock-nova-lite", provider: "bedrock", generated: true }), true);
  assert.equal(isRun({ ...run, model_id: "bad url", provider: "bedrock" }), false);
});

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

test("history and conversation pages require valid scope and cursors", () => {
  assert.equal(isHistory({ items: [run], next_before: null }), true);
  assert.equal(isHistory({ items: [{ ...run, conversation_id: "wrong" }], next_before: null }), false);
  assert.equal(isHistory({ items: [run], next_before: "wrong" }), false);
  assert.equal(isConversationPage({ items: [{ id, collection_id: id, title: "Topic", created_at: "2026-11-26" }], next_before: null }), true);
  assert.equal(isConversationPage({ items: [{ id, title: "Topic" }], next_before: null }), false);
});

test("an uncertain follow-up retains its conversation scope", () => {
  const saved = { key: id, question: "What about that?", conversation_id: id };
  assert.deepEqual(pendingFrom(JSON.stringify(saved)), saved);
  assert.equal(pendingFrom(JSON.stringify({ ...saved, conversation_id: "wrong" })), null);
});

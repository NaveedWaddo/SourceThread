import assert from "node:assert/strict";
import test from "node:test";
import { readQuestionStream } from "../src/lib/question-stream.ts";
import { applyRunSnapshot, type Run } from "../src/lib/questions.ts";
import { QuestionRequestError } from "../src/lib/question-requests.ts";

const id = "c6e71d09-012e-4a85-8be0-ed8ee0dc220a";
const scope = { collection: id, conversation: id, run: id };
const running: Run = { id, collection_id: id, conversation_id: id, question: "Résumé?", status: "running", phase: "generating", failure: null, model: "Mini", answer: null, citations: [] };
const cancelled: Run = { ...running, status: "cancelled", phase: "cancelled" };
const frame = (run: Run) => `event: run\r\ndata: ${JSON.stringify(run)}\r\n\r\n`;

function response(text: string) {
  const bytes = new TextEncoder().encode(text);
  let cursor = 0;
  return new Response(new ReadableStream<Uint8Array>({
    pull(controller) {
      // Includes split UTF-8 characters and CRLF/event boundaries.
      if (cursor < bytes.length) controller.enqueue(bytes.slice(cursor, ++cursor));
      else controller.close();
    },
  }), { headers: { "Content-Type": "text/event-stream" } });
}

test("split SSE frames and heartbeats deliver progress then cancellation", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => response(frame(running) + ": keepalive\r\n\r\n" + frame(cancelled)));
  const received: Run[] = [];
  assert.equal(await readQuestionStream("http://localhost/events", scope, new AbortController().signal, run => received.push(run)), true);
  assert.deepEqual(received, [running, cancelled]);
  assert.equal(fetch.mock.callCount(), 1);
});

test("reconnect replaces state without resubmitting the question", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => response(frame(running)));
  let history: Run[] = [];
  const receive = (run: Run) => { history = applyRunSnapshot(history, run); };
  assert.equal(await readQuestionStream("http://localhost/events", scope, new AbortController().signal, receive), false);
  fetch.mock.mockImplementation(async () => response(frame(cancelled)));
  assert.equal(await readQuestionStream("http://localhost/events", scope, new AbortController().signal, receive), true);
  assert.deepEqual(history, [cancelled]);
  assert.deepEqual(applyRunSnapshot(history, running), [cancelled]);
});

test("stream access expiry is terminal and does not expose server detail", async (t) => {
  t.mock.method(globalThis, "fetch", async () => response('event: unavailable\ndata: {"status":401}\n\n'));
  await assert.rejects(readQuestionStream("http://localhost/events", scope, new AbortController().signal, () => assert.fail()), error => {
    assert.ok(error instanceof QuestionRequestError);
    return error.status === 401 && error.terminal;
  });
});

test("foreign scope and unvalidated answer text are rejected", async (t) => {
  for (const invalid of [
    { ...running, collection_id: "d6e71d09-012e-4a85-8be0-ed8ee0dc220a" },
    { ...running, answer: { outcome: "answered" as const, parts: [{ text: "unchecked", citations: ["S1"] }] } },
  ]) {
    const fetch = t.mock.method(globalThis, "fetch", async () => response(frame(invalid)));
    await assert.rejects(readQuestionStream("http://localhost/events", scope, new AbortController().signal, () => assert.fail()), /Invalid live question update/);
    fetch.mock.restore();
  }
});

test("leaving a chat cancels the reader without a cancellation API request", async (t) => {
  const controller = new AbortController();
  const fetch = t.mock.method(globalThis, "fetch", async () => response(frame(running)));
  controller.abort();
  await assert.rejects(readQuestionStream("http://localhost/events", scope, controller.signal, () => assert.fail()), { name: "AbortError" });
  assert.equal(fetch.mock.callCount(), 1);
});

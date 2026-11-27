import assert from "node:assert/strict";
import test from "node:test";
import { QuestionRequestError, readQuestions, rejectedSubmission } from "../src/lib/question-requests.ts";

test("expired sessions and deleted resources stop automatic retries", async (t) => {
  for (const status of [401, 404, 503]) {
    const fetch = t.mock.method(globalThis, "fetch", async () => new Response("private server detail", { status }));
    await assert.rejects(readQuestions("http://localhost/api/v1/questions"), (error: unknown) => {
      assert.ok(error instanceof QuestionRequestError);
      assert.equal(error.status, status);
      assert.equal(error.terminal, status !== 503);
      assert.equal(error.message.includes("private server detail"), false);
      return true;
    });
    assert.equal(fetch.mock.callCount(), 1);
    fetch.mock.restore();
  }
});

test("cancelled reads preserve cancellation instead of being reported as session expiry", async (t) => {
  t.mock.method(globalThis, "fetch", async (_: unknown, options?: RequestInit) => {
    options?.signal?.throwIfAborted();
    return Response.json({});
  });
  const controller = new AbortController();
  controller.abort();
  await assert.rejects(readQuestions("http://localhost/api/v1/questions", controller.signal), { name: "AbortError" });
});

test("an uncertain submission keeps its key through session expiry and server outages", () => {
  for (const status of [401, 500, 503]) assert.equal(rejectedSubmission(status), false);
  for (const status of [400, 404, 409, 413, 422, 429]) assert.equal(rejectedSubmission(status), true);
});

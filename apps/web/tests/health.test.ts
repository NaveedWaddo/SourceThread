import assert from "node:assert/strict";
import test from "node:test";
import { validateApiOrigin } from "../src/lib/health/config.ts";
import { parseReadiness, parseRequestId, transportErrors } from "../src/lib/health/contract.ts";
import { forwardReadiness } from "../src/lib/health/forward.ts";
import { checkConnection } from "../src/lib/health/client.ts";

const id = "c6e71d09-012e-4a85-8be0-ed8ee0dc220a";
const variants = [
  { status: 200, body: { status: "ready", checks: { database: "ok", schema: "ok" } } },
  { status: 503, body: { status: "not_ready", checks: { database: "unavailable" } } },
  { status: 503, body: { status: "not_ready", checks: { database: "ok", schema: "missing" } } },
  { status: 503, body: { status: "not_ready", checks: { database: "ok", schema: "revision_mismatch" } } },
];
const request = () => new Request("http://web.test/api/v1/health/ready?token=private-query", {
  headers: { Authorization: "private-authorization", Cookie: "private-cookie" },
});
const hang: typeof fetch = async (_url, options) => new Promise((_resolve, reject) => {
  options?.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true });
});

test("origin defaults and normalization", () => {
  assert.equal(validateApiOrigin(undefined), "http://127.0.0.1:8000");
  assert.equal(validateApiOrigin("https://api.example.test/"), "https://api.example.test");
});

for (const invalid of ["", "/relative", "file:///private", "http://user:private-password@host", "https://host/api", "https://host?secret=private", "https://host/#private"]) {
  test(`rejects malformed origin ${invalid.split(":")[0] || "empty"}`, () => {
    assert.throws(() => validateApiOrigin(invalid), (error: unknown) => {
      assert(error instanceof Error);
      assert.match(error.message, /Invalid API_ORIGIN/);
      assert(!error.message.includes("private"));
      return true;
    });
  });
}

for (const { body, status } of variants) {
  test(`forwards and classifies ${status} ${JSON.stringify(body.checks)}`, async () => {
    assert.deepEqual(parseReadiness(body, status), body);
    const fetcher: typeof fetch = async (url, options) => {
      assert.equal(String(url), "http://api.test/api/v1/health/ready");
      assert.equal(options?.cache, "no-store");
      assert.equal(options?.redirect, "manual");
      assert.equal(options?.credentials, "omit");
      assert.deepEqual(options?.headers, { Accept: "application/json" });
      return Response.json({ ...body, privateExtra: "private-body" }, { status, headers: { "X-Request-ID": id, "Set-Cookie": "private-cookie" } });
    };
    const result = await forwardReadiness(request(), "http://api.test", { fetcher });
    assert.equal(result.status, status);
    assert.equal(result.headers.get("cache-control"), "no-store");
    assert.equal(result.headers.get("x-request-id"), id);
    assert.equal(result.headers.get("set-cookie"), null);
    assert.deepEqual(await result.clone().json(), body);
    const client = await checkConnection({ fetcher: async (url, options) => {
      assert.equal(url, "/api/v1/health/ready");
      assert.equal(options?.cache, "no-store");
      return result;
    } });
    assert.deepEqual(client, { kind: "result", readiness: body, requestId: id });
  });
}

test("rejects contradictory, partial and non-object payloads", () => {
  for (const body of [null, [], "ready", {}, { status: "ready", checks: { database: "unavailable" } }]) {
    assert.equal(parseReadiness(body, 200), null);
  }
  assert.equal(parseReadiness(variants[0].body, 503), null);
  assert.equal(parseReadiness(variants[1].body, 200), null);
  assert.equal(parseRequestId("private-request-id"), undefined);
});

for (const fixture of [
  () => new Response("private HTML", { status: 502 }),
  () => new Response("private bad JSON", { headers: { "content-type": "application/json" } }),
  () => Response.json(variants[0].body, { status: 503 }),
  () => new Response(null, { status: 302, headers: { Location: "http://private.test" } }),
]) {
  test("normalizes an invalid upstream response without reflecting its contents", async () => {
    const response = await forwardReadiness(request(), undefined, { fetcher: async () => fixture() });
    assert.equal(response.status, 502);
    const body = await response.text();
    assert(body.includes("INVALID_API_RESPONSE"));
    assert(!body.includes("private"));
  });
}

test("unavailable upstream errors and invalid IDs are sanitized", async () => {
  const failed = await forwardReadiness(request(), undefined, { fetcher: async () => { throw new Error("private driver details"); } });
  assert.equal(failed.status, 502);
  assert.equal((await failed.json()).error.code, "API_UNAVAILABLE");
  const successful = await forwardReadiness(request(), undefined, { fetcher: async () => Response.json(variants[0].body, { headers: { "X-Request-ID": "private-id" } }) });
  assert.equal(successful.headers.get("x-request-id"), null);
});

test("bad configuration makes no upstream request", async () => {
  const response = await forwardReadiness(request(), "http://user:private@host", { fetcher: async () => { assert.fail("must not fetch"); } });
  assert.equal(response.status, 500);
  assert.equal((await response.json()).error.code, "API_CONFIGURATION_ERROR");
});

test("upstream deadline aborts work and returns 504", async () => {
  const response = await forwardReadiness(request(), undefined, { fetcher: hang, timeoutMs: 15 });
  assert.equal(response.status, 504);
  assert.equal((await response.json()).error.code, "API_TIMEOUT");
});

test("incoming cancellation aborts upstream work", async () => {
  const controller = new AbortController();
  const pending = forwardReadiness(new Request("http://web.test", { signal: controller.signal }), undefined, { fetcher: hang });
  controller.abort();
  assert.equal((await pending).status, 408);
});

test("browser cancellation is silent; a later explicit retry can succeed", async () => {
  const controller = new AbortController();
  const pending = checkConnection({ signal: controller.signal, fetcher: hang });
  controller.abort();
  assert.deepEqual(await pending, { kind: "cancelled" });
  const retry = await checkConnection({ fetcher: async () => Response.json(variants[0].body) });
  assert.equal(retry.kind, "result");
});

test("browser deadline and network failures are distinct", async () => {
  assert.deepEqual(await checkConnection({ fetcher: hang, timeoutMs: 15 }), { kind: "error", code: "API_TIMEOUT" });
  assert.deepEqual(await checkConnection({ fetcher: async () => { throw new Error("private details"); } }), { kind: "error", code: "API_UNAVAILABLE" });
  assert.deepEqual(await checkConnection({ fetcher: async () => new Response("private HTML") }), { kind: "error", code: "INVALID_API_RESPONSE" });
});

test("only recognized error codes with matching statuses are accepted", async () => {
  for (const [code, { status }] of Object.entries(transportErrors)) {
    assert.deepEqual(await checkConnection({ fetcher: async () => Response.json({ error: { code, message: "private raw text" } }, { status }) }), { kind: "error", code });
  }
  assert.deepEqual(await checkConnection({ fetcher: async () => Response.json({ error: { code: "API_TIMEOUT" } }) }), { kind: "error", code: "INVALID_API_RESPONSE" });
});

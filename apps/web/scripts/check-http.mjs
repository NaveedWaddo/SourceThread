// Real HTTP checks: no browser, provider credentials, database resets, or shared ports.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { readFile, readdir, writeFile } from "node:fs/promises";
import { createServer } from "node:http";
import path from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { fileURLToPath } from "node:url";

const web = fileURLToPath(new URL("../", import.meta.url));
const backend = path.resolve(web, "../backend");
const nextCli = path.join(web, "node_modules/next/dist/bin/next");
const realApi = process.argv.includes("--real-api");
if (process.argv.slice(2).some((arg) => arg !== "--real-api")) {
  throw new Error("Usage: node scripts/check-http.mjs [--real-api]");
}
const children = new Set();
const generated = ["next-env.d.ts", "tsconfig.json"];
const before = await Promise.all(generated.map((file) => readFile(path.join(web, file), "utf8")));
let afterBuild;
let fixture;
const ready = { status: "ready", checks: { database: "ok", schema: "ok" } };
const id = "c6e71d09-012e-4a85-8be0-ed8ee0dc220a";
const endpoint = "/api/v1/health/ready";
let mode = { status: 200, body: ready };
let received;

async function listen(server, port = 0) {
  server.listen(port, "127.0.0.1");
  await once(server, "listening");
  return server.address().port;
}

async function unusedPort() {
  const reservation = createServer();
  const port = await listen(reservation);
  await new Promise((resolve) => reservation.close(resolve));
  return port;
}

function launch(command, args, cwd, extraEnv = {}) {
  const child = spawn(command, args, {
    cwd, env: { ...process.env, NEXT_TELEMETRY_DISABLED: "1", ...extraEnv },
    stdio: ["ignore", "pipe", "pipe"], windowsHide: true,
  });
  children.add(child);
  // Keep diagnostics local to the process; do not print backend environment/tracebacks.
  child.output = "";
  for (const stream of [child.stdout, child.stderr]) {
    stream.on("data", (chunk) => { child.output = (child.output + chunk).slice(-6_000); });
  }
  child.launchError = null;
  child.on("error", (error) => { child.launchError = error; });
  return child;
}

async function stop(child) {
  if (!child || !children.has(child)) return;
  if (child.exitCode === null && child.signalCode === null && child.pid) {
    const exited = once(child, "exit");
    if (process.platform === "win32") {
      // Kill only this script's child tree; never look up or stop by port/name.
      const killer = spawn("taskkill", ["/PID", String(child.pid), "/T", "/F"], {
        stdio: "ignore", windowsHide: true,
      });
      await once(killer, "exit");
    } else {
      child.kill("SIGTERM");
    }
    await Promise.race([exited, delay(5_000)]);
    if (child.exitCode === null && child.signalCode === null) {
      child.kill("SIGKILL");
      await Promise.race([exited, delay(2_000)]);
    }
    assert.ok(child.exitCode !== null || child.signalCode !== null, "Owned process did not stop");
  }
  children.delete(child);
}

async function get(origin, pathname = endpoint, options = {}) {
  return fetch(origin + pathname, { ...options, signal: AbortSignal.timeout(12_000), redirect: "manual" });
}

async function waitFor(child, origin, pathname) {
  for (let attempt = 0; attempt < 100; attempt++) {
    assert.ok(!child.launchError && child.exitCode === null && child.signalCode === null,
      "Owned server exited before startup; check local prerequisites/configuration");
    try {
      const response = await fetch(origin + pathname, { signal: AbortSignal.timeout(500) });
      await response.body?.cancel();
      if (response.status === 200) return;
    } catch { /* Server is still starting. */ }
    await delay(200);
  }
  throw new Error("Owned server did not become available within the startup deadline");
}

async function startWeb(apiOrigin) {
  const port = await unusedPort();
  const origin = `http://127.0.0.1:${port}`;
  const child = launch(process.execPath, [nextCli, "start", "--hostname", "127.0.0.1", "--port", String(port)], web, {
    SOURCETHREAD_HTTP_CHECK: "1", NODE_ENV: "production", API_ORIGIN: apiOrigin,
  });
  await waitFor(child, origin, "/");
  return { child, origin };
}

async function expectError(origin, status, code) {
  const response = await get(origin);
  assert.equal(response.status, status);
  assert.match(response.headers.get("cache-control"), /no-store/);
  const text = await response.text();
  assert.equal(JSON.parse(text).error.code, code);
  assert.ok(!text.includes("private"));
}

async function checkClientFiles(directory, internalOrigin) {
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const filename = path.join(directory, entry.name);
    if (entry.isDirectory()) await checkClientFiles(filename, internalOrigin);
    else if (entry.name.endsWith(".js")) {
      assert.ok(!(await readFile(filename, "utf8")).includes(internalOrigin), "API origin leaked into a client bundle");
    }
  }
}

try {
  fixture = createServer((request, response) => {
    received = { url: request.url, headers: request.headers };
    if (mode.hang) return;
    response.writeHead(mode.status, {
      "Content-Type": mode.html ? "text/html" : "application/json",
      "X-Request-ID": id, "Set-Cookie": "private=upstream",
      ...(mode.status === 302 ? { Location: "/private-redirect" } : {}),
    });
    response.end(mode.raw ?? JSON.stringify(mode.body));
  });
  const fixturePort = await listen(fixture);
  const fixtureOrigin = `http://127.0.0.1:${fixturePort}`;
  console.log("Building isolated production output…");
  const build = launch(process.execPath, [nextCli, "build"], web, {
    SOURCETHREAD_HTTP_CHECK: "1", NODE_ENV: "production", API_ORIGIN: fixtureOrigin,
  });
  try {
    const [exitCode] = await Promise.race([
      once(build, "exit"),
      delay(120_000, undefined, { ref: false }).then(() => { throw new Error("Build deadline exceeded"); }),
    ]);
    if (exitCode !== 0) throw new Error(`Production build failed:\n${build.output}`);
  } finally {
    afterBuild = await Promise.all(generated.map((file) => readFile(path.join(web, file), "utf8")));
  }
  const { child: fixtureWeb, origin } = await startWeb(fixtureOrigin);
  for (const body of [
    ready,
    { status: "not_ready", checks: { database: "unavailable" } },
    { status: "not_ready", checks: { database: "ok", schema: "missing" } },
    { status: "not_ready", checks: { database: "ok", schema: "revision_mismatch" } },
  ]) {
    mode = { status: body.status === "ready" ? 200 : 503, body: { ...body, extra: "private" } };
    const response = await get(origin, endpoint + "?token=private", {
      headers: { Authorization: "private", Cookie: "private=browser" },
    });
    assert.equal(response.status, mode.status);
    assert.deepEqual(await response.json(), body);
    assert.equal(response.headers.get("x-request-id"), id);
    assert.match(response.headers.get("cache-control"), /no-store/);
    assert.equal(response.headers.get("set-cookie"), null);
    assert.equal(received.url, endpoint);
    assert.equal(received.headers.authorization, undefined);
    assert.equal(received.headers.cookie, undefined);
  }
  for (const invalid of [
    { status: 502, html: true, raw: "<html>private upstream details</html>" },
    { status: 200, raw: "invalid private JSON" },
    { status: 503, body: ready },
    { status: 302, body: ready },
  ]) {
    mode = invalid;
    await expectError(origin, 502, "INVALID_API_RESPONSE");
  }
  mode = { hang: true };
  await expectError(origin, 504, "API_TIMEOUT");
  mode = { status: 200, body: ready };
  assert.equal((await get(origin)).status, 200);
  fixture.closeAllConnections();
  await new Promise((resolve) => fixture.close(resolve));
  await expectError(origin, 502, "API_UNAVAILABLE");
  await listen(fixture, fixturePort);
  assert.equal((await get(origin)).status, 200);
  const hidden = await get(origin, "/dev/connection");
  assert.equal(hidden.status, 404);
  await hidden.body?.cancel();
  const homepage = await (await get(origin, "/")).text();
  assert.ok(!homepage.includes("/dev/connection"));
  assert.ok(!homepage.includes(fixtureOrigin));
  await checkClientFiles(path.join(web, ".next-http-check/static"), fixtureOrigin);
  await stop(fixtureWeb);
  console.log("PASS: real Next route — readiness variants, sanitized failures, deadline, outage/recovery, production page gate, server-only origin.");

  if (realApi) {
    const python = path.join(backend, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
    const apiPort = await unusedPort();
    const apiOrigin = `http://127.0.0.1:${apiPort}`;
    const startApi = async () => {
      const api = launch(python, ["-m", "uvicorn", "sourcethread.main:app", "--host", "127.0.0.1",
        "--port", String(apiPort), "--loop", "asyncio:SelectorEventLoop", "--no-access-log"], backend);
      await waitFor(api, apiOrigin, "/api/v1/health/live");
      return api;
    };
    let api = await startApi();
    const actual = await get(apiOrigin);
    assert.equal(actual.status, 200, "Real API is not ready; configure the database and apply migrations first");
    assert.deepEqual(await actual.json(), ready);
    // The same build uses a different runtime origin: configuration was not baked in.
    const liveWeb = await startWeb(apiOrigin);
    for (let attempt = 0; attempt < 2; attempt++) {
      const response = await get(liveWeb.origin);
      assert.equal(response.status, 200);
      assert.deepEqual(await response.json(), ready);
      assert.match(response.headers.get("x-request-id"), /^[0-9a-f-]{36}$/i);
      if (attempt === 0) {
        await stop(api);
        await expectError(liveWeb.origin, 502, "API_UNAVAILABLE");
        api = await startApi();
      }
    }
    await stop(liveWeb.child);
    await stop(api);
    console.log("PASS: Next → real FastAPI → migrated PostgreSQL; owned API stop/restart recovery with unchanged web process.");
  } else {
    console.log("Real FastAPI/database check not requested; add --real-api after database setup.");
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
} finally {
  for (const child of children) await stop(child);
  fixture?.closeAllConnections();
  if (fixture?.listening) await new Promise((resolve) => fixture.close(resolve));
  // Next adjusts these generated references for distDir; preserve the normal dev setup.
  // Do not overwrite files edited since the build. Run only one check/build at a time.
  if (afterBuild) {
    for (const [index, file] of generated.entries()) {
      const filename = path.join(web, file);
      if (await readFile(filename, "utf8") === afterBuild[index]) await writeFile(filename, before[index]);
      else console.warn(`Preserved concurrent changes to ${file}; run typecheck to regenerate normal route references.`);
    }
  }
}

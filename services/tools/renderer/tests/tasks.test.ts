import assert from "node:assert/strict";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import type { AddressInfo } from "node:net";
import { z } from "zod";
import { startFileServer } from "../src/files";
import { createApp } from "../src/server";
import { Storage } from "../src/storage";
import {
  TaskFailure,
  TaskRunner,
  type Capability,
  type TaskEvent,
  type TaskStatus,
} from "../src/tasks";

const TOKEN = "t0ken";

function setup(handlers: Record<string, Capability<any>["handler"]>, maxConcurrency = 1) {
  const events: TaskEvent[] = [];
  const caps = new Map<string, Capability<any>>(
    Object.entries(handlers).map(([name, handler]) => [
      name,
      { name, description: name, maxConcurrency, input: z.object({ n: z.number().default(0) }), handler },
    ]),
  );
  const storage = new Storage(os.tmpdir());
  const runner = new TaskRunner(caps, { send: async (_url, event) => void events.push(event) }, storage);
  return { runner, events, caps };
}

async function until(check: () => boolean, ms = 2000): Promise<void> {
  const start = Date.now();
  while (!check()) {
    if (Date.now() - start > ms) throw new Error("timeout");
    await new Promise((r) => setTimeout(r, 5));
  }
}

const envelope = (id: string, capability = "x.work") => ({
  task_id: id,
  capability,
  input: {},
  callback_url: "http://cb/events",
});

test("success: progress then a succeeded event carrying the output", async () => {
  const { runner, events } = setup({ "x.work": async (ctx) => (ctx.progress(0.5, "half", { step: "a" }), { ok: 1 }) });
  runner.submit(envelope("a"));
  await until(() => runner.get("a")!.status === "succeeded");
  const kinds = events.map((e) => e.type);
  assert.deepEqual(kinds.filter((k) => k !== "progress"), ["succeeded"]);
  assert.deepEqual(events.at(-1)!.output, { ok: 1 });
  assert.ok(events.some((e) => e.data && (e.data as any).step === "a")); // data events are never throttled
});

test("submit is idempotent by task_id", async () => {
  let calls = 0;
  const { runner } = setup({ "x.work": async () => (calls++, {}) });
  runner.submit(envelope("same"));
  runner.submit(envelope("same"));
  await until(() => runner.get("same")!.status === "succeeded");
  assert.equal(calls, 1);
});

test("TaskFailure becomes a failed event with its code", async () => {
  const { runner, events } = setup({
    "x.work": async () => {
      throw new TaskFailure("bad_media", "không đọc được", true);
    },
  });
  runner.submit(envelope("f"));
  await until(() => runner.get("f")!.status === "failed");
  assert.deepEqual(events.at(-1)!.error, { code: "bad_media", message: "không đọc được", retryable: true });
});

test("max concurrency is respected and the queue drains", async () => {
  let running = 0;
  let peak = 0;
  const { runner } = setup({
    "x.work": async () => {
      running += 1;
      peak = Math.max(peak, running);
      await new Promise((r) => setTimeout(r, 20));
      running -= 1;
      return {};
    },
  });
  for (const id of ["1", "2", "3"]) runner.submit(envelope(id));
  await until(() => ["1", "2", "3"].every((id) => runner.get(id)!.status === "succeeded"));
  assert.equal(peak, 1);
});

test("cancel aborts a running task and a queued one", async () => {
  const { runner, events } = setup({
    "x.work": (ctx) =>
      new Promise((_, reject) => ctx.signal.addEventListener("abort", () => reject(new DOMException("c", "AbortError")))),
  });
  runner.submit(envelope("run"));
  runner.submit(envelope("queued"));
  await until(() => runner.get("run")!.status === "running");
  runner.cancel("queued");
  runner.cancel("run");
  await until(() => ["run", "queued"].every((id) => runner.get(id)!.status === "cancelled"));
  assert.equal(events.filter((e) => e.type === "cancelled").length, 2);
});

test("bad input is rejected at submit with a ZodError", () => {
  const { runner } = setup({ "x.work": async () => ({}) });
  assert.throws(() => runner.submit({ ...envelope("bad"), input: { n: "no" } }));
});

test("HTTP contract: health, manifest, auth, 202, state, 404/422", async () => {
  const { runner, caps } = setup({ "x.work": async () => ({ done: true }) });
  const server = createApp(runner, caps, TOKEN).listen(0, "127.0.0.1");
  await new Promise((r) => server.once("listening", r));
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const auth = { authorization: `Bearer ${TOKEN}`, "content-type": "application/json" };
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    const manifest = await (await fetch(`${base}/manifest`)).json();
    assert.equal(manifest.capabilities[0].name, "x.work");
    assert.equal(manifest.capabilities[0].input_schema.type, "object");

    const post = (body: unknown, headers = auth) =>
      fetch(`${base}/v1/tasks`, { method: "POST", headers, body: JSON.stringify(body) });
    assert.equal((await post(envelope("h"), { "content-type": "application/json" } as any)).status, 401);
    assert.equal((await post(envelope("h"))).status, 202);
    assert.equal((await post({ ...envelope("u"), capability: "nope.nope" })).status, 404);
    assert.equal((await post({ ...envelope("v"), input: { n: "x" } })).status, 422);
    await until(() => runner.get("h")!.status === ("succeeded" as TaskStatus));
    const state = await (await fetch(`${base}/v1/tasks/h`, { headers: auth })).json();
    assert.equal(state.status, "succeeded");
    assert.deepEqual(state.output, { done: true });
    assert.equal((await fetch(`${base}/v1/tasks/missing`, { headers: auth })).status, 404);
  } finally {
    server.close();
  }
});

test("storage refuses paths that escape the root", () => {
  const storage = new Storage("/srv/storage");
  assert.equal(storage.resolve("projects/a/b.mp4"), "/srv/storage/projects/a/b.mp4");
  assert.throws(() => storage.resolve("../etc/passwd"));
  assert.throws(() => storage.resolve("a/../../b"));
});

test("file server: Range, traversal guard, fonts", async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), "renderer-"));
  const fonts = await fs.mkdtemp(path.join(os.tmpdir(), "fonts-"));
  await fs.mkdir(path.join(dir, "cache"), { recursive: true });
  await fs.writeFile(path.join(dir, "cache", "a.wav"), "0123456789");
  await fs.writeFile(path.join(fonts, "F.ttf"), "font");
  await fs.writeFile(path.join(os.tmpdir(), "secret.txt"), "secret");
  const files = await startFileServer(new Storage(dir), fonts);
  try {
    const full = await fetch(`${files.base}/storage/cache/a.wav`);
    assert.equal(await full.text(), "0123456789");
    const part = await fetch(`${files.base}/storage/cache/a.wav`, { headers: { range: "bytes=2-4" } });
    assert.equal(part.status, 206);
    assert.equal(await part.text(), "234");
    assert.equal(part.headers.get("content-range"), "bytes 2-4/10");
    assert.equal((await fetch(`${files.base}/storage/cache/a.wav`, { headers: { range: "bytes=99-" } })).status, 416);
    assert.equal((await fetch(`${files.base}/storage/..%2Fsecret.txt`)).status, 404);
    assert.equal((await fetch(`${files.base}/storage/nope.wav`)).status, 404);
    assert.equal(await (await fetch(`${files.base}/fonts/F.ttf`)).text(), "font");
    assert.equal((await fetch(`${files.base}/fonts/..%2F..%2Fsecret.txt`)).status, 404);
  } finally {
    await files.close();
  }
});

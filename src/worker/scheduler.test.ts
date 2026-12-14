import test from "node:test";
import assert from "node:assert/strict";
import {
  JobScheduler,
  positiveInt,
  renderConcurrencyForPosts,
  type SchedulerJob,
} from "./scheduler";

type TestJob = SchedulerJob & { label: string };

function deferred() {
  let resolve!: () => void;
  let reject!: (error: Error) => void;
  const promise = new Promise<void>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

const allJobs: TestJob[] = [
  { kind: "plan", id: "plan-1", createdAt: "2026-01-01T00:00:00.000Z", label: "plan" },
  { kind: "post", id: "post-1", createdAt: "2026-01-01T00:00:01.000Z", label: "post 1" },
  { kind: "post", id: "post-2", createdAt: "2026-01-01T00:00:02.000Z", label: "post 2" },
  { kind: "post", id: "post-3", createdAt: "2026-01-01T00:00:03.000Z", label: "post 3" },
];

const flush = () => new Promise((resolve) => setTimeout(resolve, 0));

test("scheduler chạy đúng số job mỗi loại và không claim trùng", async () => {
  const started: string[] = [];
  const pending = new Map<string, ReturnType<typeof deferred>>();
  const scheduler = new JobScheduler<TestJob>({
    limits: { plan: 1, post: 2 },
    list: async () => allJobs.filter((job) => !started.includes(job.id)),
    run: (job) => {
      started.push(job.id);
      const gate = deferred();
      pending.set(job.id, gate);
      return gate.promise;
    },
    intervalMs: 60_000,
  });

  try {
    await scheduler.tick();
    await scheduler.tick();

    assert.deepEqual(started.sort(), ["plan-1", "post-1", "post-2"]);
    assert.deepEqual(scheduler.status().active, { plan: 1, post: 2 });

    pending.get("post-1")?.resolve();
    await flush();
    await flush();

    assert.ok(started.includes("post-3"));
    assert.equal(started.filter((id) => id === "post-1").length, 1);
    assert.deepEqual(scheduler.status().active, { plan: 1, post: 2 });
  } finally {
    for (const gate of pending.values()) gate.resolve();
    await flush();
    await scheduler.stop();
  }
});

test("scheduler không dừng khi một job lỗi", async () => {
  const started: string[] = [];
  const errors: string[] = [];
  const scheduler = new JobScheduler<TestJob>({
    limits: { post: 1 },
    list: async () =>
      allJobs.filter((job) => job.kind === "post" && !started.includes(job.id)),
    run: async (job) => {
      started.push(job.id);
      if (job.id === "post-1") throw new Error(`boom ${job.id}`);
    },
    onError: (error) => errors.push(error instanceof Error ? error.message : String(error)),
    intervalMs: 60_000,
  });

  try {
    await scheduler.tick();
    await flush();
    await flush();
    await scheduler.tick();

    assert.equal(started[0], "post-1");
    assert.ok(started.includes("post-2"));
    assert.ok(errors.some((message) => message.includes("boom post-1")));
    assert.deepEqual(scheduler.status().active, { post: 0 });
  } finally {
    await scheduler.stop();
  }
});

test("positiveInt chỉ nhận số nguyên dương", () => {
  assert.equal(positiveInt(undefined, 2), 2);
  assert.equal(positiveInt("0", 2), 2);
  assert.equal(positiveInt("3", 2), 3);
  assert.equal(positiveInt("2.9", 2), 2);
});

test("renderConcurrencyForPosts chia ngân sách frame cho số video", () => {
  const before = {
    RENDER_BUDGET: process.env.RENDER_BUDGET,
    RENDER_CONCURRENCY: process.env.RENDER_CONCURRENCY,
    POST_CONCURRENCY: process.env.POST_CONCURRENCY,
  };
  try {
    process.env.RENDER_BUDGET = "6";
    process.env.RENDER_CONCURRENCY = "4";
    process.env.POST_CONCURRENCY = "2";
    assert.equal(renderConcurrencyForPosts(), 3);

    process.env.POST_CONCURRENCY = "1";
    assert.equal(renderConcurrencyForPosts(), 4);

    process.env.RENDER_BUDGET = "2";
    assert.equal(renderConcurrencyForPosts(), 2);
  } finally {
    for (const [key, value] of Object.entries(before)) {
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  }
});

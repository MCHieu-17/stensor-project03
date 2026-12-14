/** Task runner implementing the Agent Contract (see docs/agent-contract.md) for Node services. */
import { z } from "zod";
import type { Storage } from "./storage";

export type Json = Record<string, unknown>;
export type TaskStatus = "queued" | "running" | "succeeded" | "failed" | "cancelled";

export interface TaskEnvelope {
  task_id: string;
  capability: string;
  input: Json;
  callback_url?: string | null;
  storage_prefix?: string;
}

export interface TaskError {
  code: string;
  message: string;
  retryable: boolean;
}

export interface TaskState {
  task_id: string;
  capability: string;
  status: TaskStatus;
  progress: number;
  message: string | null;
  output: Json | null;
  error: TaskError | null;
  started_at: string | null;
  finished_at: string | null;
}

export interface TaskEvent {
  task_id: string;
  type: "progress" | "log" | "succeeded" | "failed" | "cancelled";
  at: string;
  progress?: number;
  message?: string;
  data?: Json;
  output?: Json;
  error?: TaskError;
}

export interface EventSink {
  send(url: string, event: TaskEvent): Promise<void>;
}

export class TaskFailure extends Error {
  constructor(
    readonly code: string,
    message: string,
    readonly retryable = false,
  ) {
    super(message);
  }
}

export interface TaskContext {
  taskId: string;
  storage: Storage;
  /** Aborted when the orchestrator cancels the task. */
  signal: AbortSignal;
  progress(fraction: number, message?: string, data?: Json): void;
}

export interface Capability<I = unknown> {
  name: string;
  description: string;
  maxConcurrency: number;
  input: z.ZodType<I>;
  handler(ctx: TaskContext, input: I): Promise<Json>;
}

export class UnknownCapability extends Error {}

class Semaphore {
  private waiting: Array<() => void> = [];
  private free: number;
  constructor(size: number) {
    this.free = size;
  }
  async acquire(signal: AbortSignal): Promise<void> {
    if (this.free > 0) {
      this.free -= 1;
      return;
    }
    await new Promise<void>((resolve, reject) => {
      const onAbort = () => {
        this.waiting = this.waiting.filter((w) => w !== grant);
        reject(new DOMException("cancelled", "AbortError"));
      };
      const grant = () => {
        signal.removeEventListener("abort", onAbort);
        resolve();
      };
      signal.addEventListener("abort", onAbort, { once: true });
      this.waiting.push(grant);
    });
  }
  release(): void {
    const next = this.waiting.shift();
    if (next) next();
    else this.free += 1;
  }
}

/** POSTs events with a bearer token. Terminal events are retried; progress is best-effort. */
export class HttpEventSink implements EventSink {
  constructor(
    private readonly token: string,
    private readonly retries = 5,
    private readonly backoffMs = 500,
  ) {}

  async send(url: string, event: TaskEvent): Promise<void> {
    const terminal = event.type !== "progress" && event.type !== "log";
    const attempts = terminal ? this.retries : 1;
    for (let attempt = 0; attempt < attempts; attempt += 1) {
      try {
        const res = await fetch(url, {
          method: "POST",
          headers: { "content-type": "application/json", authorization: `Bearer ${this.token}` },
          body: JSON.stringify(event),
          signal: AbortSignal.timeout(5000),
        });
        if (res.status < 400) return;
        if (res.status < 500 && res.status !== 429) return;
      } catch {
        /* retry below */
      }
      if (attempt + 1 < attempts) await new Promise((r) => setTimeout(r, this.backoffMs * 2 ** attempt));
    }
  }
}

interface Entry {
  envelope: TaskEnvelope;
  state: TaskState;
  abort: AbortController;
  lastProgress: number;
}

const PROGRESS_MIN_INTERVAL_MS = 500;
const MAX_FINISHED = 1000;

export class TaskRunner {
  private readonly tasks = new Map<string, Entry>();
  private readonly semaphores = new Map<string, Semaphore>();
  private readonly pending = new Set<Promise<void>>();

  constructor(
    private readonly capabilities: Map<string, Capability<any>>,
    private readonly sink: EventSink,
    private readonly storage: Storage,
  ) {
    for (const cap of capabilities.values()) {
      this.semaphores.set(cap.name, new Semaphore(cap.maxConcurrency));
    }
  }

  /** Idempotent by `task_id`. Throws `UnknownCapability` / `ZodError` for a bad envelope. */
  submit(envelope: TaskEnvelope): TaskState {
    const existing = this.tasks.get(envelope.task_id);
    if (existing) return existing.state;
    const capability = this.capabilities.get(envelope.capability);
    if (!capability) throw new UnknownCapability(envelope.capability);
    const input = capability.input.parse(envelope.input);

    const entry: Entry = {
      envelope,
      abort: new AbortController(),
      lastProgress: 0,
      state: {
        task_id: envelope.task_id,
        capability: envelope.capability,
        status: "queued",
        progress: 0,
        message: null,
        output: null,
        error: null,
        started_at: null,
        finished_at: null,
      },
    };
    this.tasks.set(envelope.task_id, entry);
    const run = this.run(entry, capability, input).finally(() => this.pending.delete(run));
    this.pending.add(run);
    this.evict();
    return entry.state;
  }

  get(taskId: string): TaskState | undefined {
    return this.tasks.get(taskId)?.state;
  }

  cancel(taskId: string): TaskState | undefined {
    const entry = this.tasks.get(taskId);
    if (!entry) return undefined;
    if (!isTerminal(entry.state.status)) entry.abort.abort();
    return entry.state;
  }

  async shutdown(): Promise<void> {
    for (const entry of this.tasks.values()) entry.abort.abort();
    await Promise.allSettled([...this.pending]);
  }

  private async run(entry: Entry, capability: Capability<any>, input: unknown): Promise<void> {
    const { state, envelope } = entry;
    const semaphore = this.semaphores.get(capability.name)!;
    let acquired = false;
    try {
      await semaphore.acquire(entry.abort.signal);
      acquired = true;
      state.status = "running";
      state.started_at = new Date().toISOString();
      this.emit(entry, { type: "progress", progress: 0, message: "started" });

      const ctx: TaskContext = {
        taskId: envelope.task_id,
        storage: this.storage,
        signal: entry.abort.signal,
        progress: (fraction, message, data) => {
          const now = Date.now();
          const value = Math.min(1, Math.max(0, fraction));
          state.progress = value;
          if (message) state.message = message;
          if (!data && value < 1 && now - entry.lastProgress < PROGRESS_MIN_INTERVAL_MS) return;
          entry.lastProgress = now;
          this.emit(entry, { type: "progress", progress: value, message, data });
        },
      };
      const output = await capability.handler(ctx, input);
      if (entry.abort.signal.aborted) throw new DOMException("cancelled", "AbortError");
      state.output = output;
      state.progress = 1;
      await this.finish(entry, "succeeded", { type: "succeeded", progress: 1, output });
    } catch (error) {
      if (entry.abort.signal.aborted || (error as Error)?.name === "AbortError") {
        await this.finish(entry, "cancelled", { type: "cancelled" });
      } else {
        const failure =
          error instanceof TaskFailure
            ? { code: error.code, message: error.message, retryable: error.retryable }
            : { code: "internal_error", message: errorText(error), retryable: false };
        state.error = failure;
        await this.finish(entry, "failed", { type: "failed", error: failure });
      }
    } finally {
      if (acquired) semaphore.release();
    }
  }

  private async finish(
    entry: Entry,
    status: TaskStatus,
    event: Omit<TaskEvent, "task_id" | "at">,
  ): Promise<void> {
    entry.state.status = status;
    entry.state.finished_at = new Date().toISOString();
    await this.send(entry, event); // terminal events are awaited so the retry loop can finish
  }

  private emit(entry: Entry, event: Omit<TaskEvent, "task_id" | "at">): void {
    void this.send(entry, event);
  }

  private async send(entry: Entry, event: Omit<TaskEvent, "task_id" | "at">): Promise<void> {
    const url = entry.envelope.callback_url;
    if (!url) return;
    const body = { ...event, task_id: entry.envelope.task_id, at: new Date().toISOString() };
    await this.sink.send(url, body as TaskEvent).catch(() => undefined);
  }

  private evict(): void {
    if (this.tasks.size <= MAX_FINISHED) return;
    for (const [id, entry] of this.tasks) {
      if (this.tasks.size <= MAX_FINISHED) break;
      if (isTerminal(entry.state.status)) this.tasks.delete(id);
    }
  }
}

export function isTerminal(status: TaskStatus): boolean {
  return status === "succeeded" || status === "failed" || status === "cancelled";
}

export function errorText(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

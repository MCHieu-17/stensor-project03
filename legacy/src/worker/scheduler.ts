export type SchedulerJob = {
  kind: string;
  id: string;
  createdAt: string;
};

export type SchedulerStatus = {
  active: Record<string, number>;
  limits: Record<string, number>;
};

type Options<T extends SchedulerJob> = {
  limits: Record<string, number>;
  list: () => Promise<T[]>;
  run: (job: T) => Promise<void>;
  intervalMs?: number;
  onError?: (error: unknown, job?: T) => void;
};

/**
 * Small in-process scheduler. One worker process owns the queue, so a Set of
 * claimed ids is enough to prevent duplicate claims. Jobs are grouped by kind
 * so a burst of 3 videos does not starve planning jobs (and vice versa).
 */
export class JobScheduler<T extends SchedulerJob> {
  private readonly limits: Record<string, number>;
  private readonly list: () => Promise<T[]>;
  private readonly run: (job: T) => Promise<void>;
  private readonly intervalMs: number;
  private readonly onError?: (error: unknown, job?: T) => void;
  private readonly active = new Map<string, number>();
  private readonly claimed = new Set<string>();
  private timer: NodeJS.Timeout | null = null;
  private ticking = false;
  private stopped = false;

  constructor(options: Options<T>) {
    this.limits = { ...options.limits };
    this.list = options.list;
    this.run = options.run;
    this.intervalMs = options.intervalMs ?? 1200;
    this.onError = options.onError;
  }

  start(): void {
    if (this.stopped || this.timer) return;
    void this.tick();
    this.timer = setInterval(() => void this.tick(), this.intervalMs);
  }

  async stop(waitMs = 0): Promise<void> {
    this.stopped = true;
    if (this.timer) {
      clearInterval(this.timer);
      this.timer = null;
    }
    if (waitMs > 0) await this.drain(waitMs);
  }

  /** Waits for active jobs, without claiming new ones. */
  async drain(waitMs: number): Promise<void> {
    const deadline = Date.now() + waitMs;
    while (this.totalActive() > 0 && Date.now() < deadline) {
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
  }

  async tick(): Promise<void> {
    if (this.ticking || this.stopped) return;
    this.ticking = true;
    try {
      const jobs = await this.list();
      for (const kind of Object.keys(this.limits)) {
        const limit = Math.max(0, this.limits[kind] ?? 0);
        while ((this.active.get(kind) ?? 0) < limit) {
          const job = jobs.find(
            (candidate) => candidate.kind === kind && !this.claimed.has(candidate.id),
          );
          if (!job) break;
          this.launch(job);
        }
      }
    } catch (error) {
      this.onError?.(error);
    } finally {
      this.ticking = false;
    }
  }

  status(): SchedulerStatus {
    const active: Record<string, number> = {};
    for (const kind of Object.keys(this.limits)) {
      active[kind] = this.active.get(kind) ?? 0;
    }
    return { active, limits: { ...this.limits } };
  }

  private totalActive(): number {
    let total = 0;
    for (const count of this.active.values()) total += count;
    return total;
  }

  private launch(job: T): void {
    this.claimed.add(job.id);
    this.active.set(job.kind, (this.active.get(job.kind) ?? 0) + 1);
    void this.run(job)
      .catch((error) => this.onError?.(error, job))
      .finally(() => {
        this.claimed.delete(job.id);
        this.active.set(job.kind, Math.max(0, (this.active.get(job.kind) ?? 1) - 1));
        void this.tick();
      });
  }
}

export function positiveInt(value: string | undefined, fallback: number): number {
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed >= 1 ? Math.floor(parsed) : fallback;
}

/** Frames per render, chosen so concurrent renders share a fixed budget. */
export function renderConcurrencyForPosts(): number {
  const budget = positiveInt(process.env.RENDER_BUDGET, 6);
  const max = positiveInt(process.env.RENDER_CONCURRENCY, 4);
  const posts = positiveInt(process.env.POST_CONCURRENCY, 2);
  return Math.max(1, Math.min(max, Math.floor(budget / Math.max(1, posts))));
}

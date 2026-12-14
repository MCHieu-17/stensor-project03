import path from "node:path";
import { CACHE_DIR, readJson, writeJsonAtomic } from "../core/store";
import { nowIso } from "../core/util";

export const RESEARCH_CACHE_DIR = path.join(CACHE_DIR, "research");
export const USAGE_FILE = path.join(RESEARCH_CACHE_DIR, "usage.json");

export interface UsageDay {
  credits: number;
  searches: number;
  projects: number;
}

export interface UsageLedger {
  version: 1;
  month: string;
  days: Record<string, UsageDay>;
  quotaExhaustedAt?: string;
}

export type UsagePatch = {
  credits?: number;
  searches?: number;
  projects?: number;
};

function timeZone(): string {
  return process.env.TZ?.trim() || "Asia/Ho_Chi_Minh";
}

/** YYYY-MM-DD in the app timezone, so the daily budget resets at local midnight. */
export function usageDateKey(date = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: timeZone(),
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(date);
}

export function usageMonthKey(date = new Date()): string {
  return usageDateKey(date).slice(0, 7);
}

function emptyLedger(date = new Date()): UsageLedger {
  return { version: 1, month: usageMonthKey(date), days: {} };
}

function normalize(raw: unknown): UsageLedger {
  const current = emptyLedger();
  if (!raw || typeof raw !== "object") return current;

  const source = raw as Partial<UsageLedger>;
  if (source.month !== current.month) return current;

  const days: Record<string, UsageDay> = {};
  for (const [day, value] of Object.entries(source.days ?? {})) {
    if (!value || typeof value !== "object") continue;
    const item = value as Partial<UsageDay>;
    days[day] = {
      credits: Math.max(0, Number(item.credits) || 0),
      searches: Math.max(0, Math.floor(Number(item.searches) || 0)),
      projects: Math.max(0, Math.floor(Number(item.projects) || 0)),
    };
  }

  return {
    version: 1,
    month: current.month,
    days,
    quotaExhaustedAt:
      typeof source.quotaExhaustedAt === "string" ? source.quotaExhaustedAt : undefined,
  };
}

export function dailyCreditLimit(): number {
  const value = Number(process.env.RESEARCH_DAILY_CREDIT_LIMIT ?? 25);
  if (!Number.isFinite(value) || value <= 0) return Number.POSITIVE_INFINITY;
  return Math.floor(value);
}

let chain: Promise<unknown> = Promise.resolve();

function serialize<T>(fn: () => Promise<T>): Promise<T> {
  const next = chain.then(fn, fn);
  chain = next.then(
    () => undefined,
    () => undefined,
  );
  return next;
}

export async function readUsage(file = USAGE_FILE): Promise<UsageLedger> {
  try {
    return normalize(await readJson<unknown>(file));
  } catch (error) {
    const code = (error as NodeJS.ErrnoException).code;
    if (code !== "ENOENT") console.warn("[research] không đọc được usage.json:", error);
    return emptyLedger();
  }
}

export function dayUsage(ledger: UsageLedger, date = usageDateKey()): UsageDay {
  return ledger.days[date] ?? { credits: 0, searches: 0, projects: 0 };
}

export function remainingCredits(ledger: UsageLedger, limit = dailyCreditLimit()): number {
  if (!Number.isFinite(limit)) return Number.POSITIVE_INFINITY;
  return Math.max(0, limit - dayUsage(ledger).credits);
}

/** Pure check used by tests and by the collector before each query. */
export function canSpend(
  ledger: UsageLedger,
  estimatedCredits: number,
  limit = dailyCreditLimit(),
): boolean {
  if (!Number.isFinite(limit)) return true;
  if (ledger.quotaExhaustedAt) return false;
  return dayUsage(ledger).credits + Math.max(0, estimatedCredits) <= limit;
}

export async function recordUsage(
  patch: UsagePatch,
  file = USAGE_FILE,
): Promise<UsageLedger> {
  return serialize(async () => {
    const ledger = await readUsage(file);
    const key = usageDateKey();
    const current = ledger.days[key] ?? { credits: 0, searches: 0, projects: 0 };
    ledger.days[key] = {
      credits: current.credits + Math.max(0, Number(patch.credits) || 0),
      searches: current.searches + Math.max(0, Math.floor(Number(patch.searches) || 0)),
      projects: current.projects + Math.max(0, Math.floor(Number(patch.projects) || 0)),
    };
    await writeJsonAtomic(file, ledger);
    return ledger;
  });
}

export async function markQuotaExhausted(file = USAGE_FILE): Promise<void> {
  await serialize(async () => {
    const ledger = await readUsage(file);
    ledger.quotaExhaustedAt = nowIso();
    await writeJsonAtomic(file, ledger);
  });
}

export async function usageSummary(file = USAGE_FILE): Promise<{
  ledger: UsageLedger;
  today: string;
  todayUsage: UsageDay;
  monthCredits: number;
  dailyLimit: number;
  remainingToday: number;
}> {
  const ledger = await readUsage(file);
  const today = usageDateKey();
  const monthCredits = Object.values(ledger.days).reduce((sum, day) => sum + day.credits, 0);
  const limit = dailyCreditLimit();
  return {
    ledger,
    today,
    todayUsage: dayUsage(ledger, today),
    monthCredits,
    dailyLimit: limit,
    remainingToday: remainingCredits(ledger, limit),
  };
}

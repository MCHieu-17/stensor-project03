import fs from "node:fs/promises";
import path from "node:path";
import { z } from "zod";
import { CACHE_DIR, projectDir, readJson, writeJsonAtomic } from "../core/store";
import { sha256 } from "../core/util";
import {
  researchBundleSchema,
  researchDecisionSchema,
  researchRecordSchema,
  type ResearchBundle,
  type ResearchDecision,
  type ResearchRecord,
} from "./schema";
import { RESEARCH_CACHE_DIR, usageDateKey } from "./usage";

const cacheEntrySchema = z.object({
  version: z.literal(1),
  key: z.string(),
  bundle: researchBundleSchema,
  cachedAt: z.string(),
});

const decisionEntrySchema = z.object({
  version: z.literal(1),
  key: z.string(),
  decision: researchDecisionSchema,
  cachedAt: z.string(),
});

export function researchDir(projectId: string): string {
  return path.join(projectDir(projectId), "research");
}

export function researchRecordPath(projectId: string, attemptId: string): string {
  const safe = path.basename(attemptId);
  return path.join(researchDir(projectId), `${safe}.json`);
}

export async function readResearchRecord(
  projectId: string,
  attemptId: string,
): Promise<ResearchRecord | null> {
  try {
    const raw = await readJson<unknown>(researchRecordPath(projectId, attemptId));
    const parsed = researchRecordSchema.safeParse(raw);
    return parsed.success ? parsed.data : null;
  } catch {
    return null;
  }
}

export async function writeResearchRecord(
  projectId: string,
  attemptId: string,
  record: ResearchRecord,
): Promise<void> {
  const file = researchRecordPath(projectId, attemptId);
  await fs.mkdir(path.dirname(file), { recursive: true });
  await writeJsonAtomic(file, record);
}

export function researchCacheKey(decision: ResearchDecision, provider: string): string {
  const queries = [...decision.queries]
    .map((query) => ({
      q: query.q.trim().toLowerCase(),
      lang: query.lang,
      topic: query.topic,
      timeRange: query.timeRange,
    }))
    .sort((a, b) => a.q.localeCompare(b.q));
  return sha256(
    JSON.stringify({
      provider,
      queries,
      mustVerify: decision.mustVerify.map((item) => item.toLowerCase()).sort(),
    }),
  );
}

function hours(value: string | undefined, fallback: number): number {
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : fallback;
}

/** News/current topics get a shorter cache so a follow-up run can see updates. */
export function cacheTtlHours(bundle: ResearchBundle): number {
  const news = bundle.decision.queries.some(
    (query) => query.topic === "news" || query.timeRange === "day" || query.timeRange === "week",
  );
  return news
    ? hours(process.env.RESEARCH_NEWS_CACHE_TTL_HOURS, 24)
    : hours(process.env.RESEARCH_CACHE_TTL_HOURS, 168);
}

function fresh(cachedAt: string, maxAgeHours: number): boolean {
  if (maxAgeHours <= 0) return false;
  const at = new Date(cachedAt).getTime();
  if (Number.isNaN(at)) return false;
  return Date.now() - at <= maxAgeHours * 3_600_000;
}

export async function readResearchCache(key: string): Promise<ResearchBundle | null> {
  try {
    const raw = await readJson<unknown>(path.join(RESEARCH_CACHE_DIR, `${key}.json`));
    const parsed = cacheEntrySchema.safeParse(raw);
    if (!parsed.success) return null;
    if (!fresh(parsed.data.cachedAt, cacheTtlHours(parsed.data.bundle))) return null;
    return { ...parsed.data.bundle, cached: true };
  } catch {
    return null;
  }
}

export async function writeResearchCache(
  key: string,
  bundle: ResearchBundle,
): Promise<void> {
  await fs.mkdir(RESEARCH_CACHE_DIR, { recursive: true });
  await writeJsonAtomic(path.join(RESEARCH_CACHE_DIR, `${key}.json`), {
    version: 1,
    key,
    bundle: { ...bundle, cached: false },
    cachedAt: new Date().toISOString(),
  });
}

export function decisionCacheKey(
  policy: string,
  idea: string,
  feedback: string | undefined,
): string {
  return sha256(
    JSON.stringify({
      version: 2,
      policy,
      idea: idea.trim().toLowerCase(),
      feedback: (feedback ?? "").trim().toLowerCase(),
      day: usageDateKey(),
    }),
  );
}

export async function readDecisionCache(key: string): Promise<ResearchDecision | null> {
  try {
    const raw = await readJson<unknown>(
      path.join(RESEARCH_CACHE_DIR, "decisions", `${key}.json`),
    );
    const parsed = decisionEntrySchema.safeParse(raw);
    if (!parsed.success) return null;
    if (!fresh(parsed.data.cachedAt, 24)) return null;
    return parsed.data.decision;
  } catch {
    return null;
  }
}

export async function writeDecisionCache(
  key: string,
  decision: ResearchDecision,
): Promise<void> {
  const dir = path.join(RESEARCH_CACHE_DIR, "decisions");
  await fs.mkdir(dir, { recursive: true });
  await writeJsonAtomic(path.join(dir, `${key}.json`), {
    version: 1,
    key,
    decision,
    cachedAt: new Date().toISOString(),
  });
}

/** Exposed for tests and scripts. */
export { CACHE_DIR };

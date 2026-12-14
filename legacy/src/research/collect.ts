import { completeJson, isMockAgents } from "../llm/client";
import { getSearchProvider, isSearchConfigured, searchDepth } from "./search";
import { isQuotaError, type SearchHit } from "./search/types";
import { nowIso, truncate } from "../core/util";
import type { PlanVariant } from "../video/spec";
import {
  buildBriefSystem,
  buildBriefUser,
  buildResearchSystem,
  buildResearchUser,
  type BriefHit,
} from "./prompt";
import {
  researchBriefSchema,
  researchDecisionWireSchema,
  type ResearchBrief,
  type ResearchBundle,
  type ResearchDecision,
  type ResearchMeta,
  type ResearchPolicy,
  type ResearchRecord,
} from "./schema";
import { publisherFromUrl } from "./sources";
import {
  decisionCacheKey,
  readDecisionCache,
  readResearchCache,
  researchCacheKey,
  writeDecisionCache,
  writeResearchCache,
} from "./store";
import {
  dailyCreditLimit,
  dayUsage,
  markQuotaExhausted,
  readUsage,
  recordUsage,
} from "./usage";

const DEFAULT_EXCLUDED_DOMAINS = [
  "facebook.com",
  "x.com",
  "twitter.com",
  "tiktok.com",
  "instagram.com",
  "pinterest.com",
  "quora.com",
  "reddit.com",
  "linkedin.com",
  "youtube.com",
];

const MAX_SOURCES = 10;

export type ResearchInput = {
  idea: string;
  feedback?: string;
  previous?: PlanVariant[];
  policy: ResearchPolicy;
  force?: boolean;
};

export type ResearchResult = {
  record: ResearchRecord;
  meta: ResearchMeta;
};

function maxQueries(): number {
  const value = Number(process.env.RESEARCH_MAX_SEARCHES ?? 3);
  if (!Number.isFinite(value)) return 3;
  return Math.max(1, Math.min(4, Math.floor(value)));
}

function estimatedCredits(): number {
  return searchDepth() === "advanced" ? 2 : 1;
}

function metaFor(
  policy: ResearchPolicy,
  decision: ResearchDecision,
  status: ResearchMeta["status"],
  extra: Partial<ResearchMeta> = {},
): ResearchMeta {
  return {
    policy,
    status,
    needsSearch: decision.needsSearch,
    reason: decision.reason,
    at: nowIso(),
    ...extra,
  };
}

function skipDecision(reason: string): ResearchDecision {
  return {
    needsSearch: false,
    reason,
    confidence: "high",
    queries: [],
    mustVerify: [],
  };
}

function enforcePolicy(
  decision: ResearchDecision,
  input: ResearchInput,
): ResearchDecision {
  const queries = decision.queries
    .filter((query) => query.q.trim().length >= 3)
    .filter(
      (query, index, all) =>
        all.findIndex((item) => item.q.trim().toLowerCase() === query.q.trim().toLowerCase()) ===
        index,
    )
    .slice(0, maxQueries());

  if (input.policy === "always" && !decision.needsSearch) {
    return {
      ...decision,
      needsSearch: true,
      reason: decision.reason || "Dự án yêu cầu luôn tìm thông tin mới.",
      queries:
        queries.length > 0
          ? queries
          : [{ q: input.idea, lang: "vi", topic: "general", timeRange: "any" }],
    };
  }

  if (!decision.needsSearch) {
    // If the editor is not confident that the topic is stable, verify it once
    // instead of silently writing from the model's possibly stale knowledge.
    if (input.policy === "auto" && decision.confidence !== "high") {
      return {
        ...decision,
        needsSearch: true,
        reason: decision.reason,
        queries: [{ q: input.idea, lang: "vi", topic: "general", timeRange: "any" }],
      };
    }
    return { ...decision, needsSearch: false, queries: [] };
  }

  return {
    ...decision,
    needsSearch: true,
    queries:
      queries.length > 0
        ? queries
        : [{ q: input.idea, lang: "vi", topic: "general", timeRange: "any" }],
  };
}

/**
 * Agent 00 decides whether this topic needs fresh web data and, if so, which
 * queries to run. The runtime executes the decision; the model is not given
 * tools directly, so the pipeline stays compatible with any JSON-mode model.
 */
export async function decideResearch(input: ResearchInput): Promise<ResearchDecision> {
  if (input.policy === "off") return skipDecision("Dự án đang tắt tìm thông tin web.");
  if (isMockAgents()) return skipDecision("Chế độ thử nghiệm, không gọi tìm kiếm web.");
  if (!isSearchConfigured()) {
    return skipDecision("Chưa cấu hình tìm kiếm web; viết từ kiến thức sẵn có.");
  }

  const key = decisionCacheKey(input.policy, input.idea, input.feedback);
  if (!input.force) {
    const cached = await readDecisionCache(key);
    if (cached) return enforcePolicy(cached, input);
  }

  try {
    const wire = await completeJson({
      label: "agent00-research",
      system: buildResearchSystem(input.policy),
      user: buildResearchUser(input),
      schema: researchDecisionWireSchema,
      temperature: 0.2,
    });
    const decision: ResearchDecision = {
      ...wire,
      needsSearch: wire.needsSearch ?? wire.queries.length > 0,
    };
    const enforced = enforcePolicy(decision, input);
    await writeDecisionCache(key, enforced).catch(() => undefined);
    return enforced;
  } catch (error) {
    console.warn(
      `[research] không quyết định được nhu cầu tìm kiếm: ${
        error instanceof Error ? error.message : String(error)
      }`,
    );
    return fallbackDecision(input);
  }
}

function fallbackDecision(input: ResearchInput): ResearchDecision {
  if (input.policy === "always") {
    return {
      needsSearch: true,
      reason: "Không kiểm tra được nhu cầu; tìm một truy vấn cơ bản trước khi viết.",
      confidence: "low",
      queries: [{ q: input.idea, lang: "vi", topic: "general", timeRange: "any" }],
      mustVerify: [],
    };
  }
  return skipDecision("Không kiểm tra được nhu cầu tìm kiếm; viết từ kiến thức sẵn có.");
}

/** URL key used only for deduplication, never shown to users. */
export function normalizeUrlKey(rawUrl: string): string {
  try {
    const url = new URL(rawUrl);
    url.hash = "";
    url.hostname = url.hostname.toLowerCase().replace(/^www\./, "");
    for (const key of [...url.searchParams.keys()]) {
      if (/^utm_/i.test(key) || key === "ref" || key === "source") url.searchParams.delete(key);
    }
    const search = url.searchParams.toString();
    const pathname = url.pathname.replace(/\/+$/, "") || "/";
    return `${url.protocol}//${url.hostname}${pathname}${search ? `?${search}` : ""}`;
  } catch {
    return rawUrl.trim();
  }
}

function excludedDomains(): string[] {
  const extra = (process.env.RESEARCH_EXCLUDE_DOMAINS ?? "")
    .split(",")
    .map((item) => item.trim().toLowerCase())
    .filter(Boolean);
  return [...DEFAULT_EXCLUDED_DOMAINS, ...extra];
}

function isExcluded(rawUrl: string, domains: string[]): boolean {
  try {
    const host = new URL(rawUrl).hostname.toLowerCase().replace(/^www\./, "");
    return domains.some((domain) => host === domain || host.endsWith(`.${domain}`));
  } catch {
    return true;
  }
}

export function dedupeHits(hits: SearchHit[], max = MAX_SOURCES): SearchHit[] {
  const domains = excludedDomains();
  const byUrl = new Map<string, SearchHit>();

  for (const hit of hits) {
    if (!hit.url.startsWith("http") || !hit.content.trim()) continue;
    if (isExcluded(hit.url, domains)) continue;

    const key = normalizeUrlKey(hit.url);
    const current = byUrl.get(key);
    if (!current || hit.score > current.score) byUrl.set(key, hit);
  }

  return [...byUrl.values()]
    .sort((a, b) => {
      if (b.score !== a.score) return b.score - a.score;
      return (b.publishedAt ?? "").localeCompare(a.publishedAt ?? "");
    })
    .slice(0, max);
}

export function toResearchSources(
  hits: Array<Pick<SearchHit, "url" | "title" | "score" | "publishedAt"> & { id: string }>,
): ResearchBundle["sources"] {
  return hits.map((hit) => {
    const publisher = publisherFromUrl(hit.url);
    return {
      id: hit.id,
      title: truncate(hit.title || publisher, 200),
      url: hit.url.slice(0, 600),
      publisher: publisher.slice(0, 80),
      publishedAt: hit.publishedAt,
      score: Math.max(0, Math.min(1, hit.score)),
    };
  });
}

export function fallbackBrief(hits: BriefHit[]): ResearchBrief {
  const facts = hits.slice(0, 5).map((hit) => ({
    claim: truncate(hit.title || hit.content, 220),
    detail: truncate(hit.content, 300),
    sourceIds: [hit.id],
    confidence: "medium" as const,
  }));
  const summary =
    hits
      .slice(0, 3)
      .map((hit) => hit.title)
      .filter(Boolean)
      .join(" · ")
      .slice(0, 900) || "Chưa tóm tắt được nguồn; chỉ có tiêu đề và trích đoạn.";

  return {
    summary,
    facts,
    numbers: [],
    timeline: [],
    caveats: ["Thông tin được tóm tắt tự động; nên kiểm tra lại trước khi dùng số liệu."],
  };
}

function sanitizeBrief(brief: ResearchBrief, hits: BriefHit[]): ResearchBrief {
  const allowed = new Set(hits.map((hit) => hit.id));
  const ids = (values: string[]) => values.filter((id) => allowed.has(id)).slice(0, 3);

  return {
    ...brief,
    facts: brief.facts
      .map((fact) => ({ ...fact, sourceIds: ids(fact.sourceIds) }))
      .filter((fact) => fact.sourceIds.length > 0)
      .slice(0, 8),
    numbers: brief.numbers
      .map((item) => ({ ...item, sourceIds: ids(item.sourceIds) }))
      .filter((item) => item.sourceIds.length > 0)
      .slice(0, 6),
    timeline: brief.timeline
      .map((item) => ({ ...item, sourceIds: ids(item.sourceIds) }))
      .filter((item) => item.sourceIds.length > 0)
      .slice(0, 5),
    caveats: brief.caveats.slice(0, 4),
  };
}

function toBriefHits(hits: SearchHit[]): BriefHit[] {
  return hits.map((hit, index) => ({
    ...hit,
    id: `s${index + 1}`,
    publisher: publisherFromUrl(hit.url),
  }));
}

export async function collectResearch(input: ResearchInput): Promise<ResearchResult> {
  const decision = await decideResearch(input);
  const record: ResearchRecord = { version: 1, decision, createdAt: nowIso() };

  if (!decision.needsSearch) {
    return { record, meta: metaFor(input.policy, decision, "skipped") };
  }

  const provider = getSearchProvider();
  if (!provider) {
    return {
      record,
      meta: metaFor(input.policy, decision, "failed", {
        reason: "Chưa cấu hình tìm kiếm web; viết từ kiến thức sẵn có.",
      }),
    };
  }

  const key = researchCacheKey(decision, provider.id);
  if (!input.force) {
    const cached = await readResearchCache(key);
    if (cached) {
      return {
        record: { ...record, bundle: cached },
        meta: metaFor(input.policy, decision, "done", {
          sourceCount: cached.sources.length,
          credits: 0,
          cached: true,
        }),
      };
    }
  }

  const ledger = await readUsage();
  const limit = dailyCreditLimit();
  const estimate = estimatedCredits();
  const queries = decision.queries.slice(0, maxQueries());
  const allowed: ResearchDecision["queries"] = [];
  let simulated = dayUsage(ledger).credits;

  for (const query of queries) {
    if (ledger.quotaExhaustedAt || simulated + estimate > limit) break;
    allowed.push(query);
    simulated += estimate;
  }

  if (!allowed.length) {
    return {
      record,
      meta: metaFor(input.policy, decision, "skipped", {
        reason: "Đã chạm hạn mức tìm kiếm hôm nay; viết từ kiến thức sẵn có.",
      }),
    };
  }

  const settled = await Promise.allSettled(
    allowed.map((query) =>
      provider.search({
        q: query.q,
        lang: query.lang,
        topic: query.topic,
        timeRange: query.timeRange,
      }),
    ),
  );

  const hits: SearchHit[] = [];
  let credits = 0;
  let searches = 0;
  let quotaHit = false;
  const errors: string[] = [];

  settled.forEach((result, index) => {
    if (result.status === "fulfilled") {
      hits.push(...result.value.hits);
      credits += result.value.credits ?? estimate;
      searches += 1;
      return;
    }
    if (isQuotaError(result.reason)) quotaHit = true;
    errors.push(
      `${allowed[index].q}: ${
        result.reason instanceof Error ? result.reason.message : String(result.reason)
      }`,
    );
  });

  if (credits > 0 || searches > 0) {
    await recordUsage({ credits, searches, projects: 1 });
  }
  if (quotaHit) await markQuotaExhausted();

  const deduped = dedupeHits(hits);
  if (!deduped.length) {
    return {
      record,
      meta: metaFor(input.policy, decision, "failed", {
        reason: quotaHit
          ? "Tavily đã hết hạn mức; viết từ kiến thức sẵn có."
          : "Không tìm thấy kết quả phù hợp; viết từ kiến thức sẵn có.",
        credits,
        error: errors.length ? truncate(errors.join(" | "), 500) : undefined,
      }),
    };
  }

  const briefHits = toBriefHits(deduped);
  let brief: ResearchBrief;
  try {
    const generated = await completeJson({
      label: "agent00-brief",
      system: buildBriefSystem(),
      user: buildBriefUser({ decision, hits: briefHits }),
      schema: researchBriefSchema,
      temperature: 0.2,
    });
    brief = sanitizeBrief(generated, briefHits);
    if (!brief.summary && !brief.facts.length && !brief.numbers.length) {
      brief = fallbackBrief(briefHits);
    }
  } catch (error) {
    console.warn(
      `[research] tóm tắt lỗi, dùng brief dự phòng: ${
        error instanceof Error ? error.message : String(error)
      }`,
    );
    brief = fallbackBrief(briefHits);
  }

  const bundle: ResearchBundle = {
    version: 1,
    decision,
    provider: provider.id,
    queries: decision.queries.map((query) => query.q),
    createdAt: nowIso(),
    ...brief,
    sources: toResearchSources(briefHits),
    credits,
    cached: false,
  };

  if (allowed.length === queries.length && errors.length === 0) {
    try {
      await writeResearchCache(key, bundle);
    } catch (error) {
      console.warn("[research] không ghi được cache:", error);
    }
  }

  console.log(
    `[research] ${allowed.length} truy vấn · ${credits} credit · ${bundle.sources.length} nguồn`,
  );

  return {
    record: { ...record, bundle },
    meta: metaFor(input.policy, decision, "done", {
      sourceCount: bundle.sources.length,
      credits,
    }),
  };
}



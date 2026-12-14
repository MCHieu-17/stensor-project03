import assert from "node:assert/strict";
import test from "node:test";
import type { SearchHit } from "../search/types";
import { dedupeHits, fallbackBrief, normalizeUrlKey, toResearchSources } from "./collect";
import { researchDecisionSchema } from "./schema";

function hit(overrides: Partial<SearchHit> = {}): SearchHit {
  return {
    title: "The Verge article",
    url: "https://www.theverge.com/a?utm_source=x",
    content: "A concrete fact from the source.",
    score: 0.8,
    publishedAt: "2026-12-01",
    provider: "tavily",
    ...overrides,
  };
}

test("normalizeUrlKey strips www, tracking params and trailing slash", () => {
  assert.equal(
    normalizeUrlKey("https://www.TheVerge.com/a/b/?utm_source=x&ref=y#z"),
    "https://theverge.com/a/b",
  );
});

test("dedupeHits keeps the best score and drops social domains", () => {
  const results = dedupeHits([
    hit({ score: 0.4 }),
    hit({ score: 0.9 }),
    hit({ url: "https://facebook.com/post", score: 1 }),
    hit({ url: "https://example.com/b", content: "Another fact", score: 0.3 }),
  ]);

  assert.equal(results.length, 2);
  assert.equal(results[0].score, 0.9);
  assert.ok(results.every((item) => !item.url.includes("facebook")));
});

test("fallbackBrief creates a usable brief from raw hits", () => {
  const brief = fallbackBrief([
    { ...hit(), id: "s1", publisher: "The Verge" },
    { ...hit({ title: "Second", url: "https://example.com/b" }), id: "s2", publisher: "example.com" },
  ]);

  assert.equal(brief.facts.length, 2);
  assert.equal(brief.facts[0].sourceIds[0], "s1");
  assert.ok(brief.caveats.length > 0);
});

test("toResearchSources maps publisher deterministically", () => {
  const sources = toResearchSources([
    {
      id: "s1",
      title: "Article",
      url: "https://www.theverge.com/a",
      score: 0.8,
      publishedAt: "2026-12-01",
    },
  ]);
  assert.equal(sources[0].publisher, "The Verge");
  assert.equal(sources[0].id, "s1");
});

test("decision schema requires at least one query when searching", () => {
  const invalid = researchDecisionSchema.safeParse({
    needsSearch: true,
    reason: "Cần dữ liệu mới.",
    confidence: "high",
    queries: [],
    mustVerify: [],
  });
  assert.equal(invalid.success, false);

  const valid = researchDecisionSchema.safeParse({
    needsSearch: false,
    reason: "Khái niệm ổn định.",
    confidence: "high",
    queries: [],
    mustVerify: [],
  });
  assert.equal(valid.success, true);
});

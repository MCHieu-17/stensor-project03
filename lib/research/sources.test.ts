import assert from "node:assert/strict";
import test from "node:test";
import type { PlanVariant } from "../video/spec";
import type { ResearchBundle } from "./schema";
import { applySourcePolicy, matchSource, publisherFromUrl } from "./sources";

function bundle(): ResearchBundle {
  return {
    version: 1,
    decision: {
      needsSearch: true,
      reason: "Có số liệu mới.",
      confidence: "high",
      queries: [{ q: "test", lang: "vi", topic: "general", timeRange: "any" }],
      mustVerify: [],
    },
    provider: "tavily",
    queries: ["test"],
    createdAt: "2026-12-14T00:00:00.000Z",
    summary: "Tóm tắt",
    facts: [],
    numbers: [],
    timeline: [],
    caveats: [],
    sources: [
      {
        id: "s1",
        title: "World model",
        url: "https://www.theverge.com/world-model",
        publisher: "The Verge",
        score: 0.8,
      },
      {
        id: "s2",
        title: "NVIDIA news",
        url: "https://nvidia.com/news",
        publisher: "NVIDIA",
        score: 0.7,
      },
    ],
  };
}

function variant(source?: string): PlanVariant {
  return {
    platform: "tiktok",
    angle: "Góc tiếp cận đủ dài",
    title: "Tiêu đề",
    hook: "Hook",
    caption: "Caption đủ dài cho bài kiểm tra.",
    hashtags: ["#ai", "#tech", "#news"],
    whyItWorks: "Vì nó rõ ràng.",
    estDurationSec: 100,
    outline: [
      {
        label: "GIỚI THIỆU",
        narration: "Một câu thoại đủ dài để vượt qua kiểm tra tối thiểu của schema.",
        visualIdea: "Card",
        source,
      },
    ],
  };
}

test("publisher is derived from the domain", () => {
  assert.equal(publisherFromUrl("https://www.theverge.com/a"), "The Verge");
  assert.equal(publisherFromUrl("https://blog.nvidia.com/a"), "NVIDIA");
  assert.equal(publisherFromUrl("https://unknown.example/a"), "unknown.example");
});

test("source credits must match a real publisher or host", () => {
  const sources = bundle().sources;
  assert.equal(matchSource("The Verge (2026)", sources), "The Verge");
  assert.equal(matchSource("the verge", sources), "The Verge");
  assert.equal(matchSource("https://nvidia.com/news", sources), "NVIDIA");
  assert.equal(matchSource("Random Blog", sources), null);
});

test("applySourcePolicy drops unknown credits and keeps known names", () => {
  const applied = applySourcePolicy(variant("NVIDIA blog"), bundle());
  assert.equal(applied.dropped, 0);
  assert.equal(applied.variant.outline[0].source, "NVIDIA");

  const unknown = applySourcePolicy(variant("Random Blog"), bundle());
  assert.equal(unknown.dropped, 1);
  assert.equal(unknown.variant.outline[0].source, undefined);
});

test("applySourcePolicy removes every credit when research is absent", () => {
  const applied = applySourcePolicy(variant("The Verge"), null);
  assert.equal(applied.dropped, 1);
  assert.equal(applied.variant.outline[0].source, undefined);
});

test("applySourcePolicy keeps at most three credited chapters", () => {
  const base = variant("NVIDIA");
  const many: PlanVariant = {
    ...base,
    outline: [0, 1, 2, 3].map((index) => ({
      ...base.outline[0],
      label: `CHƯƠNG ${index + 1}`,
      narration: `${base.outline[0].narration} ${index}`,
      source: "NVIDIA",
    })),
  };
  const applied = applySourcePolicy(many, bundle());
  const credited = applied.variant.outline.filter((chapter) => chapter.source);
  assert.equal(credited.length, 3);
  assert.equal(applied.dropped, 1);
});

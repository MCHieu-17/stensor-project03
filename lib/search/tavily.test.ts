import assert from "node:assert/strict";
import test from "node:test";
import { createTavilyProvider } from "./tavily";
import { SearchError } from "./types";

test("Tavily maps results, published date and credits", async () => {
  const captured: { body?: Record<string, unknown> } = {};

  const provider = createTavilyProvider({
    apiKey: "tvly-test",
    fetchImpl: async (_input, init) => {
      captured.body = JSON.parse(String(init?.body)) as Record<string, unknown>;
      return new Response(
        JSON.stringify({
          results: [
            {
              title: "World model explained",
              url: "https://www.theverge.com/world-model",
              content: "A world model predicts what happens next.",
              score: 0.82,
              published_date: "Tue, 01 Dec 2026 10:00:00 GMT",
            },
            {
              title: "",
              url: "https://example.com/empty",
              content: "",
              score: 0.1,
            },
          ],
          usage: { credits: 1 },
        }),
        { status: 200, headers: { "content-type": "application/json" } },
      );
    },
  });

  const response = await provider.search({
    q: "world model",
    lang: "vi",
    topic: "general",
    timeRange: "month",
  });

  assert.equal(response.credits, 1);
  assert.equal(response.hits.length, 1);
  assert.equal(response.hits[0].publishedAt, "2026-12-01");
  assert.equal(response.hits[0].provider, "tavily");
  assert.equal(captured.body?.country, "vietnam");
  assert.equal(captured.body?.language, "vi");
  assert.equal(captured.body?.time_range, "month");
});

test("Tavily surfaces quota errors as non-retryable SearchError", async () => {
  const provider = createTavilyProvider({
    apiKey: "tvly-test",
    fetchImpl: async () =>
      new Response(JSON.stringify({ detail: { error: "plan limit exceeded" } }), {
        status: 432,
        headers: { "content-type": "application/json" },
      }),
  });

  await assert.rejects(
    () => provider.search({ q: "test", lang: "en", topic: "general" }),
    (error: unknown) =>
      error instanceof SearchError &&
      error.status === 432 &&
      error.retryable === false &&
      /hạn mức/.test(error.message),
  );
});

test("Tavily maps 401 to a clear key error", async () => {
  const provider = createTavilyProvider({
    apiKey: "bad",
    fetchImpl: async () => new Response("unauthorized", { status: 401 }),
  });

  await assert.rejects(
    () => provider.search({ q: "test", lang: "en", topic: "general" }),
    (error: unknown) =>
      error instanceof SearchError && error.status === 401 && /API key/.test(error.message),
  );
});

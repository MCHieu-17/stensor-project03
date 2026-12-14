import { z } from "zod";
import { SearchError, type SearchProvider, type SearchQuery, type SearchResponse } from "./types";

const responseSchema = z.object({
  results: z
    .array(
      z.object({
        title: z.string().optional(),
        url: z.string(),
        content: z.string().optional(),
        score: z.number().optional(),
        published_date: z.string().nullable().optional(),
      }),
    )
    .default([]),
  usage: z.object({ credits: z.number().optional() }).optional(),
});

export type TavilyOptions = {
  apiKey: string;
  depth?: "basic" | "advanced" | "fast" | "ultra-fast";
  maxResults?: number;
  timeoutMs?: number;
  endpoint?: string;
  fetchImpl?: typeof fetch;
};

function isoDate(value?: string | null): string | undefined {
  if (!value) return undefined;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return undefined;
  return date.toISOString().slice(0, 10);
}

function errorMessage(body: string): string {
  try {
    const parsed = JSON.parse(body) as { detail?: { error?: string } | string };
    if (typeof parsed.detail === "string") return parsed.detail;
    if (parsed.detail?.error) return parsed.detail.error;
  } catch {
    /* plain text body */
  }
  return body.slice(0, 300) || "Tavily trả về lỗi.";
}

/**
 * Tavily Search API client. One call returns ranked snippets that are already
 * clean enough for an LLM, so the pipeline does not need its own scraper.
 */
export function createTavilyProvider(options: TavilyOptions): SearchProvider {
  const endpoint = options.endpoint?.trim() || "https://api.tavily.com/search";
  const depth = options.depth ?? "basic";
  const maxResults = Math.max(1, Math.min(20, options.maxResults ?? 6));
  const timeoutMs = options.timeoutMs ?? 15_000;
  const doFetch = options.fetchImpl ?? fetch;

  return {
    id: "tavily",
    async search(query: SearchQuery, signal?: AbortSignal): Promise<SearchResponse> {
      const timeout = AbortSignal.timeout(timeoutMs);
      const combined = signal ? AbortSignal.any([signal, timeout]) : timeout;

      const body: Record<string, unknown> = {
        query: query.q,
        search_depth: depth,
        topic: query.topic,
        max_results: maxResults,
        chunks_per_source: 2,
        include_answer: false,
        include_raw_content: false,
        include_published_date: true,
        include_usage: true,
        language: query.lang,
      };
      if (query.topic === "general" && query.lang === "vi") {
        body.country = "vietnam";
      }
      if (query.timeRange && query.timeRange !== "any") {
        body.time_range = query.timeRange;
      }

      let response: Response;
      try {
        response = await doFetch(endpoint, {
          method: "POST",
          headers: {
            Authorization: `Bearer ${options.apiKey}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify(body),
          signal: combined,
        });
      } catch (error) {
        const name = error instanceof Error ? error.name : "";
        if (name === "AbortError" || name === "TimeoutError") {
          throw new SearchError("Tavily phản hồi quá chậm.", undefined, true);
        }
        throw new SearchError(
          `Không kết nối được Tavily: ${error instanceof Error ? error.message : String(error)}`,
          undefined,
          true,
        );
      }

      const text = await response.text();
      if (!response.ok) {
        const retryable = response.status === 429 || response.status >= 500;
        const hint =
          response.status === 401
            ? "Tavily API key không hợp lệ."
            : response.status === 432 || response.status === 433
              ? "Tavily đã hết hạn mức tìm kiếm."
              : `Tavily trả về lỗi ${response.status}: ${errorMessage(text)}`;
        throw new SearchError(hint, response.status, retryable);
      }

      let parsed: z.infer<typeof responseSchema>;
      try {
        parsed = responseSchema.parse(JSON.parse(text));
      } catch (error) {
        throw new SearchError(
          `Tavily trả về dữ liệu không hợp lệ: ${
            error instanceof Error ? error.message : String(error)
          }`,
          undefined,
          false,
        );
      }

      const hits = parsed.results
        .map((item) => ({
          title: (item.title ?? "").trim(),
          url: item.url.trim(),
          content: (item.content ?? "").trim(),
          score: item.score ?? 0,
          publishedAt: isoDate(item.published_date),
          provider: "tavily",
        }))
        .filter((item) => item.url.startsWith("http") && item.content.length > 0);

      return { hits, credits: parsed.usage?.credits };
    },
  };
}

import type { SearchProvider } from "./types";
import { createTavilyProvider } from "./tavily";

let warnedUnknown = false;

export function searchMode(): "auto" | "off" | "required" {
  const mode = (process.env.RESEARCH_MODE?.trim() || "auto").toLowerCase();
  if (mode === "off" || mode === "required") return mode;
  return "auto";
}

export function isSearchConfigured(): boolean {
  if (searchMode() === "off") return false;
  if (process.env.MOCK_AGENTS === "1") return false;

  const provider = (process.env.SEARCH_PROVIDER?.trim() || "tavily").toLowerCase();
  if (provider === "none") return false;
  if (provider === "tavily") return Boolean(process.env.TAVILY_API_KEY?.trim());

  if (!warnedUnknown) {
    warnedUnknown = true;
    console.warn(`[search] provider "${provider}" chưa được hỗ trợ; bỏ qua tìm kiếm web.`);
  }
  return false;
}

export function getSearchProvider(): SearchProvider | null {
  if (!isSearchConfigured()) return null;

  const provider = (process.env.SEARCH_PROVIDER?.trim() || "tavily").toLowerCase();
  if (provider !== "tavily") return null;

  const apiKey = process.env.TAVILY_API_KEY?.trim();
  if (!apiKey) return null;

  const depth = (process.env.TAVILY_SEARCH_DEPTH?.trim() || "basic").toLowerCase();
  const searchDepth =
    depth === "advanced" || depth === "fast" || depth === "ultra-fast" ? depth : "basic";

  return createTavilyProvider({
    apiKey,
    depth: searchDepth,
    maxResults: Number(process.env.TAVILY_MAX_RESULTS ?? 6) || 6,
    timeoutMs: Number(process.env.RESEARCH_TIMEOUT_MS ?? 15_000) || 15_000,
  });
}

export function searchDepth(): "basic" | "advanced" | "fast" | "ultra-fast" {
  const depth = (process.env.TAVILY_SEARCH_DEPTH?.trim() || "basic").toLowerCase();
  return depth === "advanced" || depth === "fast" || depth === "ultra-fast" ? depth : "basic";
}

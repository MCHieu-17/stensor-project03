import type { PlanVariant } from "../video/spec";
import type { ResearchBundle, ResearchSource } from "./schema";

const PUBLISHER_NAMES: Record<string, string> = {
  "theverge.com": "The Verge",
  "nvidia.com": "NVIDIA",
  "openai.com": "OpenAI",
  "anthropic.com": "Anthropic",
  "deepmind.google": "Google DeepMind",
  "deepmind.com": "Google DeepMind",
  "blog.google": "Google",
  "googleblog.com": "Google",
  "microsoft.com": "Microsoft",
  "github.com": "GitHub",
  "arxiv.org": "arXiv",
  "techcrunch.com": "TechCrunch",
  "wired.com": "WIRED",
  "reuters.com": "Reuters",
  "bloomberg.com": "Bloomberg",
  "nytimes.com": "The New York Times",
  "bbc.com": "BBC",
  "cnbc.com": "CNBC",
  "engadget.com": "Engadget",
  "arstechnica.com": "Ars Technica",
  "mit.edu": "MIT",
  "stanford.edu": "Stanford",
  "wikipedia.org": "Wikipedia",
  "genk.vn": "GenK",
  "vnexpress.net": "VnExpress",
  "tinhte.vn": "Tinh tế",
  "vietnamnet.vn": "VietNamNet",
  "ictnews.vn": "ICTNews",
  "baodautu.vn": "Báo Đầu tư",
  "tuoitre.vn": "Tuổi Trẻ",
  "thanhnien.vn": "Thanh Niên",
};

const SORTED_DOMAINS = Object.keys(PUBLISHER_NAMES).sort((a, b) => b.length - a.length);

export function normalizeName(value: string): string {
  return value
    .toLowerCase()
    .replace(/đ/g, "d")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

export function isHttpUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:";
  } catch {
    return false;
  }
}

/** Human-readable publisher derived from the URL, never from model output. */
export function publisherFromUrl(rawUrl: string): string {
  try {
    const host = new URL(rawUrl).hostname.toLowerCase().replace(/^www\./, "");
    for (const domain of SORTED_DOMAINS) {
      if (host === domain || host.endsWith(`.${domain}`)) return PUBLISHER_NAMES[domain];
    }
    return host;
  } catch {
    return "Nguồn";
  }
}

function hostOf(rawUrl: string): string {
  try {
    return new URL(rawUrl).hostname.toLowerCase().replace(/^www\./, "");
  } catch {
    return "";
  }
}

export function matchSource(credit: string, sources: ResearchSource[]): string | null {
  const raw = credit.trim();
  if (!raw || !sources.length) return null;

  const normalized = normalizeName(raw);
  if (!normalized) return null;

  const creditHost = isHttpUrl(raw) ? hostOf(raw) : "";

  for (const source of sources) {
    const publisher = normalizeName(source.publisher);
    const host = normalizeName(hostOf(source.url));
    const title = normalizeName(source.title);

    if (normalized === publisher && publisher.length >= 2) return source.publisher;
    if (publisher.length >= 4 && normalized.includes(publisher)) return source.publisher;
    if (normalized.length >= 4 && publisher.includes(normalized)) return source.publisher;
    if (creditHost && creditHost === hostOf(source.url)) return source.publisher;
    if (host.length >= 5 && normalized.includes(host)) return source.publisher;
    if (host.length >= 5 && normalized.length >= 5 && host.includes(normalized)) {
      return source.publisher;
    }
    // Models sometimes use the publication name in the title instead of the
    // domain (e.g. "AI Socratic" for aisocratic.org).
    if (normalized.length >= 8 && title.includes(normalized)) return source.publisher;
  }

  return null;
}

export function uniquePublishers(sources: ResearchSource[]): string[] {
  return Array.from(new Set(sources.map((source) => source.publisher))).filter(Boolean);
}

/**
 * When research is available, only source names from the bundle are allowed.
 * When it is not, all model-written credits are removed: an unverified source
 * on screen is worse than no source at all.
 */
export function applySourcePolicy(
  variant: PlanVariant,
  research: ResearchBundle | null | undefined,
  maxCredited = 3,
): { variant: PlanVariant; dropped: number } {
  const sources = research?.sources ?? [];
  let dropped = 0;
  let kept = 0;

  const outline = variant.outline.map((chapter) => {
    const credit = chapter.source?.trim();
    if (!credit) return chapter;

    const canonical = matchSource(credit, sources);
    if (!canonical || kept >= maxCredited) {
      dropped += 1;
      return { ...chapter, source: undefined };
    }
    kept += 1;
    return { ...chapter, source: canonical.slice(0, 64) };
  });

  return { variant: { ...variant, outline }, dropped };
}

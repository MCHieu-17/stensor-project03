export type SearchLang = "vi" | "en";
export type SearchTopic = "general" | "news";
export type SearchTimeRange = "day" | "week" | "month" | "year" | "any";

export type SearchQuery = {
  q: string;
  lang: SearchLang;
  topic: SearchTopic;
  timeRange?: SearchTimeRange;
};

export type SearchHit = {
  title: string;
  url: string;
  content: string;
  score: number;
  publishedAt?: string;
  provider: string;
};

export type SearchResponse = {
  hits: SearchHit[];
  /** Tavily reports real credit usage; another provider may leave it undefined. */
  credits?: number;
};

export interface SearchProvider {
  id: string;
  search(query: SearchQuery, signal?: AbortSignal): Promise<SearchResponse>;
}

export class SearchError extends Error {
  readonly status?: number;
  readonly retryable: boolean;

  constructor(message: string, status?: number, retryable = false) {
    super(message);
    this.name = "SearchError";
    this.status = status;
    this.retryable = retryable;
  }
}

export function isQuotaError(error: unknown): boolean {
  return error instanceof SearchError && (error.status === 432 || error.status === 433);
}

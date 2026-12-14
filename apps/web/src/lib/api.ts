/** Browser client for the Django REST API (same-origin via Next rewrites; session cookie + CSRF). */

export const API = "/api/v1";
export const MARKETING = `${API}/marketing`;

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

function csrfToken(): string {
  return document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] ?? "";
}

async function ensureCsrf(): Promise<string> {
  const existing = csrfToken();
  if (existing) return existing;
  await fetch(`${API}/auth/csrf`, { credentials: "same-origin" });
  return csrfToken();
}

/** Turns DRF/domain error bodies into one readable sentence. */
export function errorMessage(body: unknown, fallback: string): string {
  if (body && typeof body === "object") {
    const b = body as Record<string, unknown>;
    if (typeof b.error === "string") return b.error;
    if (typeof b.detail === "string") return b.detail;
    const parts = Object.values(b).flatMap((v) => (Array.isArray(v) ? v : [v]));
    const text = parts.filter((v): v is string => typeof v === "string").join(" ");
    if (text) return text;
  }
  return fallback;
}

export interface ApiOptions {
  method?: string;
  body?: unknown;
  /** Raw body (e.g. a File) — sent as-is with the given headers. */
  raw?: BodyInit;
  headers?: Record<string, string>;
}

/** Fetch JSON; 401 sends the user to /login. Throws ApiError with a Vietnamese message. */
export async function api<T>(path: string, options: ApiOptions = {}): Promise<T> {
  const method = options.method ?? (options.body !== undefined || options.raw ? "POST" : "GET");
  const headers: Record<string, string> = { ...options.headers };
  if (method !== "GET") headers["X-CSRFToken"] = await ensureCsrf();
  let body: BodyInit | undefined = options.raw;
  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.body);
  }
  const res = await fetch(path, { method, headers, body, credentials: "same-origin", cache: "no-store" });
  const data: unknown = await res.json().catch(() => null);
  if (res.status === 401 && !location.pathname.startsWith("/login")) {
    location.assign(`/login?next=${encodeURIComponent(location.pathname)}`);
  }
  if (!res.ok) throw new ApiError(errorMessage(data, `Lỗi ${res.status}`), res.status);
  return data as T;
}

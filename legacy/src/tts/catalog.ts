// Phải khớp PREVIEW_TEXT trong services/tts/app/previews.py để warmup tạo
// đúng file mà nút nghe thử sẽ gọi.
export const DEFAULT_PREVIEW_TEXT =
  "Team mình vừa demo tính năng mới, nhớ backup dữ liệu trước khi update lên production nhé.";

export interface CatalogVoice {
  id: string;
  label: string;
  gender?: string | null;
  region?: string | null;
  character?: string | null;
  tags: string[];
}

export interface CatalogEngine {
  id: string;
  label: string;
  requiresGpu: boolean;
  license: string;
  commercialUse: boolean;
  note: string;
  available: boolean;
  reason?: string | null;
  voices: CatalogVoice[];
}

export interface TtsCatalog {
  online: boolean;
  error?: string;
  checkedAt: string;
  engines: CatalogEngine[];
}

const CACHE_MS = 30_000;
let cache: { at: number; value: TtsCatalog } | null = null;

export function localTtsBase(): string {
  return (process.env.LOCAL_TTS_URL?.trim() || "http://127.0.0.1:8100").replace(/\/+$/, "");
}

export function previewUrl(params: {
  engine: string;
  voice?: string | null;
  text?: string;
  speed?: number;
}): string {
  const search = new URLSearchParams({ engine: params.engine });
  if (params.voice) search.set("voice", params.voice);
  if (params.text) search.set("text", params.text);
  if (params.speed) search.set("speed", String(params.speed));
  return `/api/voices/preview?${search.toString()}`;
}

function asString(value: unknown, fallback = ""): string {
  return typeof value === "string" ? value : fallback;
}

function normalizeVoice(raw: unknown): CatalogVoice | null {
  if (!raw || typeof raw !== "object") return null;
  const item = raw as Record<string, unknown>;
  const id = asString(item.id).trim();
  if (!id) return null;
  const tags = Array.isArray(item.tags) ? item.tags.filter((tag): tag is string => typeof tag === "string") : [];
  return {
    id,
    label: asString(item.label, id),
    gender: typeof item.gender === "string" ? item.gender : null,
    region: typeof item.region === "string" ? item.region : null,
    character: typeof item.character === "string" ? item.character : null,
    tags,
  };
}

function normalizeEngine(raw: unknown): CatalogEngine | null {
  if (!raw || typeof raw !== "object") return null;
  const item = raw as Record<string, unknown>;
  const id = asString(item.id).trim();
  if (!id) return null;
  const voices = Array.isArray(item.voices)
    ? item.voices.map(normalizeVoice).filter((voice): voice is CatalogVoice => Boolean(voice))
    : [];
  return {
    id,
    label: asString(item.label, id),
    requiresGpu: item.requiresGpu === true,
    license: asString(item.license, ""),
    commercialUse: item.commercialUse !== false,
    note: asString(item.note, ""),
    available: item.available === true,
    reason: typeof item.reason === "string" ? item.reason : null,
    voices,
  };
}

export async function fetchCatalog(options?: { refresh?: boolean; timeoutMs?: number }): Promise<TtsCatalog> {
  const now = Date.now();
  if (!options?.refresh && cache && now - cache.at < CACHE_MS) return cache.value;

  const base = localTtsBase();
  const timeoutMs = options?.timeoutMs ?? 30_000;
  try {
    const url = `${base}/engines${options?.refresh ? "?refresh=true" : ""}`;
    const res = await fetch(url, {
      signal: AbortSignal.timeout(timeoutMs),
      cache: "no-store",
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const json = (await res.json()) as { engines?: unknown };
    const engines = Array.isArray(json.engines)
      ? json.engines.map(normalizeEngine).filter((engine): engine is CatalogEngine => Boolean(engine))
      : [];
    const value: TtsCatalog = {
      online: true,
      checkedAt: new Date().toISOString(),
      engines,
    };
    cache = { at: now, value };
    return value;
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    const value: TtsCatalog = {
      online: false,
      error: `Không kết nối được TTS sidecar tại ${base} (${message}). Chạy "docker compose up -d tts" rồi thử lại.`,
      checkedAt: new Date().toISOString(),
      engines: [],
    };
    // Short negative cache so a dead sidecar does not slow every request.
    cache = { at: now - CACHE_MS + 5_000, value };
    return value;
  }
}

export function findVoice(
  catalog: TtsCatalog,
  engineId: string,
  voiceId: string,
): { engine: CatalogEngine; voice: CatalogVoice } | null {
  const engine = catalog.engines.find((item) => item.id === engineId);
  if (!engine) return null;
  const voice = engine.voices.find((item) => item.id === voiceId);
  if (!voice) return null;
  return { engine, voice };
}

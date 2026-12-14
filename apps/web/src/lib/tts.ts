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
  checkedAt?: string;
  engines: CatalogEngine[];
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
  return `/api/v1/marketing/voices/preview?${search.toString()}`;
}

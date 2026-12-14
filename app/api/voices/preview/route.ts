import { apiError } from "@/lib/api";
import { DEFAULT_PREVIEW_TEXT, localTtsBase } from "@/lib/tts/catalog";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  try {
    const url = new URL(request.url);
    const engine = url.searchParams.get("engine")?.trim();
    if (!engine) throw new Error("Thiếu engine.");

    const body = {
      engine,
      voice: url.searchParams.get("voice")?.trim() || null,
      text: url.searchParams.get("text")?.trim() || DEFAULT_PREVIEW_TEXT,
      speed: Number(url.searchParams.get("speed") ?? 1) || 1,
    };

    const base = localTtsBase();
    const res = await fetch(`${base}/preview`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "audio/wav" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(600_000),
      cache: "no-store",
    });

    if (!res.ok) {
      const detail = (await res.text()).slice(0, 600);
      throw new Error(`TTS sidecar ${res.status}: ${detail}`);
    }

    const buffer = await res.arrayBuffer();
    return new Response(buffer, {
      headers: {
        "Content-Type": "audio/wav",
        "Content-Length": String(buffer.byteLength),
        "Cache-Control": "public, max-age=3600",
      },
    });
  } catch (error) {
    return apiError(error);
  }
}

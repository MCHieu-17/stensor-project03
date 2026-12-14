import { z } from "zod";
import { apiError } from "@/lib/api";
import { writeTtsSettings } from "@/lib/settings";
import { fetchCatalog, findVoice } from "@/lib/tts/catalog";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const bodySchema = z.object({
  provider: z.enum(["local", "elevenlabs"]).default("local"),
  engine: z.string().trim().min(1, "Thiếu engine.").max(40),
  voice: z.string().trim().min(1, "Thiếu voice.").max(120),
  speed: z.number().min(0.5).max(2).default(1),
});

export async function POST(request: Request) {
  try {
    const body = bodySchema.parse(await request.json());

    if (body.provider === "local") {
      const catalog = await fetchCatalog();
      if (catalog.online) {
        const found = findVoice(catalog, body.engine, body.voice);
        if (!found) {
          throw new Error(
            `Giọng "${body.voice}" không hợp lệ cho engine "${body.engine}". Mở /voices để chọn lại.`,
          );
        }
        if (!found.engine.available) {
          throw new Error(
            found.engine.reason || `Engine "${body.engine}" hiện không khả dụng.`,
          );
        }
      }
    }

    const settings = await writeTtsSettings(body);
    return Response.json({ settings });
  } catch (error) {
    return apiError(error);
  }
}

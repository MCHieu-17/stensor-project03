import fs from "node:fs/promises";
import path from "node:path";
import { apiError } from "@/core/api";
import { getSample, SAMPLES_DIR } from "@/format/samples";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string; index: string }> },
) {
  try {
    const { id, index } = await params;
    const sample = await getSample(id);
    if (!sample) throw new Error("Không tìm thấy video mẫu.");
    const number = Number(index);
    if (!Number.isInteger(number) || number < 1 || number > 12) {
      throw new Error("Frame không hợp lệ.");
    }
    const file = path.join(SAMPLES_DIR, sample.id, "frames", `${number}.jpg`);
    const data = await fs.readFile(file);
    return new Response(new Uint8Array(data), {
      headers: {
        "Content-Type": "image/jpeg",
        "Cache-Control": "private, max-age=3600",
      },
    });
  } catch (error) {
    return apiError(error);
  }
}

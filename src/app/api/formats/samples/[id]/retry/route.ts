import { apiError } from "@/core/api";
import { nowIso } from "@/core/util";
import { getSample, saveSample } from "@/format/samples";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  try {
    const { id } = await params;
    const sample = await getSample(id);
    if (!sample) throw new Error("Không tìm thấy video mẫu.");
    const next = {
      ...sample,
      status: "queued" as const,
      error: undefined,
      uploadedAt: nowIso(),
    };
    await saveSample(next);
    return Response.json({ sample: next });
  } catch (error) {
    return apiError(error);
  }
}

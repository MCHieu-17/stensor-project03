import { apiError } from "@/core/api";
import { deleteSample, getSample } from "@/format/samples";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  try {
    const { id } = await params;
    const sample = await getSample(id);
    if (!sample) throw new Error("Không tìm thấy video mẫu.");
    return Response.json({ sample });
  } catch (error) {
    return apiError(error);
  }
}

export async function DELETE(
  request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  try {
    const { id } = await params;
    const removeFile = new URL(request.url).searchParams.get("file") === "1";
    await deleteSample(id, removeFile);
    return Response.json({ ok: true });
  } catch (error) {
    return apiError(error);
  }
}

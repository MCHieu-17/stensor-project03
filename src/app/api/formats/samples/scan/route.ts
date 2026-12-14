import { apiError } from "@/core/api";
import { scanVideosFolder } from "@/format/samples";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST() {
  try {
    const samples = await scanVideosFolder();
    return Response.json({ samples });
  } catch (error) {
    return apiError(error);
  }
}

import { apiError } from "@/core/api";
import { listVersions, readIndex } from "@/format/store";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const [versions, index] = await Promise.all([listVersions(), readIndex()]);
    return Response.json({ versions, active: index.active });
  } catch (error) {
    return apiError(error);
  }
}

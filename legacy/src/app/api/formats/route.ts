import { apiError } from "@/core/api";
import { listDrafts, activeProfile, readIndex } from "@/format/store";
import { listSamples } from "@/format/samples";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const [active, index, samples, drafts] = await Promise.all([
      activeProfile(),
      readIndex(),
      listSamples(),
      listDrafts(),
    ]);
    return Response.json({
      active,
      versions: index.versions,
      samples,
      drafts: drafts.slice(0, 10),
    });
  } catch (error) {
    return apiError(error);
  }
}

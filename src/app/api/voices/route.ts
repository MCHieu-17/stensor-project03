import { apiError } from "@/core/api";
import { readSettings } from "@/core/settings";
import { fetchCatalog } from "@/tts/catalog";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  try {
    const url = new URL(request.url);
    const refresh = url.searchParams.get("refresh") === "1";
    const [catalog, settings] = await Promise.all([fetchCatalog({ refresh }), readSettings()]);
    return Response.json({ catalog, settings });
  } catch (error) {
    return apiError(error);
  }
}

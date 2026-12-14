import { apiError } from "@/core/api";
import { readProfile } from "@/format/store";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  try {
    const { id } = await params;
    return Response.json({ profile: await readProfile(id) });
  } catch (error) {
    return apiError(error);
  }
}

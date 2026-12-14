import { apiError } from "@/core/api";
import { deleteDraft, publishProfile, readDraft } from "@/format/store";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  try {
    const { id } = await params;
    const draft = await readDraft(id);
    if (draft.status !== "ready" || !draft.proposed) {
      throw new Error("Bản nháp chưa sẵn sàng để áp dụng.");
    }
    const published = await publishProfile(draft.proposed, draft.id);
    await deleteDraft(draft.id);
    return Response.json(published);
  } catch (error) {
    return apiError(error);
  }
}

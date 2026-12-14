import { apiError } from "@/core/api";
import { deleteDraft, readDraft } from "@/format/store";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  try {
    const { id } = await params;
    return Response.json({ draft: await readDraft(id) });
  } catch (error) {
    return apiError(error);
  }
}

export async function DELETE(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  try {
    const { id } = await params;
    const draft = await readDraft(id);
    if (draft.status === "running") {
      throw new Error("Bản nháp đang chạy, không thể huỷ giữa chừng.");
    }
    await deleteDraft(id);
    return Response.json({ ok: true });
  } catch (error) {
    return apiError(error);
  }
}

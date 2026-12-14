import { deleteProject, getProject } from "@/core/store";
import { apiError } from "@/core/api";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  try {
    const { id } = await params;
    const project = await getProject(id);
    if (!project) throw new Error("Không tìm thấy project.");
    return Response.json({ project });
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
    const result = await deleteProject(id);
    return Response.json({ ok: true, id, ...result });
  } catch (error) {
    return apiError(error);
  }
}

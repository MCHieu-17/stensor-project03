import { apiError } from "@/lib/api";
import { readResearchRecord } from "@/lib/research/store";
import { getProject } from "@/lib/store";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(
  request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  try {
    const { id } = await params;
    const attemptId = new URL(request.url).searchParams.get("attemptId")?.trim() ?? "";
    if (!/^att-[a-zA-Z0-9]+$/.test(attemptId)) {
      throw new Error("Mã lượt không hợp lệ.");
    }

    const project = await getProject(id);
    if (!project) throw new Error(`Không tìm thấy project ${id}.`);
    if (!project.attempts.some((attempt) => attempt.id === attemptId)) {
      throw new Error("Không tìm thấy lượt lên kế hoạch.");
    }

    const research = await readResearchRecord(id, attemptId);
    if (!research) throw new Error("Không tìm thấy thông tin tham khảo.");

    return Response.json({ research });
  } catch (error) {
    return apiError(error);
  }
}

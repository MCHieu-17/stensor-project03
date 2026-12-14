import { addEvent, getProject, mutateProject } from "@/core/store";
import { apiError } from "@/core/api";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(
  _request: Request,
  { params }: { params: Promise<{ id: string; postId: string }> },
) {
  try {
    const { id, postId } = await params;
    await mutateProject(id, (project) => {
      const post = project.posts.find((p) => p.id === postId);
      if (!post) throw new Error("Không tìm thấy video này.");
      if (post.status !== "failed") throw new Error("Chỉ thử lại được video đang lỗi.");
      post.status = "queued";
      post.queuedReason = "retry";
      post.progress = 0;
      post.error = undefined;
      post.note = "Đang thử lại…";
      post.cancelRequested = false;
      addEvent(project, `Thử lại video "${post.variant.title}".`);
    });
    const project = await getProject(id);
    return Response.json({ project });
  } catch (error) {
    return apiError(error);
  }
}

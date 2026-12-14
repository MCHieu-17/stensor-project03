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

      if (post.status === "queued") {
        post.status = "failed";
        post.error = "Đã huỷ theo yêu cầu.";
        post.note = "Đã huỷ.";
        addEvent(project, `Đã huỷ video "${post.variant.title}".`);
        return;
      }
      if (["writing_spec", "synthesizing", "rendering"].includes(post.status)) {
        post.cancelRequested = true;
        post.note = "Đang huỷ…";
        addEvent(project, `Yêu cầu huỷ video "${post.variant.title}".`);
        return;
      }
      throw new Error("Không thể huỷ ở trạng thái này.");
    });
    const project = await getProject(id);
    return Response.json({ project });
  } catch (error) {
    return apiError(error);
  }
}

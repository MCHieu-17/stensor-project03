import { z } from "zod";
import { addEvent, getProject, mutateProject } from "@/core/store";
import { apiError } from "@/core/api";
import { publishPost } from "@/pipeline/publish";
import { nowIso, shortId } from "@/core/util";
import { formatVersionOf } from "@/core/types";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const bodySchema = z.object({
  decision: z.enum(["approved", "rejected"]),
  mode: z.enum(["quick_fix", "replan"]).optional(),
  feedback: z.string().trim().max(2000).optional(),
});

export async function POST(
  request: Request,
  { params }: { params: Promise<{ id: string; postId: string }> },
) {
  try {
    const { id, postId } = await params;
    const body = bodySchema.parse(await request.json());

    await mutateProject(id, async (project) => {
      const post = project.posts.find((p) => p.id === postId);
      if (!post) throw new Error("Không tìm thấy video này.");
      if (post.status !== "ready") throw new Error("Video chưa sẵn sàng để duyệt.");

      if (body.decision === "approved") {
        const dirName = await publishPost(project, post);
        post.status = "approved";
        post.acceptedDir = dirName;
        post.review = { decision: "approved", at: nowIso() };
        addEvent(project, `Đã duyệt "${post.variant.title}" → output/accepted/${dirName}`);
        return;
      }

      const feedback = (body.feedback ?? "").trim();
      if (feedback.length < 10) {
        throw new Error("Từ chối cần feedback cụ thể (ít nhất 10 ký tự).");
      }
      const mode = body.mode ?? "replan";
      post.review = { decision: "rejected", mode, feedback, at: nowIso() };

      if (mode === "quick_fix") {
        post.status = "queued";
        post.queuedReason = "quick_fix";
        post.progress = 0;
        post.note = "Chỉnh lại hình ảnh theo feedback…";
        post.generationAttempt += 1;
        post.error = undefined;
        post.cancelRequested = false;
        addEvent(project, `Sửa nhanh "${post.variant.title}" theo feedback.`);
        return;
      }

      post.status = "rejected";
      const version = Math.max(0, ...project.attempts.map((a) => a.version)) + 1;
      const at = nowIso();
      const attemptId = `att-${shortId(3)}`;
      project.attempts.push({
        id: attemptId,
        version,
        mode: "replan_after_reject",
        feedback,
        sourcePostId: post.id,
        status: "pending",
        createdAt: at,
        updatedAt: at,
        variants: [],
        formatVersion: formatVersionOf(project),
      });
      project.activeAttemptId = attemptId;
      addEvent(project, `Từ chối "${post.variant.title}" — Agent 01 lên kế hoạch lại (v${version}).`);
    });

    const project = await getProject(id);
    return Response.json({ project });
  } catch (error) {
    return apiError(error);
  }
}

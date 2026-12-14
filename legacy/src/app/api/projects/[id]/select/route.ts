import { z } from "zod";
import { addEvent, getProject, mutateProject } from "@/core/store";
import { apiError } from "@/core/api";
import { readSettings } from "@/core/settings";
import { formatVersionOf, type Post } from "@/core/types";
import { nowIso, shortId } from "@/core/util";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const bodySchema = z.object({
  attemptId: z.string().min(1, "Thiếu attemptId."),
  indexes: z.array(z.number().int().min(0).max(8)).max(9).default([]),
  feedback: z.string().trim().max(2000).optional(),
});

export async function POST(
  request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  try {
    const { id } = await params;
    const body = bodySchema.parse(await request.json());
    // Snapshot the current voice so retries/quick-fixes keep it even if the
    // global default changes later.
    const settings = await readSettings();

    const result = await mutateProject(id, (project) => {
      const attempt = project.attempts.find((a) => a.id === body.attemptId);
      if (!attempt) throw new Error("Không tìm thấy lần lên kế hoạch này.");
      if (attempt.status !== "done" || !attempt.variants.length) {
        throw new Error("Lần lên kế hoạch này chưa sẵn sàng.");
      }
      if (project.posts.some((p) => p.attemptId === attempt.id)) {
        throw new Error("Bạn đã chọn phương án cho lần lên kế hoạch này rồi.");
      }

      if (body.indexes.length === 0) {
        const feedback = (body.feedback ?? "").trim();
        if (feedback.length < 10) {
          throw new Error("Bắt buộc nhập feedback (ít nhất 10 ký tự) khi không chọn phương án nào.");
        }
        const version = Math.max(0, ...project.attempts.map((a) => a.version)) + 1;
        const at = nowIso();
        const nextId = `att-${shortId(3)}`;
        project.attempts.push({
          id: nextId,
          version,
          mode: "feedback",
          feedback,
          status: "pending",
          createdAt: at,
          updatedAt: at,
          variants: [],
          formatVersion: formatVersionOf(project),
        });
        project.activeAttemptId = nextId;
        addEvent(project, `Không chọn phương án — Agent 01 lên lại kế hoạch (v${version}).`);
        return { replanned: true, postIds: [] as string[] };
      }

      const unique = Array.from(new Set(body.indexes)).sort((a, b) => a - b);
      const postIds: string[] = [];
      for (const index of unique) {
        const variant = attempt.variants[index];
        if (!variant) throw new Error(`Phương án #${index + 1} không tồn tại.`);
        const at = nowIso();
        const post: Post = {
          id: `post-${shortId(3)}`,
          attemptId: attempt.id,
          createdAt: at,
          updatedAt: at,
          variant,
          status: "queued",
          queuedReason: "generate",
          progress: 0,
          note: "Đang chờ worker…",
          voice: { ...settings.tts },
          generationAttempt: 1,
          formatVersion: attempt.formatVersion ?? formatVersionOf(project),
        };
        project.posts.push(post);
        postIds.push(post.id);
      }
      addEvent(project, `Đã chọn ${postIds.length} phương án — bắt đầu sản xuất.`);
      return { replanned: false, postIds };
    });

    const project = await getProject(id);
    return Response.json({ ...result, project });
  } catch (error) {
    return apiError(error);
  }
}

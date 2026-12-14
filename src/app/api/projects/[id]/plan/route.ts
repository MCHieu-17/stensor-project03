import { z } from "zod";
import { addEvent, getProject, mutateProject } from "@/core/store";
import { apiError } from "@/core/api";
import { nowIso, shortId } from "@/core/util";
import { formatVersionOf } from "@/core/types";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const bodySchema = z.object({
  feedback: z.string().trim().max(2000).optional(),
});

export async function POST(
  request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  try {
    const { id } = await params;
    const raw = await request.json().catch(() => ({}));
    const body = bodySchema.parse(raw ?? {});

    await mutateProject(id, (project) => {
      if (project.attempts.some((a) => a.status === "pending" || a.status === "running")) {
        throw new Error("Agent 01 đang chạy, vui lòng chờ.");
      }
      const version = Math.max(0, ...project.attempts.map((a) => a.version)) + 1;
      const at = nowIso();
      project.attempts.push({
        id: `att-${shortId(3)}`,
        version,
        mode: "feedback",
        feedback: body.feedback ?? "",
        status: "pending",
        createdAt: at,
        updatedAt: at,
        variants: [],
        formatVersion: formatVersionOf(project),
      });
      project.activeAttemptId = project.attempts[project.attempts.length - 1].id;
      addEvent(
        project,
        body.feedback
          ? `Yêu cầu lên kế hoạch lại (v${version}) kèm feedback.`
          : `Yêu cầu lên kế hoạch lại (v${version}).`,
      );
    });

    const project = await getProject(id);
    return Response.json({ project });
  } catch (error) {
    return apiError(error);
  }
}

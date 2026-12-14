import { z } from "zod";
import { createProject, listProjects } from "@/core/store";
import { apiError } from "@/core/api";
import { activeProfile } from "@/format/store";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const bodySchema = z.object({
  idea: z.string().trim().min(6, "Ý tưởng cần ít nhất 6 ký tự.").max(600),
  researchPolicy: z.enum(["auto", "always", "off"]).default("auto"),
});

export async function GET() {
  try {
    const projects = await listProjects();
    return Response.json({
      projects: projects.map((project) => {
        const active = project.attempts.find((a) => a.id === project.activeAttemptId);
        const poster = project.posts.find((p) => p.posterFile || p.videoFile);
        return {
          id: project.id,
          idea: project.idea,
          stage: project.stage,
          createdAt: project.createdAt,
          updatedAt: project.updatedAt,
          variants: active?.variants.length ?? 0,
          posts: project.posts.length,
          approved: project.posts.filter((p) => p.status === "approved").length,
          cover: poster?.posterFile ?? null,
          coverPostId: poster?.id ?? null,
        };
      }),
    });
  } catch (error) {
    return apiError(error);
  }
}

export async function POST(request: Request) {
  try {
    const body = bodySchema.parse(await request.json());
    const profile = await activeProfile();
    const project = await createProject(body.idea, {
      researchPolicy: body.researchPolicy,
      formatVersion: profile.id,
    });
    return Response.json({ project }, { status: 201 });
  } catch (error) {
    return apiError(error);
  }
}

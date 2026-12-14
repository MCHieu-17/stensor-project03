import { ProjectView } from "@/components/ProjectView";
import { SiteHeader } from "@/components/SiteHeader";
import { readResearchRecord } from "@/lib/research/store";
import { getProject } from "@/lib/store";
import { readSettings } from "@/lib/settings";
import type { Project } from "@/lib/types";
import { notFound } from "next/navigation";

export const dynamic = "force-dynamic";

export default async function ProjectPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const project = (await getProject(id)) as Project | null;
  if (!project) notFound();
  const settings = await readSettings();

  const activeAttemptId =
    project.activeAttemptId ?? project.attempts[project.attempts.length - 1]?.id;
  const initialResearch = activeAttemptId
    ? await readResearchRecord(id, activeAttemptId)
    : null;

  return (
    <div className="shell">
      <SiteHeader />
      <ProjectView
        id={id}
        initial={project}
        settings={settings.tts}
        initialResearch={initialResearch}
      />
    </div>
  );
}

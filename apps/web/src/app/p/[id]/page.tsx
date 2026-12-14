import { ProjectLoader } from "@/components/ProjectLoader";
import { Shell } from "@/components/Shell";

export default async function ProjectPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <Shell>
      <ProjectLoader id={id} />
    </Shell>
  );
}

import type { Metadata } from "next";
import { ProjectLoader } from "@/components/ProjectLoader";

export const metadata: Metadata = { title: "Dự án" };

export default async function ProjectPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ProjectLoader id={id} />;
}

"use client";

import { FolderOpen, MoreHorizontal, Trash2 } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { EmptyState } from "@/components/app/EmptyState";
import { Notice } from "@/components/app/Notice";
import { PageContainer } from "@/components/app/PageContainer";
import { PageHeader } from "@/components/app/PageHeader";
import { Section } from "@/components/app/Section";
import { StagePill, needsUser } from "@/components/app/StatusPill";
import { DeleteProjectDialog } from "@/components/DeleteProjectDialog";
import { IdeaForm } from "@/components/IdeaForm";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { api, MARKETING } from "@/lib/api";
import type { ProjectStage } from "@/lib/types";

type Summary = {
  id: string;
  idea: string;
  stage: ProjectStage;
  updatedAt: string;
  variants: number;
  posts: number;
  approved: number;
  coverUrl: string | null;
  running: boolean;
};

type Filter = "all" | "running" | "done";

const FILTERS: Array<{ value: Filter; label: string; match: (stage: ProjectStage) => boolean }> = [
  { value: "all", label: "Tất cả", match: () => true },
  { value: "running", label: "Đang chạy", match: (stage) => stage === "planning" || stage === "producing" },
  { value: "done", label: "Hoàn tất", match: (stage) => stage === "done" },
];

function when(iso: string): string {
  const date = new Date(iso);
  const minutes = Math.round((Date.now() - date.getTime()) / 60000);
  if (minutes < 1) return "vừa xong";
  if (minutes < 60) return `${minutes} phút trước`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} giờ trước`;
  return new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit" }).format(date);
}

function ProjectRow({ project, onDeleted }: { project: Summary; onDeleted: () => void }) {
  const [deleting, setDeleting] = useState(false);
  const locked = project.stage === "planning" || project.stage === "producing";

  return (
    <li className="relative flex items-center gap-4 px-1 py-3 transition-colors hover:bg-muted">
      {project.coverUrl ? (
        <div className="h-[72px] w-[54px] shrink-0 overflow-hidden rounded-md border border-border bg-muted">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={project.coverUrl} alt="" className="size-full object-cover" />
        </div>
      ) : null}
      <div className="min-w-0 flex-1">
        <Link
          href={`/p/${project.id}`}
          className="line-clamp-2 font-medium leading-snug after:absolute after:inset-0 after:content-['']"
        >
          {project.idea}
        </Link>
        <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-meta text-muted-foreground">
          <StagePill stage={project.stage} />
          <span>{project.variants} phương án</span>
          <span>{project.posts} video</span>
          {project.approved > 0 ? <span className="font-medium text-success">{project.approved} đã duyệt</span> : null}
          <span>{when(project.updatedAt)}</span>
        </div>
      </div>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" size="icon" className="relative z-10" aria-label={`Tuỳ chọn cho dự án ${project.idea}`}>
            <MoreHorizontal aria-hidden />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem destructive disabled={locked} onSelect={() => setDeleting(true)}>
            <Trash2 />
            {locked ? "Không thể xoá khi đang chạy" : "Xoá dự án"}
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <DeleteProjectDialog
        projectId={project.id}
        idea={project.idea}
        open={deleting}
        onOpenChange={setDeleting}
        onDeleted={onDeleted}
      />
    </li>
  );
}

function ProjectList({ projects, onDeleted }: { projects: Summary[]; onDeleted: () => void }) {
  return (
    <ul className="divide-y divide-border border-y border-border">
      {projects.map((project) => (
        <ProjectRow key={project.id} project={project} onDeleted={onDeleted} />
      ))}
    </ul>
  );
}

export function HomeView() {
  const [projects, setProjects] = useState<Summary[] | null>(null);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState<Filter>("all");

  const load = useCallback(async () => {
    try {
      const data = await api<{ projects: Summary[] }>(`${MARKETING}/projects`);
      setProjects(data.projects);
      setError("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    }
  }, []);

  useEffect(() => {
    void load();
    const timer = setInterval(load, 4000);
    return () => clearInterval(timer);
  }, [load]);

  // Dự án đang chờ bạn nằm riêng ở đầu trang; danh sách bên dưới chỉ gồm phần còn lại.
  const waiting = useMemo(() => (projects ?? []).filter((p) => needsUser(p.stage)), [projects]);
  const others = useMemo(() => (projects ?? []).filter((p) => !needsUser(p.stage)), [projects]);
  const counts = useMemo(
    () => Object.fromEntries(FILTERS.map((f) => [f.value, others.filter((p) => f.match(p.stage)).length])),
    [others],
  );
  const visible = useMemo(() => {
    const match = FILTERS.find((f) => f.value === filter)!.match;
    return others.filter((p) => match(p.stage));
  }, [others, filter]);

  return (
    <PageContainer size="read" className="grid gap-10 [&>*]:min-w-0">
      <PageHeader title="Dự án" description="Nhập một ý tưởng, chọn trong 3 phương án rồi duyệt video dọc hoàn chỉnh." />

      {error ? <Notice tone="danger">{error}</Notice> : null}

      {waiting.length > 0 ? (
        <Section title="Chờ bạn" description={`${waiting.length} dự án cần bạn xem và quyết định.`}>
          <ProjectList projects={waiting} onDeleted={load} />
        </Section>
      ) : null}

      <Section title="Dự án mới">
        <IdeaForm researchAvailable />
      </Section>

      <Section title={waiting.length > 0 ? "Các dự án khác" : "Tất cả dự án"}>
        {projects === null ? (
          <div className="grid gap-3" aria-busy="true" aria-label="Đang tải dự án">
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
          </div>
        ) : projects.length === 0 ? (
          <EmptyState icon={<FolderOpen />} title="Chưa có dự án nào">
            Nhập một ý tưởng ở trên để bắt đầu.
          </EmptyState>
        ) : (
          <div className="grid gap-3">
            <ToggleGroup
              type="single"
              value={filter}
              onValueChange={(value) => value && setFilter(value as Filter)}
              aria-label="Lọc dự án"
              className="flex flex-wrap gap-1.5"
            >
              {FILTERS.map((f) => (
                <ToggleGroupItem key={f.value} value={f.value}>
                  {f.label}
                  <span className="ml-1.5 font-normal tabular-nums">{counts[f.value]}</span>
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
            {visible.length === 0 ? (
              <EmptyState title="Không có dự án nào trong mục này" />
            ) : (
              <ProjectList projects={visible} onDeleted={load} />
            )}
          </div>
        )}
      </Section>
    </PageContainer>
  );
}

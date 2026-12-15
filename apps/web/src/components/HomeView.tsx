"use client";

import { FolderOpen, MoreHorizontal, Trash2 } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { EmptyState } from "@/components/app/EmptyState";
import { Notice } from "@/components/app/Notice";
import { PageHeader } from "@/components/app/PageHeader";
import { StagePill, needsUser } from "@/components/app/StatusPill";
import { DeleteProjectDialog } from "@/components/DeleteProjectDialog";
import { IdeaForm } from "@/components/IdeaForm";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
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

type Filter = "all" | "needs" | "running" | "done";

const FILTERS: Array<{ value: Filter; label: string; match: (stage: ProjectStage) => boolean }> = [
  { value: "all", label: "Tất cả", match: () => true },
  { value: "needs", label: "Cần bạn duyệt", match: needsUser },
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
    <li className="relative flex items-center gap-4 px-4 py-3 transition-colors hover:bg-muted/60">
      <div className="h-[72px] w-[54px] shrink-0 overflow-hidden rounded-md border border-border bg-muted">
        {project.coverUrl ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={project.coverUrl} alt="" className="size-full object-cover" />
        ) : null}
      </div>
      <div className="min-w-0 flex-1">
        <Link
          href={`/p/${project.id}`}
          className="line-clamp-2 font-semibold leading-snug after:absolute after:inset-0 after:content-['']"
        >
          {project.idea}
        </Link>
        <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] text-muted-foreground">
          <StagePill stage={project.stage} />
          {project.variants > 1 ? <span>{project.variants} phương án</span> : null}
          <span>{project.posts} video</span>
          {project.approved > 0 ? <span className="font-semibold text-primary">{project.approved} đã duyệt</span> : null}
          <span>{when(project.updatedAt)}</span>
        </div>
      </div>
      {needsUser(project.stage) ? (
        <span className="hidden text-[13px] font-semibold text-warn sm:inline">Đang chờ bạn</span>
      ) : null}
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" size="icon" className="relative z-10" aria-label="Tuỳ chọn dự án">
            <MoreHorizontal />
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

  const counts = useMemo(
    () => Object.fromEntries(FILTERS.map((f) => [f.value, (projects ?? []).filter((p) => f.match(p.stage)).length])),
    [projects],
  );
  const visible = useMemo(() => {
    const match = FILTERS.find((f) => f.value === filter)!.match;
    return (projects ?? []).filter((p) => match(p.stage));
  }, [projects, filter]);

  return (
    <div className="grid gap-8 [&>*]:min-w-0">
      <PageHeader
        title="Dự án"
        description="Nhập ý tưởng, nhận ba hướng kể, chọn hướng bạn thích rồi duyệt video dọc hoàn chỉnh."
      />

      <Card>
        <CardContent>
          <h2 className="mb-4 text-base font-semibold">Tạo video mới</h2>
          <IdeaForm researchAvailable />
        </CardContent>
      </Card>

      <section className="grid gap-4 [&>*]:min-w-0">
        <Tabs value={filter} onValueChange={(value) => setFilter(value as Filter)}>
          <TabsList aria-label="Lọc dự án">
            {FILTERS.map((f) => (
              <TabsTrigger key={f.value} value={f.value}>
                {f.label}
                <span className="ml-1.5 text-xs font-normal text-muted-foreground">{counts[f.value]}</span>
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>

        {error ? <Notice tone="danger">{error}</Notice> : null}

        {projects === null ? (
          <div className="grid gap-3" aria-busy="true" aria-label="Đang tải dự án">
            <Skeleton className="h-20 w-full" />
            <Skeleton className="h-20 w-full" />
          </div>
        ) : projects.length === 0 ? (
          <EmptyState icon={<FolderOpen />} title="Chưa có dự án nào">
            Nhập một ý tưởng ở trên để bắt đầu.
          </EmptyState>
        ) : visible.length === 0 ? (
          <EmptyState title="Không có dự án nào trong mục này" />
        ) : (
          <Card>
            <ul className="divide-y divide-border">
              {visible.map((project) => (
                <ProjectRow key={project.id} project={project} onDeleted={load} />
              ))}
            </ul>
          </Card>
        )}
      </section>
    </div>
  );
}

"use client";

import { BellRing, Clapperboard, FolderOpen, MoreHorizontal, Plus, Trash2 } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { cn } from "@/lib/utils";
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

/** Một hàng dự án. `compact` (cột "Chờ bạn"): chỉ ý tưởng + giai đoạn, không ảnh bìa và số liệu. */
function ProjectRow({ project, onDeleted, compact = false }: { project: Summary; onDeleted: () => void; compact?: boolean }) {
  const [deleting, setDeleting] = useState(false);
  const locked = project.stage === "planning" || project.stage === "producing";

  return (
    <li className="relative flex items-center gap-4 px-4 py-3 transition-colors hover:bg-muted">
      {compact ? null : project.coverUrl ? (
        <div className="hidden h-14 w-10 shrink-0 overflow-hidden rounded-md border border-border bg-muted sm:block">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={project.coverUrl} alt="" className="size-full object-cover" />
        </div>
      ) : (
        <div className="hidden h-14 w-10 shrink-0 items-center justify-center rounded-md bg-muted text-muted-foreground sm:flex" aria-hidden>
          <Clapperboard className="size-4" />
        </div>
      )}
      <div className="min-w-0 flex-1">
        <Link
          href={`/p/${project.id}`}
          className="line-clamp-2 font-medium leading-snug after:absolute after:inset-0 after:content-['']"
        >
          {project.idea}
        </Link>
        <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-meta text-muted-foreground">
          <span className={cn(!compact && "sm:hidden")}>
            <StagePill stage={project.stage} />
          </span>
          {compact ? null : (
            <>
              <span>{project.variants} phương án</span>
              <span>{project.posts} video</span>
              {project.approved > 0 ? <span className="font-medium text-success">{project.approved} đã duyệt</span> : null}
            </>
          )}
          <span>{when(project.updatedAt)}</span>
        </div>
      </div>
      {compact ? null : (
        <div className="hidden w-32 shrink-0 sm:block">
          <StagePill stage={project.stage} />
        </div>
      )}
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" size="icon" className="relative z-10 shrink-0" aria-label={`Tuỳ chọn cho dự án ${project.idea}`}>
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

function ProjectList({ projects, onDeleted, compact = false }: { projects: Summary[]; onDeleted: () => void; compact?: boolean }) {
  return (
    <ul className="divide-y divide-border">
      {projects.map((project) => (
        <ProjectRow key={project.id} project={project} onDeleted={onDeleted} compact={compact} />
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
    <PageContainer className="grid gap-6 [&>*]:min-w-0">
      <PageHeader title="Dự án" description="Nhập một ý tưởng, chọn trong 3 phương án rồi duyệt video dọc hoàn chỉnh." />

      {error ? <Notice tone="danger">{error}</Notice> : null}

      {/* Hai cột: soạn + danh sách bên trái, việc đang chờ bạn bên phải (cột phải luôn có nội dung nên không để trống). */}
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_360px] [&>*]:min-w-0">
        <Section
          title="Chờ bạn"
          icon={<BellRing />}
          iconTone="warn"
          description={waiting.length > 0 ? `${waiting.length} dự án cần bạn xem và quyết định.` : undefined}
          panel
          flush
          className={cn("lg:sticky lg:top-6 lg:col-start-2 lg:row-span-2 lg:row-start-1", waiting.length === 0 && "hidden lg:grid")}
        >
          {waiting.length > 0 ? (
            <ProjectList projects={waiting} onDeleted={load} compact />
          ) : (
            <p className="px-5 py-6 text-ui text-muted-foreground">Không có dự án nào cần bạn quyết định lúc này.</p>
          )}
        </Section>

        <Section title="Dự án mới" icon={<Plus />} panel className="lg:col-start-1">
          <IdeaForm researchAvailable />
        </Section>

        <Section
          title={waiting.length > 0 ? "Các dự án khác" : "Tất cả dự án"}
          icon={<FolderOpen />}
          iconTone="neutral"
          panel
          flush
          className="lg:col-start-1"
          actions={
            projects !== null && projects.length > 0 ? (
              <ToggleGroup
                type="single"
                value={filter}
                onValueChange={(value) => value && setFilter(value as Filter)}
                aria-label="Lọc dự án"
              >
                {FILTERS.map((f) => (
                  <ToggleGroupItem key={f.value} value={f.value}>
                    {f.label}
                    <span className="ml-1.5 font-normal tabular-nums">{counts[f.value]}</span>
                  </ToggleGroupItem>
                ))}
              </ToggleGroup>
            ) : undefined
          }
        >
          {projects === null ? (
            <div className="grid gap-3 p-5" aria-busy="true" aria-label="Đang tải dự án">
              <Skeleton className="h-16 w-full" />
              <Skeleton className="h-16 w-full" />
            </div>
          ) : projects.length === 0 ? (
            <div className="p-5">
              <EmptyState icon={<FolderOpen />} title="Chưa có dự án nào">
                Nhập một ý tưởng ở trên để bắt đầu.
              </EmptyState>
            </div>
          ) : visible.length === 0 ? (
            <p className="px-5 py-6 text-ui text-muted-foreground">Không có dự án nào trong mục này.</p>
          ) : (
            <ProjectList projects={visible} onDeleted={load} />
          )}
        </Section>
      </div>
    </PageContainer>
  );
}

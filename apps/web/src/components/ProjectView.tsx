"use client";

import { ArrowLeft, MoreHorizontal, Trash2 } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import type { ResearchRecord, VoiceSnapshot } from "@contracts/types";
import { Card } from "@/components/ui/card";
import { MetaList } from "@/components/app/MetaList";
import { Notice } from "@/components/app/Notice";
import { PageContainer } from "@/components/app/PageContainer";
import { StageStrip } from "@/components/app/StageStrip";
import { StagePill } from "@/components/app/StatusPill";
import { DeleteProjectDialog } from "@/components/DeleteProjectDialog";
import { EventLogSheet } from "@/components/project/EventLogSheet";
import { PlanReview } from "@/components/project/PlanReview";
import { FailedPlanPanel, PlanningPanel } from "@/components/project/PlanningPanel";
import { PostCard } from "@/components/project/PostCard";
import { StageStepper } from "@/components/project/StageStepper";
import { PENDING, useProject } from "@/components/project/useProject";
import { VoiceSheet } from "@/components/voices/VoiceSheet";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import type { Project } from "@/lib/types";
import { voiceName } from "@/lib/voice-display";

type Props = {
  id: string;
  initial: Project;
  settings: VoiceSnapshot;
  initialResearch?: ResearchRecord | null;
};

export function ProjectView({ id, initial, settings, initialResearch = null }: Props) {
  const p = useProject(id, initial, initialResearch);
  const { project, activeAttempt, currentPosts, approvedPosts } = p;
  const [voice, setVoice] = useState<VoiceSnapshot>(settings);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    document.title = `${project.idea} · Stensor Studio`;
  }, [project.idea]);

  const running = currentPosts.filter((post) => PENDING.includes(post.status)).length;
  const waiting = currentPosts.filter((post) => post.status === "ready").length;

  const postList = (posts: typeof currentPosts) => (
    <div className="grid gap-4">
      {posts.map((post) => (
        <PostCard
          key={post.id}
          post={post}
          busy={p.isPostBusy(post.id)}
          onCopy={p.copy}
          onReview={p.review}
          onRetry={p.retry}
          onCancel={p.cancel}
        />
      ))}
    </div>
  );

  const sources = project.research?.status === "done" ? project.research.sourceCount : 0;
  const formatVersion = activeAttempt?.formatVersion ?? project.formatVersion ?? "v1";

  return (
    <PageContainer className="grid gap-6 [&>*]:min-w-0">
      <div className="grid gap-3">
        <Link href="/" className="inline-flex w-fit items-center gap-1.5 text-ui font-medium text-muted-foreground hover:text-foreground">
          <ArrowLeft className="size-4" aria-hidden />
          Tất cả dự án
        </Link>

        <Card className="grid gap-4 p-5">
        <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
          <h1 className="min-w-0 max-w-3xl flex-1 basis-80 text-title font-semibold leading-tight">{project.idea}</h1>
          <div className="flex items-center gap-2">
            <VoiceSheet voice={voice} onChanged={setVoice} />
            <EventLogSheet events={project.events} />
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" size="icon" aria-label="Tuỳ chọn dự án">
                  <MoreHorizontal aria-hidden />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                <DropdownMenuItem destructive disabled={p.hasActiveWork} onSelect={() => setDeleting(true)}>
                  <Trash2 />
                  {p.hasActiveWork ? "Không thể xoá khi đang chạy" : "Xoá dự án"}
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
          <StagePill stage={project.stage} />
          <MetaList
            items={[
              { label: "Giọng đọc", value: voiceName(voice) },
              { label: "Luật định dạng", value: <Link href="/formats" className="underline underline-offset-2 hover:text-primary">{formatVersion}</Link> },
              ...(sources ? [{ label: "Nguồn tham khảo", value: sources }] : []),
              { label: "Video", value: approvedPosts.length ? `${project.posts.length} (${approvedPosts.length} đã duyệt)` : project.posts.length },
            ]}
          />
        </div>
        <div className="border-t border-border pt-4">
          <StageStepper stage={project.stage} />
        </div>
        </Card>
      </div>

      {p.hasLegacyTruncation ? (
        <Notice tone="warn" title="Kịch bản cũ còn câu bị cắt bằng dấu ba chấm">
          Đây là dữ liệu từ trước khi luật mới được áp dụng. Hãy viết lại phương án nếu muốn video mới có câu hoàn chỉnh;
          video đã dựng vẫn giữ nguyên.
        </Notice>
      ) : null}

      {p.error ? (
        <Notice
          tone="danger"
          title="Thao tác chưa thực hiện được"
          action={
            <Button variant="link" size="sm" onClick={() => p.setError("")}>
              Ẩn thông báo
            </Button>
          }
        >
          {p.error}
        </Notice>
      ) : null}

      {project.stage === "planning" ? (
        <PlanningPanel attempt={activeAttempt} research={project.research ?? undefined} busy={p.busy} onRetry={p.replan} />
      ) : null}

      {project.stage === "plan_review" ? (
        activeAttempt && activeAttempt.status === "failed" ? (
          <FailedPlanPanel attempt={activeAttempt} busy={p.busy} onRetry={p.replan} />
        ) : activeAttempt?.variants.length ? (
          <PlanReview
            key={activeAttempt.id}
            attempt={activeAttempt}
            research={p.researchRecord}
            busy={p.busy}
            onCopy={p.copy}
            onSubmit={p.submitSelection}
          />
        ) : (
          <p className="text-ui text-muted-foreground">
            Chưa có phương án nào.{" "}
            <Button variant="link" size="sm" onClick={() => void p.replan("")}>
              Thử lại
            </Button>
          </p>
        )
      ) : null}

      {project.stage === "producing" ? (
        <>
          <StageStrip tone="system" title="Hệ thống đang tạo video">
            {running} video đang chạy. Khi xong bạn sẽ được mời duyệt.
          </StageStrip>
          {postList(currentPosts)}
        </>
      ) : null}

      {project.stage === "final_review" ? (
        <>
          <StageStrip tone="mine" title="Chờ bạn duyệt video">
            Xem từng video rồi duyệt hoặc yêu cầu sửa ({waiting} video đang chờ).
          </StageStrip>
          {postList(currentPosts)}
        </>
      ) : null}

      {project.stage === "done" ? (
        <>
          <StageStrip tone="done" title="Hoàn tất">
            Đã lưu {approvedPosts.length} video kèm phụ đề và 3 caption (TikTok, Reels, Shorts).
          </StageStrip>
          {postList(approvedPosts)}
          <div>
            <Button variant="primary" asChild>
              <Link href="/">Tạo dự án mới</Link>
            </Button>
          </div>
        </>
      ) : null}

      <DeleteProjectDialog
        projectId={project.id}
        idea={project.idea}
        open={deleting}
        onOpenChange={setDeleting}
        redirectToHome
      />
    </PageContainer>
  );
}

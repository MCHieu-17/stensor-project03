"use client";

import { ArrowLeft, MoreHorizontal, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import type { ResearchRecord, VoiceSnapshot } from "@contracts/types";
import { Notice } from "@/components/app/Notice";
import { StagePill } from "@/components/app/StatusPill";
import { DeleteProjectDialog } from "@/components/DeleteProjectDialog";
import { EventLogSheet } from "@/components/project/EventLogSheet";
import { NextAction } from "@/components/project/NextAction";
import { PlanReview } from "@/components/project/PlanReview";
import { FailedPlanPanel, PlanningPanel } from "@/components/project/PlanningPanel";
import { PostCard } from "@/components/project/PostCard";
import { StageStepper } from "@/components/project/StageStepper";
import { PENDING, useProject } from "@/components/project/useProject";
import { VoiceSheet } from "@/components/voices/VoiceSheet";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import type { Project } from "@/lib/types";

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

  const running = currentPosts.filter((post) => PENDING.includes(post.status)).length;
  const waiting = currentPosts.filter((post) => post.status === "ready").length;

  const postList = (posts: typeof currentPosts) => (
    <div className="grid gap-4">
      {posts.map((post) => (
        <PostCard
          key={post.id}
          post={post}
          busy={p.busy}
          onCopy={p.copy}
          onReview={p.review}
          onRetry={p.retry}
          onCancel={p.cancel}
        />
      ))}
    </div>
  );

  return (
    <div className="grid gap-6 [&>*]:min-w-0">
      <div>
        <Link href="/" className="mb-3 inline-flex items-center gap-1.5 text-sm font-semibold text-muted-foreground hover:text-foreground">
          <ArrowLeft className="size-4" />
          Tất cả dự án
        </Link>

        <div className="flex items-start justify-between gap-4">
          <h1 className="min-w-0 max-w-3xl text-[22px] font-semibold leading-tight tracking-tight">{project.idea}</h1>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon" aria-label="Tuỳ chọn dự án">
                <MoreHorizontal />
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

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <StagePill stage={project.stage} />
          <VoiceSheet voice={voice} onChanged={setVoice} />
          <Button size="sm" asChild>
            <Link href="/formats" title="Luật định dạng của dự án">
              Định dạng {activeAttempt?.formatVersion ?? project.formatVersion ?? "v1"}
            </Link>
          </Button>
          <EventLogSheet events={project.events} />
          {activeAttempt ? <Badge tone="outline" title="Lần lên kế hoạch">Kế hoạch v{activeAttempt.version}</Badge> : null}
          {project.research?.status === "done" && project.research.sourceCount ? (
            <Badge tone="primary" title="Số nguồn đã tham khảo">
              {project.research.sourceCount} nguồn
            </Badge>
          ) : null}
          <span className="text-[13px] text-muted-foreground">{project.posts.length} video</span>
          {approvedPosts.length ? (
            <span className="text-[13px] font-semibold text-primary">{approvedPosts.length} đã duyệt</span>
          ) : null}
        </div>
      </div>

      <StageStepper stage={project.stage} />

      {p.hasLegacyTruncation ? (
        <Notice tone="warn" title="Kịch bản cũ còn câu bị cắt bằng dấu ba chấm">
          Đây là dữ liệu từ trước khi luật mới được áp dụng. Hãy lên kế hoạch lại nếu muốn video mới có câu hoàn chỉnh;
          video đã dựng vẫn giữ nguyên.
        </Notice>
      ) : null}

      {p.error ? (
        <Notice
          tone="danger"
          title="Có lỗi"
          action={
            <Button variant="link" size="sm" onClick={() => p.setError("")}>
              Đóng
            </Button>
          }
        >
          {p.error}
        </Notice>
      ) : null}

      {project.stage === "planning" ? (
        <>
          <NextAction stage="planning">Hệ thống đang viết kế hoạch. Bạn chưa cần làm gì, trang tự cập nhật.</NextAction>
          <PlanningPanel attempt={activeAttempt} research={project.research ?? undefined} busy={p.busy} onRetry={p.replan} />
        </>
      ) : null}

      {project.stage === "plan_review" ? (
        activeAttempt && activeAttempt.status === "failed" ? (
          <FailedPlanPanel attempt={activeAttempt} busy={p.busy} onRetry={p.replan} />
        ) : activeAttempt?.variants.length ? (
          <>
            <NextAction stage="plan_review">
              {activeAttempt.variants.length === 1
                ? "Xem kế hoạch rồi bấm “Tạo video”. Chưa ổn thì gửi góp ý để hệ thống viết lại."
                : "Chọn ít nhất 1 phương án rồi bấm “Tạo video”. Không phương án nào ổn thì gửi góp ý để hệ thống viết lại."}
            </NextAction>
            <PlanReview
              key={activeAttempt.id}
              attempt={activeAttempt}
              research={p.researchRecord}
              busy={p.busy}
              onCopy={p.copy}
              onSubmit={p.submitSelection}
            />
          </>
        ) : (
          <Card>
            <CardContent className="text-center text-sm text-muted-foreground">
              Chưa có kế hoạch nào.{" "}
              <Button variant="link" size="sm" onClick={() => void p.replan("")}>
                Thử lại
              </Button>
            </CardContent>
          </Card>
        )
      ) : null}

      {project.stage === "producing" ? (
        <>
          <NextAction stage="producing">
            Hệ thống đang viết lời, thu giọng đọc và dựng video ({running} đang chạy). Khi xong bạn sẽ được mời duyệt.
          </NextAction>
          {postList(currentPosts)}
        </>
      ) : null}

      {project.stage === "final_review" ? (
        <>
          <NextAction stage="final_review">
            Xem từng video rồi bấm “Duyệt & lưu”. Chưa ổn thì bấm “Yêu cầu sửa” ({waiting} video đang chờ bạn).
          </NextAction>
          {postList(currentPosts)}
          {approvedPosts.length ? (
            <Notice tone="success" title={`${approvedPosts.length} video đã được duyệt`}>
              Các video này đã được lưu và không bị ảnh hưởng bởi các bước sau.
            </Notice>
          ) : null}
        </>
      ) : null}

      {project.stage === "done" ? (
        <>
          <NextAction stage="done">
            Đã lưu {approvedPosts.length} video, mỗi video kèm thumbnail, phụ đề và mô tả. Tải video về hoặc copy mô tả để dùng.
          </NextAction>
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
    </div>
  );
}

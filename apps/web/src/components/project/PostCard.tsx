"use client";

import { Check, CheckCircle2, Download, FileText, Pencil, RotateCcw } from "lucide-react";
import { useState } from "react";
import { CopyButton } from "@/components/app/CopyButton";
import { Notice } from "@/components/app/Notice";
import { PostStatusPill } from "@/components/app/StatusPill";
import { Button } from "@/components/ui/button";
import { Disclosure } from "@/components/ui/disclosure";
import { Progress } from "@/components/ui/progress";
import { Spinner } from "@/components/ui/spinner";
import type { Post } from "@/lib/types";
import { displayVoice } from "@/lib/voice-display";
import { cn } from "@/lib/utils";
import { ReviewDialog } from "./ReviewDialog";
import { CaptionTabs, captionText } from "./CaptionTabs";
import { PENDING, fmtDuration, friendlyText } from "./useProject";
import { VideoFrame } from "./VideoFrame";

const STEPS = [
  { status: "writing_spec", label: "Thiết kế hình" },
  { status: "synthesizing", label: "Tạo giọng đọc" },
  { status: "rendering", label: "Dựng video" },
] as const;

function Pipeline({ status }: { status: Post["status"] }) {
  const current = STEPS.findIndex((step) => step.status === status);
  return (
    <ol className="flex flex-wrap gap-x-4 gap-y-1.5" aria-label="Các bước tạo video">
      {STEPS.map((step, index) => {
        const done = current > index;
        const active = current === index;
        return (
          <li
            key={step.status}
            aria-current={active ? "step" : undefined}
            className={cn("flex items-center gap-1.5 text-meta font-medium", done ? "text-success" : active ? "text-foreground" : "text-muted-foreground")}
          >
            {done ? (
              <Check className="size-4" strokeWidth={3} aria-hidden />
            ) : active ? (
              <Spinner className="size-4 text-info" />
            ) : (
              <span className="size-4 rounded-full border border-input" aria-hidden />
            )}
            {step.label}
            <span className="sr-only">{done ? " (đã xong)" : active ? " (đang làm)" : " (chưa tới)"}</span>
          </li>
        );
      })}
    </ol>
  );
}

export function PostCard({
  post,
  busy,
  onCopy,
  onReview,
  onRetry,
  onCancel,
}: {
  post: Post;
  /** Chỉ thao tác đang chạy trên đúng video này (không phải cả dự án). */
  busy: boolean;
  onCopy: (text: string) => void;
  onReview: (
    postId: string,
    decision: "approved" | "rejected",
    mode?: "quick_fix" | "replan",
    feedback?: string,
  ) => Promise<boolean>;
  onRetry: (postId: string) => void;
  onCancel: (postId: string) => void;
}) {
  const [reviewOpen, setReviewOpen] = useState(false);

  const pending = PENDING.includes(post.status);
  const approved = post.status === "approved" && Boolean(post.acceptedDir);
  const video = (approved ? post.acceptedUrls?.video : post.videoUrl) ?? "";
  const poster = (approved ? post.acceptedUrls?.thumbnail : post.posterUrl) ?? "";
  const hasVideo = Boolean(video || poster) && !pending && post.status !== "failed";
  const captionsText = (post.variant.captions ?? []).map(captionText).join("\n\n---\n\n");
  const frameState = post.status === "failed" ? "failed" : pending ? (post.status === "queued" ? "queued" : "running") : "ready";

  return (
    <article
      aria-labelledby={`post-${post.id}-title`}
      className={cn("grid gap-4 rounded-lg border border-border bg-surface p-4 sm:p-5", hasVideo && "md:grid-cols-[200px_1fr] md:gap-6")}
    >
      <div className={cn(!hasVideo && "flex items-start gap-4")}>
        <VideoFrame src={video || undefined} poster={poster || undefined} state={hasVideo ? "ready" : frameState} />
        {!hasVideo ? <Heading post={post} /> : null}
        {post.thumbUrls?.length && hasVideo ? (
          <div className="mt-2 flex gap-1.5">
            {post.thumbUrls.map((url, index) =>
              url ? (
                <a key={url} href={url} target="_blank" rel="noreferrer" title={`Ảnh kiểm tra ${index + 1}`}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={url} alt={`Ảnh kiểm tra ${index + 1}`} className="aspect-[9/16] w-12 rounded-sm border border-border object-cover" />
                </a>
              ) : null,
            )}
          </div>
        ) : null}
      </div>

      <div className="flex min-w-0 flex-col gap-4">
        {hasVideo ? <Heading post={post} /> : null}

        {pending ? (
          <div className="grid gap-3">
            <Pipeline status={post.status} />
            <div className="grid gap-1.5">
              <div className="flex justify-between text-meta text-muted-foreground">
                <span>{friendlyText(post.note || "Đang xử lý")}</span>
                <span className="tabular-nums">{Math.round(post.progress * 100)}%</span>
              </div>
              <Progress label="Tiến độ tạo video" value={Math.max(3, post.progress * 100)} />
            </div>
            <div>
              <Button size="sm" onClick={() => onCancel(post.id)} disabled={busy}>
                Huỷ video này
              </Button>
            </div>
          </div>
        ) : null}

        {post.status === "ready" ? (
          <>
            {(post.variant.captions?.length ?? 0) ? (
              <div className="grid gap-2">
                <h4 className="text-ui font-semibold">Caption và hashtag theo nền tảng</h4>
                <CaptionTabs captions={post.variant.captions ?? []} onCopy={onCopy} />
              </div>
            ) : null}
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="primary" size="lg" loading={busy && !reviewOpen} disabled={busy} onClick={() => void onReview(post.id, "approved")}>
                <Check aria-hidden />
                Duyệt video
              </Button>
              <Button size="lg" disabled={busy} onClick={() => setReviewOpen(true)}>
                <Pencil aria-hidden />
                Yêu cầu sửa
              </Button>
              {post.srtUrl ? (
                <Button variant="ghost" asChild>
                  <a href={post.srtUrl}>
                    <FileText aria-hidden />
                    Tải phụ đề SRT
                  </a>
                </Button>
              ) : null}
            </div>
            <ReviewDialog
              open={reviewOpen}
              onOpenChange={setReviewOpen}
              busy={busy}
              onSubmit={(mode, feedback) => onReview(post.id, "rejected", mode, feedback)}
            />
          </>
        ) : null}

        {post.status === "failed" ? (
          <Notice
            tone="danger"
            title="Video bị lỗi"
            action={
              <Button size="sm" onClick={() => onRetry(post.id)} disabled={busy}>
                <RotateCcw aria-hidden />
                Thử lại
              </Button>
            }
          >
            Hệ thống chưa thể hoàn tất video này.
            <Disclosure title="Chi tiết lỗi" className="mt-1">
              <pre className="whitespace-pre-wrap break-words text-meta">{post.error ?? "Không rõ nguyên nhân."}</pre>
            </Disclosure>
          </Notice>
        ) : null}

        {post.status === "approved" ? (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4">
            <p className="flex items-center gap-2 text-ui">
              <CheckCircle2 className="size-4 text-success" aria-hidden />
              <span className="text-muted-foreground">Video, 3 caption và phụ đề đã sẵn sàng.</span>
            </p>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" asChild>
                <a href={post.acceptedUrls?.video ?? undefined} download>
                  <Download aria-hidden />
                  Tải video
                </a>
              </Button>
              {(post.variant.captions?.length ?? 0) ? (
                <CopyButton text={captionsText} onCopy={onCopy} variant="secondary">
                  Copy cả 3 caption
                </CopyButton>
              ) : null}
            </div>
          </div>
        ) : null}

        {post.review?.decision === "rejected" && (post.status === "approved" || post.status === "rejected") ? (
          <p className="text-meta text-muted-foreground">
            Cần sửa ({post.review.mode === "quick_fix" ? "sửa nhanh" : "viết lại phương án"}): {post.review.feedback}
          </p>
        ) : null}

        {post.status !== "ready" && post.status !== "approved" ? (
          <Disclosure title="Caption và dàn ý">
            <div className="grid gap-2 text-ui">
              {(post.variant.captions?.length ?? 0) ? (
                <CaptionTabs captions={post.variant.captions ?? []} onCopy={onCopy} />
              ) : (
                <p className="text-meta text-muted-foreground">Hệ thống đang viết caption cho từng nền tảng cùng lúc với video.</p>
              )}
              <p className="text-meta text-muted-foreground">Kiểu mở đầu: {post.variant.angle}</p>
            </div>
          </Disclosure>
        ) : null}
      </div>
    </article>
  );
}

function Heading({ post }: { post: Post }) {
  return (
    <div className="min-w-0">
      <div className="mb-1.5 flex flex-wrap items-center gap-x-3 gap-y-1">
        {post.status === "failed" ? null : <PostStatusPill status={post.status} />}
        {post.voice ? <span className="text-meta text-muted-foreground">Giọng {displayVoice(post.voice.voice)}</span> : null}
        <span className="text-meta tabular-nums text-muted-foreground">{fmtDuration(post.durationSec)}</span>
      </div>
      <h3 id={`post-${post.id}-title`} className="text-subheading font-semibold">
        {post.variant.title}
      </h3>
    </div>
  );
}

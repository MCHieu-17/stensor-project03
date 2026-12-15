"use client";

import { Check, Copy, Download, FileText, Loader2, RotateCcw, Wrench } from "lucide-react";
import { useState } from "react";
import { Notice } from "@/components/app/Notice";
import { PostStatusPill } from "@/components/app/StatusPill";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { PLATFORM_LABEL, POST_STATUS_LABEL } from "@/lib/labels";
import type { Post } from "@/lib/types";
import { displayVoice } from "@/lib/voice-display";
import { cn } from "@/lib/utils";
import { ReviewDialog } from "./ReviewDialog";
import { PENDING, fmtDuration, friendlyText, hashtagText } from "./useProject";

const STEPS = [
  { status: "writing_spec", label: "Thiết kế hình" },
  { status: "synthesizing", label: "Tạo giọng đọc" },
  { status: "rendering", label: "Dựng video" },
] as const;

function Pipeline({ status }: { status: Post["status"] }) {
  const current = STEPS.findIndex((step) => step.status === status);
  return (
    <ol className="flex flex-wrap gap-x-4 gap-y-1.5" aria-label="Các bước dựng video">
      {STEPS.map((step, index) => {
        const done = current > index;
        const active = current === index;
        return (
          <li
            key={step.status}
            className={cn(
              "flex items-center gap-1.5 text-[13px] font-semibold",
              done ? "text-primary" : active ? "text-foreground" : "text-muted-foreground",
            )}
          >
            {done ? (
              <Check className="size-4" strokeWidth={3} />
            ) : active ? (
              <Loader2 className="size-4 animate-spin text-info" />
            ) : (
              <span className="size-4 rounded-full border border-input" />
            )}
            {step.label}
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
  busy: string;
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
  const tags = hashtagText(post.variant.hashtags);
  const caption = `${post.variant.caption}\n\n${tags.join(" ")}`;
  const locked = Boolean(busy);

  return (
    <Card className="grid gap-5 p-4 sm:p-5 md:grid-cols-[220px_1fr]">
      <div className="mx-auto w-full max-w-[220px] md:mx-0">
        <div className="relative aspect-[9/16] overflow-hidden rounded-lg border border-border bg-foreground">
          {video ? (
            <video src={video} controls poster={poster || undefined} preload="metadata" className="size-full object-contain" />
          ) : poster ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={poster} alt="" className="size-full object-contain" />
          ) : (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 p-4 text-center text-xs text-background/75">
              {pending ? <Loader2 className="size-5 animate-spin" /> : null}
              {POST_STATUS_LABEL[post.status]}
            </div>
          )}
        </div>
        {post.thumbUrls?.length ? (
          <div className="mt-2 flex gap-1.5">
            {post.thumbUrls.map((url, index) =>
              url ? (
                <a key={url} href={url} target="_blank" rel="noreferrer" title={`Ảnh kiểm tra ${index + 1}`}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={url}
                    alt={`Ảnh kiểm tra ${index + 1}`}
                    className="aspect-[9/16] w-12 rounded-sm border border-border object-cover"
                  />
                </a>
              ) : null,
            )}
          </div>
        ) : null}
      </div>

      <div className="flex min-w-0 flex-col gap-3">
        <div>
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <PostStatusPill status={post.status} />
            <Badge tone="info">{PLATFORM_LABEL[post.variant.platform]}</Badge>
            {post.voice ? (
              <Badge tone="outline" title="Giọng đã dùng khi tạo video">
                {displayVoice(post.voice.voice)}
              </Badge>
            ) : null}
            <span className="text-[13px] text-muted-foreground">{fmtDuration(post.durationSec)}</span>
          </div>
          <h3 className="text-lg font-semibold leading-snug tracking-tight">{post.variant.title}</h3>
        </div>

        {pending ? (
          <div className="grid gap-3">
            <Pipeline status={post.status} />
            <div className="grid gap-1.5">
              <div className="flex justify-between text-[13px] text-muted-foreground">
                <span>{friendlyText(post.note || "Đang xử lý")}</span>
                <span>{Math.round(post.progress * 100)}%</span>
              </div>
              <Progress value={Math.max(3, post.progress * 100)} />
            </div>
            <div>
              <Button size="sm" onClick={() => onCancel(post.id)} disabled={locked}>
                Huỷ video này
              </Button>
            </div>
          </div>
        ) : null}

        {post.status === "ready" ? (
          <>
            <div className="grid gap-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-semibold">Caption & hashtag</span>
                <Button variant="ghost" size="sm" onClick={() => onCopy(caption)}>
                  <Copy />
                  Copy để đăng
                </Button>
              </div>
              <p className="whitespace-pre-wrap rounded-md border border-border bg-background px-3 py-2.5 text-[15px] leading-relaxed">
                {post.variant.caption}
              </p>
              <div className="flex flex-wrap gap-x-2 text-[13px] font-semibold text-info">
                {tags.map((tag) => (
                  <span key={tag}>{tag}</span>
                ))}
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <Button variant="primary" size="lg" disabled={locked} onClick={() => void onReview(post.id, "approved")}>
                {locked ? <Loader2 className="animate-spin" /> : <Check />}
                Duyệt & lưu
              </Button>
              <Button size="lg" disabled={locked} onClick={() => setReviewOpen(true)}>
                <Wrench />
                Yêu cầu sửa
              </Button>
              {post.srtUrl ? (
                <Button variant="ghost" asChild>
                  <a href={post.srtUrl}>
                    <FileText />
                    Tải SRT
                  </a>
                </Button>
              ) : null}
            </div>
            <ReviewDialog
              open={reviewOpen}
              onOpenChange={setReviewOpen}
              busy={locked}
              onSubmit={(mode, feedback) => onReview(post.id, "rejected", mode, feedback)}
            />
          </>
        ) : null}

        {post.status === "failed" ? (
          <Notice
            tone="danger"
            title="Video bị lỗi"
            action={
              <Button size="sm" onClick={() => onRetry(post.id)} disabled={locked}>
                <RotateCcw />
                Thử lại
              </Button>
            }
          >
            Hệ thống chưa thể hoàn tất video này.
            <details className="mt-2">
              <summary className="cursor-pointer text-[13px] font-semibold">Chi tiết lỗi</summary>
              <pre className="mt-1.5 whitespace-pre-wrap break-words text-xs">{post.error ?? "Không rõ nguyên nhân."}</pre>
            </details>
          </Notice>
        ) : null}

        {post.status === "approved" ? (
          <Notice
            tone="success"
            title="Đã lưu video"
            action={
              <div className="flex shrink-0 flex-wrap gap-2">
                <Button size="sm" asChild>
                  <a href={post.acceptedUrls?.video ?? undefined} download>
                    <Download />
                    Tải video
                  </a>
                </Button>
                <Button size="sm" onClick={() => onCopy(caption)}>
                  <Copy />
                  Copy caption
                </Button>
              </div>
            }
          >
            Video, caption và phụ đề đã sẵn sàng.
          </Notice>
        ) : null}

        {post.review?.decision === "rejected" && (post.status === "approved" || post.status === "rejected") ? (
          <p className="text-[13px] text-muted-foreground">
            Bị từ chối ({post.review.mode === "quick_fix" ? "sửa nhanh" : "lên kế hoạch lại"}): {post.review.feedback}
          </p>
        ) : null}

        {post.status !== "ready" && post.status !== "approved" ? (
          <details className="rounded-md border border-border">
            <summary className="cursor-pointer px-3 py-2 text-[13px] font-semibold text-muted-foreground hover:text-foreground">
              Caption & dàn ý
            </summary>
            <div className="grid gap-2 border-t border-border px-3 py-3 text-sm">
              <p className="whitespace-pre-wrap">{post.variant.caption}</p>
              <div className="flex flex-wrap gap-x-2 text-[13px] font-semibold text-info">
                {tags.map((tag) => (
                  <span key={tag}>{tag}</span>
                ))}
              </div>
              <p className="text-[13px] text-muted-foreground">{post.variant.angle}</p>
            </div>
          </details>
        ) : null}
      </div>
    </Card>
  );
}

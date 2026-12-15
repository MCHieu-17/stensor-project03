"use client";

import { Loader2, RotateCcw } from "lucide-react";
import { useState } from "react";
import { Notice } from "@/components/app/Notice";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Textarea } from "@/components/ui/input";
import type { ResearchMeta } from "@contracts/types";
import type { PlanAttempt } from "@/lib/types";

function ErrorDetails({ text }: { text: string }) {
  return (
    <details className="mt-2">
      <summary className="cursor-pointer text-[13px] font-semibold">Chi tiết lỗi</summary>
      <pre className="mt-1.5 whitespace-pre-wrap break-words text-xs">{text}</pre>
    </details>
  );
}

/** Đang lên kế hoạch, hoặc lên kế hoạch thất bại (kèm ô góp ý và nút Thử lại). */
export function PlanningPanel({
  attempt,
  research,
  busy,
  onRetry,
}: {
  attempt?: PlanAttempt;
  research?: ResearchMeta;
  busy: string;
  onRetry: (feedback: string) => Promise<boolean>;
}) {
  const [feedback, setFeedback] = useState("");

  if (attempt?.status === "failed") {
    return (
      <Card>
        <CardContent className="grid gap-4">
          <Notice tone="danger" title="Không tạo được kế hoạch">
            Hệ thống chưa thể hoàn tất bước này.
            <ErrorDetails text={attempt.error ?? "Không rõ nguyên nhân."} />
          </Notice>
          <div className="grid gap-1.5">
            <label htmlFor="retry-feedback" className="text-sm font-semibold">
              Góp ý thêm cho lần thử tiếp theo (tuỳ chọn)
            </label>
            <Textarea
              id="retry-feedback"
              value={feedback}
              onChange={(event) => setFeedback(event.target.value)}
              placeholder="Ví dụ: bám sát ví dụ đời thường hơn, đừng dùng từ chuyên môn…"
            />
          </div>
          <div>
            <Button variant="primary" disabled={Boolean(busy)} onClick={() => void onRetry(feedback)}>
              {busy ? <Loader2 className="animate-spin" /> : <RotateCcw />}
              Thử lại
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  const label =
    attempt?.status === "pending"
      ? "Đang xếp hàng xử lý"
      : research?.status === "running"
        ? research.needsSearch === true
          ? "Đang tìm thông tin mới trên web"
          : "Đang kiểm tra thông tin"
        : "Đang viết 3 phương án";

  return (
    <Card>
      <CardContent className="grid gap-2">
        <div className="flex items-center gap-2.5 font-semibold">
          <Loader2 className="size-4 animate-spin text-info" />
          {label}…
        </div>
        <p className="text-sm text-muted-foreground">
          Trang tự cập nhật. Nếu trạng thái đứng yên quá lâu, hãy tải lại trang hoặc thử lại sau ít phút.
        </p>
        <p className="text-xs text-muted-foreground">
          v{attempt?.version ?? 1} · {attempt?.mode === "replan_after_reject" ? "lên lại sau khi từ chối" : "kế hoạch"}
        </p>
      </CardContent>
    </Card>
  );
}

/** Lên kế hoạch thất bại khi dự án đã ở bước duyệt kế hoạch. */
export function FailedPlanPanel({
  attempt,
  busy,
  onRetry,
}: {
  attempt: PlanAttempt;
  busy: string;
  onRetry: (feedback: string) => Promise<boolean>;
}) {
  return <PlanningPanel attempt={attempt} busy={busy} onRetry={onRetry} />;
}

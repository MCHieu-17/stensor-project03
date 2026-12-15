"use client";

import { RotateCcw } from "lucide-react";
import { useState } from "react";
import { Notice } from "@/components/app/Notice";
import { StageStrip } from "@/components/app/StageStrip";
import { Button } from "@/components/ui/button";
import { Disclosure } from "@/components/ui/disclosure";
import { Field } from "@/components/ui/field";
import { Textarea } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import type { ResearchMeta } from "@contracts/types";
import type { PlanAttempt } from "@/lib/types";

/** Đang viết phương án, hoặc viết thất bại (kèm ô góp ý và nút Thử lại). */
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
      <div className="grid max-w-180 gap-4">
        <Notice tone="danger" title="Không viết được phương án">
          Hệ thống chưa thể hoàn tất bước này. Bạn có thể thử lại, kèm góp ý nếu muốn.
          <Disclosure title="Chi tiết lỗi" className="mt-1">
            <pre className="whitespace-pre-wrap break-words text-meta">{attempt.error ?? "Không rõ nguyên nhân."}</pre>
          </Disclosure>
        </Notice>
        <Field label="Góp ý cho lần thử tiếp theo (không bắt buộc)">
          {(p) => (
            <Textarea
              {...p}
              value={feedback}
              onChange={(event) => setFeedback(event.target.value)}
              placeholder="Ví dụ: bám sát ví dụ đời thường hơn, đừng dùng từ chuyên môn…"
            />
          )}
        </Field>
        <div>
          <Button variant="primary" loading={Boolean(busy)} onClick={() => void onRetry(feedback)}>
            <RotateCcw aria-hidden />
            Thử lại
          </Button>
        </div>
      </div>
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
    <div className="flex items-start gap-3">
      <Spinner className="mt-0.5 size-4 text-info" />
      <StageStrip tone="system" title={`${label}…`}>
        Bạn chưa cần làm gì. Trang tự cập nhật; nếu đứng yên quá lâu, hãy tải lại trang.
      </StageStrip>
    </div>
  );
}

/** Viết phương án thất bại khi dự án đã ở bước chọn phương án. */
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

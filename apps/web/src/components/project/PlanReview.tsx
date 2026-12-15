"use client";

import { Loader2, MessageSquareText } from "lucide-react";
import { useState } from "react";
import { Notice } from "@/components/app/Notice";
import { ResearchPanel } from "@/components/ResearchPanel";
import { Button } from "@/components/ui/button";
import type { ResearchRecord } from "@contracts/types";
import type { PlanAttempt } from "@/lib/types";
import { cn } from "@/lib/utils";
import { FeedbackDialog } from "./FeedbackDialog";
import { PlanCard } from "./PlanCard";

/** Bước "Duyệt kế hoạch": một kế hoạch (tạo video hoặc gửi góp ý); dự án cũ có thể còn nhiều phương án để chọn. */
export function PlanReview({
  attempt,
  research,
  busy,
  onCopy,
  onSubmit,
}: {
  attempt: PlanAttempt;
  research: ResearchRecord | null;
  busy: string;
  onCopy: (text: string) => void;
  onSubmit: (selected: number[], feedback: string) => Promise<boolean>;
}) {
  const [selected, setSelected] = useState<number[]>([]);
  const [feedbackOpen, setFeedbackOpen] = useState(false);
  const total = attempt.variants.length;
  const single = total === 1;

  function toggle(index: number) {
    setSelected((current) =>
      current.includes(index) ? current.filter((item) => item !== index) : [...current, index].sort((a, b) => a - b),
    );
  }

  return (
    <div className="grid gap-5 [&>*]:min-w-0">
      <div>
        <h2 className="text-lg font-semibold">{single ? "Kế hoạch video" : `Hệ thống đề xuất ${total} hướng`}</h2>
        {single ? null : (
          <p className="mt-1 text-sm text-muted-foreground">
            Chọn một hoặc nhiều phương án để dựng video. Nếu không phương án nào ổn, hãy gửi góp ý để hệ thống viết lại.
          </p>
        )}
      </div>

      {attempt.error ? (
        <Notice tone="warn" title={single ? "Kế hoạch có cảnh báo" : "Một số phương án chưa đạt kiểm tra"}>
          {attempt.error}
        </Notice>
      ) : null}

      {research?.bundle ? (
        <ResearchPanel record={research} />
      ) : research?.decision.needsSearch ? (
        <Notice tone="info" title="Chưa tìm được thông tin mới">
          Kịch bản được viết từ kiến thức sẵn có.
        </Notice>
      ) : research ? (
        <Notice tone="info" title="Không cần dữ liệu mới">
          {research.decision.reason}
        </Notice>
      ) : null}

      <div className={cn("grid items-stretch gap-4 [&>*]:min-w-0", single ? "max-w-3xl" : "xl:grid-cols-3")}>
        {attempt.variants.map((variant, index) => (
          <PlanCard
            key={index}
            index={index}
            variant={variant}
            selected={selected.includes(index)}
            single={single}
            onToggle={() => toggle(index)}
            onCopy={onCopy}
          />
        ))}
      </div>

      {single ? (
        <div className="sticky bottom-4 z-20 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface px-4 py-3 shadow-lg">
          <div className="text-[13px] text-muted-foreground">
            Video được dựng theo luật định dạng hiện tại, có thể mất vài phút.
          </div>
          <div className="flex items-center gap-2">
            <Button onClick={() => setFeedbackOpen(true)} disabled={Boolean(busy)}>
              <MessageSquareText />
              Không ưng? Gửi góp ý
            </Button>
            <Button variant="primary" size="lg" disabled={Boolean(busy)} onClick={() => void onSubmit([0], "")}>
              {busy ? <Loader2 className="animate-spin" /> : null}
              Tạo video
            </Button>
          </div>
        </div>
      ) : (
      <div className="sticky bottom-4 z-20 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface px-4 py-3 shadow-lg">
        <div>
          <div className="font-semibold">
            Đã chọn {selected.length}/{total} phương án
          </div>
          <div className="text-[13px] text-muted-foreground">
            {selected.length
              ? "Video được dựng lần lượt, có thể mất vài phút mỗi video."
              : "Chọn ít nhất 1 phương án để tạo video."}
          </div>
        </div>
        <div className="flex items-center gap-2">
          {selected.length === 0 ? (
            <Button onClick={() => setFeedbackOpen(true)} disabled={Boolean(busy)}>
              <MessageSquareText />
              Không ưng? Gửi góp ý
            </Button>
          ) : (
            <>
              <Button variant="ghost" onClick={() => setSelected([])} disabled={Boolean(busy)}>
                Bỏ chọn
              </Button>
              <Button
                variant="primary"
                size="lg"
                disabled={Boolean(busy)}
                onClick={async () => {
                  if (await onSubmit(selected, "")) setSelected([]);
                }}
              >
                {busy ? <Loader2 className="animate-spin" /> : null}
                Tạo {selected.length} video
              </Button>
            </>
          )}
        </div>
      </div>
      )}

      <FeedbackDialog
        open={feedbackOpen}
        onOpenChange={setFeedbackOpen}
        single={single}
        busy={Boolean(busy)}
        onSubmit={(text) => onSubmit([], text)}
      />
    </div>
  );
}

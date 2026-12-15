"use client";

import { useState } from "react";
import { Notice } from "@/components/app/Notice";
import { Section } from "@/components/app/Section";
import { ResearchPanel } from "@/components/ResearchPanel";
import { Button } from "@/components/ui/button";
import type { ResearchRecord } from "@contracts/types";
import type { PlanAttempt } from "@/lib/types";
import { FeedbackDialog } from "./FeedbackDialog";
import { PlanCard } from "./PlanCard";

/** Bước "Chọn phương án": so sánh 3 phương án cạnh nhau, chọn một hoặc nhiều rồi tạo video (hoặc gửi góp ý). */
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
  const working = Boolean(busy);

  function toggle(index: number) {
    setSelected((current) =>
      current.includes(index) ? current.filter((item) => item !== index) : [...current, index].sort((a, b) => a - b),
    );
  }

  return (
    <Section title="Chọn phương án để tạo video">
      <div className="grid gap-5 [&>*]:min-w-0">
        {attempt.error ? (
          <Notice tone="warn" title="Một số phương án chưa đạt kiểm tra">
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

        <div className="grid gap-4 lg:grid-cols-3 lg:grid-rows-[repeat(5,auto)] lg:gap-x-5 lg:gap-y-0 [&>*]:min-w-0">
          {attempt.variants.map((variant, index) => (
            <PlanCard
              key={index}
              index={index}
              variant={variant}
              selected={selected.includes(index)}
              onToggle={() => toggle(index)}
              onCopy={onCopy}
            />
          ))}
        </div>

        <div className="sticky bottom-4 z-20 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface px-4 py-3 shadow-bar">
          <div role="status">
            <div className="font-medium tabular-nums">
              Đã chọn {selected.length}/{total} phương án
            </div>
            <div id="plan-bar-hint" className="text-meta text-muted-foreground">
              {selected.length
                ? "Video được tạo lần lượt, có thể mất vài phút mỗi video."
                : "Chọn ít nhất 1 phương án để tạo video."}
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {selected.length > 0 ? (
              <Button variant="ghost" onClick={() => setSelected([])} disabled={working}>
                Bỏ chọn
              </Button>
            ) : null}
            <Button onClick={() => setFeedbackOpen(true)} disabled={working}>
              Không ưng? Gửi góp ý
            </Button>
            <Button
              variant="primary"
              size="lg"
              loading={working}
              disabled={selected.length === 0}
              aria-describedby="plan-bar-hint"
              onClick={async () => {
                if (await onSubmit(selected, "")) setSelected([]);
              }}
            >
              {selected.length ? `Tạo ${selected.length} video` : "Tạo video"}
            </Button>
          </div>
        </div>

        <FeedbackDialog open={feedbackOpen} onOpenChange={setFeedbackOpen} busy={working} onSubmit={(text) => onSubmit([], text)} />
      </div>
    </Section>
  );
}

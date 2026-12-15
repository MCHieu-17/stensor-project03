"use client";

import { useId } from "react";
import { Checkbox } from "@/components/ui/checkbox";
import { Disclosure } from "@/components/ui/disclosure";
import type { PlanAttempt } from "@/lib/types";
import { cn } from "@/lib/utils";
import { CaptionTabs } from "./CaptionTabs";

/**
 * Một cột trong bảng so sánh phương án. Có đúng 5 hàng con trực tiếp (đầu, câu mở đầu, dàn ý, caption, lý do):
 * từ 1024px cha dùng subgrid nên các hàng của 3 cột thẳng nhau.
 */
export const PLAN_ROWS = 5;

export function PlanCard({
  variant,
  index,
  selected,
  onToggle,
  onCopy,
}: {
  variant: PlanAttempt["variants"][number];
  index: number;
  selected: boolean;
  onToggle: () => void;
  onCopy: (text: string) => void;
}) {
  const id = useId();
  return (
    <article
      aria-labelledby={`${id}-title`}
      className={cn(
        "grid gap-y-4 rounded-lg border p-4 transition-colors duration-[var(--duration-fast)] lg:row-span-5 lg:grid-rows-subgrid [&>*]:min-w-0",
        selected ? "border-primary bg-primary-soft/40 outline outline-1 outline-primary" : "border-border bg-surface",
      )}
    >
      <header className="grid content-start gap-3">
        <div className="flex items-center justify-between gap-3">
          <label htmlFor={`${id}-check`} className="flex cursor-pointer items-center gap-2 text-ui font-medium whitespace-nowrap">
            <Checkbox id={`${id}-check`} checked={selected} onCheckedChange={onToggle} />
            {selected ? "Đã chọn" : "Chọn"}
            <span className="sr-only"> phương án {index + 1}</span>
          </label>
          <span className="whitespace-nowrap text-meta tabular-nums text-muted-foreground">~{variant.estDurationSec} giây</span>
        </div>
        <div>
          <p className="text-meta text-muted-foreground">Phương án {index + 1}</p>
          <h3 id={`${id}-title`} className="mt-0.5 text-subheading font-semibold">
            {variant.title}
          </h3>
        </div>
      </header>

      <blockquote className="self-start text-content font-medium">“{variant.hook}”</blockquote>

      <div className="self-start">
        <Disclosure title={`Dàn ý (${variant.outline.length} chương)`}>
          <ol className="grid gap-3">
            {variant.outline.map((chapter, chapterIndex) => (
              <li key={chapterIndex} className="text-meta">
                <div className="font-medium text-primary">
                  {chapterIndex + 1}. {chapter.label}
                </div>
                <div className="text-foreground">{chapter.narration}</div>
                {chapter.source ? <div className="mt-0.5 text-muted-foreground">Nguồn: {chapter.source}</div> : null}
              </li>
            ))}
          </ol>
        </Disclosure>
      </div>

      {variant.captions?.length ? (
        <div className="self-start">
          <CaptionTabs captions={variant.captions ?? []} onCopy={onCopy} clamp />
        </div>
      ) : (
        <p className="self-start text-meta text-muted-foreground">Caption cho từng nền tảng được viết sau khi bạn chọn phương án này.</p>
      )}

      <p className="self-start border-t border-border pt-3 text-meta text-muted-foreground">
        <span className="font-medium text-foreground">Vì sao hiệu quả: </span>
        {variant.whyItWorks}
        <span className="mt-1 block">Kiểu mở đầu: {variant.angle}</span>
      </p>
    </article>
  );
}

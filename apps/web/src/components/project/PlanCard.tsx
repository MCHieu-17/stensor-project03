"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { PlanAttempt } from "@/lib/types";
import { cn } from "@/lib/utils";
import { hashtagText } from "./useProject";

export function PlanCard({
  variant,
  index,
  selected,
  single,
  onToggle,
  onCopy,
}: {
  variant: PlanAttempt["variants"][number];
  index: number;
  selected: boolean;
  /** Một kế hoạch duy nhất: không có nút chọn, hành động nằm ở thanh bên dưới. */
  single?: boolean;
  onToggle: () => void;
  onCopy: (text: string) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const tags = hashtagText(variant.hashtags);
  const words = variant.caption.trim().split(/\s+/).filter(Boolean).length;

  return (
    <Card className={cn("flex flex-col transition-shadow", selected && !single && "border-primary ring-2 ring-primary/30")}>
      <div className="flex flex-1 flex-col gap-3 p-5">
        <div>
          <div className="text-[13px] font-semibold text-muted-foreground">
            {single ? "Kế hoạch video" : `Phương án ${index + 1}`}
          </div>
          <div className="mt-1.5 flex flex-wrap items-center gap-2">
            <Badge>~{variant.estDurationSec} giây</Badge>
          </div>
        </div>

        <h3 className="text-lg font-semibold leading-snug tracking-tight">{variant.title}</h3>

        <blockquote className="border-l-[3px] border-primary bg-primary-soft/60 px-3 py-2 text-[15px] font-semibold">
          “{variant.hook}”
        </blockquote>

        <div>
          <p className={cn("whitespace-pre-wrap text-[15px] leading-relaxed", !expanded && "line-clamp-4")}>
            {variant.caption}
          </p>
          {variant.caption.length > 200 ? (
            <Button variant="link" size="sm" className="mt-1 h-auto text-[13px]" onClick={() => setExpanded((v) => !v)}>
              {expanded ? "Thu gọn" : "Xem thêm"}
            </Button>
          ) : null}
        </div>

        <div className="flex flex-wrap gap-x-2 gap-y-0.5 text-[13px] font-semibold text-info">
          {tags.map((tag) => (
            <span key={tag}>{tag}</span>
          ))}
        </div>

        <details className="group rounded-md border border-border">
          <summary className="flex cursor-pointer list-none items-center justify-between px-3 py-2 text-[13px] font-semibold text-muted-foreground hover:text-foreground">
            <span>Xem dàn ý ({variant.outline.length} chương)</span>
            <span className="transition-transform group-open:rotate-180" aria-hidden>
              ▾
            </span>
          </summary>
          <ol className="grid gap-3 border-t border-border px-3 py-3">
            {variant.outline.map((chapter, chapterIndex) => (
              <li key={chapterIndex} className="text-[13px] leading-relaxed">
                <div className="font-semibold text-primary">
                  {chapterIndex + 1}. {chapter.label}
                </div>
                <div>{chapter.narration}</div>
                {chapter.source ? <div className="mt-0.5 text-xs text-muted-foreground">Nguồn: {chapter.source}</div> : null}
              </li>
            ))}
          </ol>
        </details>

        <p className="mt-auto border-t border-dashed border-border pt-3 text-[13px] text-muted-foreground">
          <span className="font-semibold text-foreground">Vì sao hiệu quả: </span>
          {variant.whyItWorks}
          <span className="mt-1 block text-xs">
            {words} từ mô tả · {variant.angle}
          </span>
        </p>
      </div>

      <div className="flex items-center gap-2 border-t border-border p-3">
        {single ? (
          <span className="flex-1 text-[13px] text-muted-foreground">Mô tả và hashtag đi kèm video.</span>
        ) : (
          <Button
            variant={selected ? "primary" : "secondary"}
            className="flex-1"
            aria-pressed={selected}
            onClick={onToggle}
          >
            {selected ? <Check /> : <span className="size-4 rounded-sm border border-current opacity-60" />}
            {selected ? "Đã chọn" : "Chọn phương án này"}
          </Button>
        )}
        <Button
          variant="ghost"
          size="icon"
          aria-label="Copy mô tả"
          title="Copy mô tả"
          onClick={() => onCopy(`${variant.caption}\n\n${tags.join(" ")}`)}
        >
          <Copy />
        </Button>
      </div>
    </Card>
  );
}

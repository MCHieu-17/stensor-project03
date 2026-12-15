"use client";

import { Check } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { PlanAttempt } from "@/lib/types";
import { cn } from "@/lib/utils";
import { CaptionTabs } from "./CaptionTabs";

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
  return (
    <Card className={cn("flex flex-col transition-shadow", selected && "border-primary ring-2 ring-primary/30")}>
      <div className="flex flex-1 flex-col gap-3 p-5">
        <div>
          <div className="text-[13px] font-semibold text-muted-foreground">
            Phương án {index + 1}
          </div>
          <div className="mt-1.5 flex flex-wrap items-center gap-2">
            <Badge>~{variant.estDurationSec} giây</Badge>
          </div>
        </div>

        <h3 className="text-lg font-semibold leading-snug tracking-tight">{variant.title}</h3>

        <blockquote className="border-l-[3px] border-primary bg-primary-soft/60 px-3 py-2 text-[15px] font-semibold">
          “{variant.hook}”
        </blockquote>

        <CaptionTabs captions={variant.captions} onCopy={onCopy} clamp />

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
          <span className="mt-1 block text-xs">{variant.angle}</span>
        </p>
      </div>

      <div className="border-t border-border p-3">
        <Button
          variant={selected ? "primary" : "secondary"}
          className="w-full"
          aria-pressed={selected}
          onClick={onToggle}
        >
          {selected ? <Check /> : <span className="size-4 rounded-sm border border-current opacity-60" />}
          {selected ? "Đã chọn" : "Chọn phương án này"}
        </Button>
      </div>
    </Card>
  );
}

import { Check } from "lucide-react";
import { STAGE_LABEL, STAGE_ORDER } from "@/lib/labels";
import type { ProjectStage } from "@/lib/types";
import { cn } from "@/lib/utils";

/** 5 bước của một dự án. Màn hình hẹp chỉ hiện tên bước đang làm. */
export function StageStepper({ stage }: { stage: ProjectStage }) {
  const current = STAGE_ORDER.indexOf(stage);
  return (
    <ol aria-label="Tiến trình dự án" className="flex items-center gap-2">
      {STAGE_ORDER.map((key, index) => {
        const done = index < current || stage === "done";
        const active = index === current && stage !== "done";
        return (
          <li
            key={key}
            aria-current={active ? "step" : undefined}
            className={cn("flex items-center gap-2", index < STAGE_ORDER.length - 1 && "flex-1 xl:flex-none")}
          >
            <span
              className={cn(
                "flex size-6 shrink-0 items-center justify-center rounded-full border text-xs font-semibold",
                done && "border-primary bg-primary text-primary-foreground",
                active && "border-primary bg-primary-soft text-primary",
                !done && !active && "border-input bg-surface text-muted-foreground",
              )}
            >
              {done ? <Check className="size-3.5" strokeWidth={3} /> : index + 1}
            </span>
            <span
              className={cn(
                "text-[13px] font-semibold whitespace-nowrap",
                active ? "text-foreground" : "hidden text-muted-foreground xl:inline",
              )}
            >
              {STAGE_LABEL[key]}
            </span>
            {index < STAGE_ORDER.length - 1 ? (
              <span className={cn("h-px flex-1 xl:w-6 xl:flex-none", done ? "bg-primary" : "bg-border")} />
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}

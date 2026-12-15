import { Check } from "lucide-react";
import { STAGE_LABEL, STAGE_ORDER } from "@/lib/labels";
import type { ProjectStage } from "@/lib/types";
import { cn } from "@/lib/utils";

/** 5 bước của một dự án. Từ 768px hiện đủ tên các bước; màn hẹp chỉ hiện "Bước n/5: tên bước". */
export function StageStepper({ stage }: { stage: ProjectStage }) {
  const current = STAGE_ORDER.indexOf(stage);
  const finished = stage === "done";
  return (
    <>
      <p className="text-ui font-medium lg:hidden">
        {finished ? `Đã xong cả ${STAGE_ORDER.length} bước` : `Bước ${current + 1}/${STAGE_ORDER.length}: ${STAGE_LABEL[stage]}`}
      </p>
      <ol aria-label="Tiến trình dự án" className="hidden flex-wrap items-center gap-x-2 gap-y-2 lg:flex">
        {STAGE_ORDER.map((key, index) => {
          const done = index < current || finished;
          const active = index === current && !finished;
          return (
            <li key={key} aria-current={active ? "step" : undefined} className="flex items-center gap-2">
              <span
                className={cn(
                  "flex size-6 shrink-0 items-center justify-center rounded-full border text-meta font-medium tabular-nums",
                  done && "border-primary bg-primary text-primary-foreground",
                  active && "border-primary bg-primary-soft text-primary",
                  !done && !active && "border-input bg-surface text-muted-foreground",
                )}
              >
                {done ? <Check className="size-3.5" strokeWidth={3} aria-hidden /> : index + 1}
                <span className="sr-only">{done ? " đã xong" : active ? " đang làm" : " chưa tới"}</span>
              </span>
              <span className={cn("whitespace-nowrap text-meta font-medium", active ? "text-foreground" : "text-muted-foreground")}>
                {STAGE_LABEL[key]}
              </span>
              {index < STAGE_ORDER.length - 1 ? <span className={cn("h-px w-4", done ? "bg-primary" : "bg-border")} aria-hidden /> : null}
            </li>
          );
        })}
      </ol>
    </>
  );
}

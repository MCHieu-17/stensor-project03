import { CheckCircle2, Hourglass, MousePointerClick } from "lucide-react";
import type { ReactNode } from "react";
import { needsUser } from "@/components/app/StatusPill";
import type { ProjectStage } from "@/lib/types";
import { cn } from "@/lib/utils";

/** Hộp "Việc của bạn": nói rõ bây giờ bạn cần làm gì (hoặc không cần làm gì). */
export function NextAction({ stage, children }: { stage: ProjectStage; children: ReactNode }) {
  const mine = needsUser(stage);
  const Icon = mine ? MousePointerClick : stage === "done" ? CheckCircle2 : Hourglass;
  return (
    <div
      className={cn(
        "flex items-start gap-3 rounded-lg border px-4 py-3 text-sm",
        mine ? "border-primary/30 bg-primary-soft" : "border-border bg-surface",
      )}
    >
      <Icon className={cn("mt-0.5 size-4 shrink-0", mine || stage === "done" ? "text-primary" : "text-muted-foreground")} />
      <div>
        <div className="font-semibold">{mine ? "Việc của bạn" : stage === "done" ? "Hoàn tất" : "Đang chờ hệ thống"}</div>
        <div className="text-muted-foreground">{children}</div>
      </div>
    </div>
  );
}

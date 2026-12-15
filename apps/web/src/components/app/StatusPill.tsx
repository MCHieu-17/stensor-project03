import { Badge } from "@/components/ui/badge";
import { POST_STATUS_LABEL, STAGE_LABEL } from "@/lib/labels";
import type { PostStatus, ProjectStage } from "@/lib/types";
import { cn } from "@/lib/utils";

type Tone = "neutral" | "info" | "warn" | "success" | "danger";

const STAGE_TONE: Record<ProjectStage, Tone> = {
  planning: "info",
  plan_review: "warn",
  producing: "info",
  final_review: "warn",
  done: "success",
};

const POST_TONE: Record<PostStatus, Tone> = {
  queued: "neutral",
  writing_spec: "info",
  synthesizing: "info",
  rendering: "info",
  ready: "warn",
  approved: "success",
  rejected: "danger",
  failed: "danger",
};

/** Nhãn trạng thái: luôn có chữ; chỉ trạng thái "đang chạy" có chấm nhấp nháy. */
function StatusLabel({ tone, label, running }: { tone: Tone; label: string; running?: boolean }) {
  return (
    <Badge tone={tone}>
      {running ? <span className={cn("size-1.5 rounded-full bg-info animate-pulse")} aria-hidden /> : null}
      {label}
    </Badge>
  );
}

/** Giai đoạn dự án. Hai giai đoạn "chờ bạn" dùng màu vàng để dễ thấy. */
export function StagePill({ stage }: { stage: ProjectStage }) {
  return <StatusLabel tone={STAGE_TONE[stage]} label={STAGE_LABEL[stage]} running={stage === "planning" || stage === "producing"} />;
}

export function PostStatusPill({ status }: { status: PostStatus }) {
  const running = status === "writing_spec" || status === "synthesizing" || status === "rendering";
  return <StatusLabel tone={POST_TONE[status]} label={POST_STATUS_LABEL[status]} running={running} />;
}

/** Dự án đang đợi người dùng làm gì đó? */
export function needsUser(stage: ProjectStage): boolean {
  return stage === "plan_review" || stage === "final_review";
}

import { Badge } from "@/components/ui/badge";
import { POST_STATUS_LABEL } from "@/lib/labels";
import { STAGE_LABEL } from "@/lib/labels";
import type { PostStatus, ProjectStage } from "@/lib/types";
import { cn } from "@/lib/utils";

type Tone = "neutral" | "primary" | "info" | "warn" | "danger";

const STAGE_TONE: Record<ProjectStage, Tone> = {
  planning: "info",
  plan_review: "warn",
  producing: "info",
  final_review: "warn",
  done: "primary",
};

const POST_TONE: Record<PostStatus, Tone> = {
  queued: "neutral",
  writing_spec: "info",
  synthesizing: "info",
  rendering: "info",
  ready: "warn",
  approved: "primary",
  rejected: "danger",
  failed: "danger",
};

const DOT: Record<Tone, string> = {
  neutral: "bg-muted-foreground",
  primary: "bg-primary",
  info: "bg-info",
  warn: "bg-warn",
  danger: "bg-destructive",
};

function Pill({ tone, label, pulse }: { tone: Tone; label: string; pulse?: boolean }) {
  return (
    <Badge tone={tone}>
      <span className={cn("size-1.5 rounded-full", DOT[tone], pulse && "animate-pulse")} />
      {label}
    </Badge>
  );
}

/** Giai đoạn dự án. Hai giai đoạn "chờ bạn" dùng màu hổ phách để dễ thấy. */
export function StagePill({ stage }: { stage: ProjectStage }) {
  return <Pill tone={STAGE_TONE[stage]} label={STAGE_LABEL[stage]} pulse={stage === "planning" || stage === "producing"} />;
}

export function PostStatusPill({ status }: { status: PostStatus }) {
  const running = status === "writing_spec" || status === "synthesizing" || status === "rendering";
  return <Pill tone={POST_TONE[status]} label={POST_STATUS_LABEL[status]} pulse={running} />;
}

/** Dự án đang đợi người dùng làm gì đó? */
export function needsUser(stage: ProjectStage): boolean {
  return stage === "plan_review" || stage === "final_review";
}

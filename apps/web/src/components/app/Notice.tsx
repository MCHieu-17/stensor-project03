import { AlertCircle, CheckCircle2, Info, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

const TONES = {
  danger: { box: "border-destructive/25 bg-destructive-soft", icon: "text-destructive", Icon: AlertCircle },
  warn: { box: "border-warn/25 bg-warn-soft", icon: "text-warn", Icon: TriangleAlert },
  info: { box: "border-info/25 bg-info-soft", icon: "text-info", Icon: Info },
  success: { box: "border-primary/25 bg-primary-soft", icon: "text-primary", Icon: CheckCircle2 },
} as const;

/** Thông báo trong trang (lỗi, cảnh báo, thông tin, thành công). */
export function Notice({
  tone = "info",
  title,
  children,
  action,
  className,
}: {
  tone?: keyof typeof TONES;
  title?: string;
  children?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  const { box, icon, Icon } = TONES[tone];
  return (
    <div
      role={tone === "danger" ? "alert" : undefined}
      className={cn("flex items-start gap-3 rounded-lg border px-4 py-3 text-sm", box, className)}
    >
      <Icon className={cn("mt-0.5 size-4 shrink-0", icon)} />
      <div className="min-w-0 flex-1">
        {title ? <div className="font-semibold">{title}</div> : null}
        {children ? <div className="whitespace-pre-wrap break-words">{children}</div> : null}
      </div>
      {action}
    </div>
  );
}

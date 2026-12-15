import type { ReactNode } from "react";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

const ICON_TONE = {
  primary: "bg-primary text-primary-foreground",
  warn: "bg-warn-soft text-warn ring-1 ring-warn/20",
  neutral: "border border-border bg-surface text-muted-foreground",
} as const;

/**
 * Một phần của trang: tiêu đề (h2) + mô tả ngắn + nội dung.
 * - `panel`: nội dung nằm trong một ô trắng có viền, để tách khỏi phần khác;
 * - `flush`: ô không có lề trong (dùng cho danh sách có đường kẻ chạy hết chiều ngang).
 */
export function Section({
  title,
  description,
  actions,
  icon,
  iconTone = "primary",
  panel = false,
  flush = false,
  className,
  children,
}: {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  icon?: ReactNode;
  /** Màu ô icon: primary = hành động chính, warn = cần bạn xử lý, neutral = danh sách/thông tin. */
  iconTone?: "primary" | "warn" | "neutral";
  panel?: boolean;
  flush?: boolean;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section className={cn("grid gap-3", className)}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2.5">
          {icon ? (
            <span className={cn("flex size-8 shrink-0 items-center justify-center rounded-md [&_svg]:size-4", ICON_TONE[iconTone])} aria-hidden>
              {icon}
            </span>
          ) : null}
          <div className="min-w-0">
            <h2 className="text-heading font-semibold">{title}</h2>
            {description ? <p className="text-ui text-muted-foreground">{description}</p> : null}
          </div>
        </div>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
      {panel ? <Card className={flush ? "overflow-hidden" : "p-5"}>{children}</Card> : children}
    </section>
  );
}

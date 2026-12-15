import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

const TONES = {
  mine: "border-warn",
  system: "border-info",
  done: "border-success",
} as const;

/**
 * Một dải trạng thái duy nhất cho mỗi giai đoạn: việc bạn cần làm (mine), việc hệ thống đang làm (system) hoặc đã xong (done).
 * Là vùng `status` nên trình đọc màn hình đọc lại khi nội dung đổi.
 */
export function StageStrip({ tone, title, children }: { tone: keyof typeof TONES; title: string; children?: ReactNode }) {
  return (
    <div role="status" className={cn("border-l-2 pl-3 text-ui", TONES[tone])}>
      <span className="font-medium">{title}{children ? "." : ""}</span>
      {children ? <span className="text-muted-foreground"> {children}</span> : null}
    </div>
  );
}

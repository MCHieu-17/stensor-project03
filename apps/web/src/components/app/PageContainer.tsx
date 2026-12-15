import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/**
 * Hai độ rộng trang, đều căn giữa trong vùng bên phải thanh bên (màn hình rộng không để trống một bên):
 * - work: không gian làm việc (trang chủ, dự án, Mẫu & luật), tối đa 1200px;
 * - read: trang đọc/điền form (giọng đọc), tối đa 880px.
 */
export function PageContainer({ size = "work", children, className }: { size?: "work" | "read"; children: ReactNode; className?: string }) {
  return <div className={cn("mx-auto w-full", size === "work" ? "max-w-300" : "max-w-220", className)}>{children}</div>;
}

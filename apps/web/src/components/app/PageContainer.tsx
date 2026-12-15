import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/**
 * Hai độ rộng trang, đều căn trái cạnh thanh bên:
 * - work: không gian làm việc (dự án, Mẫu & luật), tối đa 1200px;
 * - read: trang đọc/điền form (danh sách, giọng đọc), tối đa 720px.
 */
export function PageContainer({ size = "work", children, className }: { size?: "work" | "read"; children: ReactNode; className?: string }) {
  return <div className={cn("w-full", size === "work" ? "max-w-300" : "max-w-180", className)}>{children}</div>;
}

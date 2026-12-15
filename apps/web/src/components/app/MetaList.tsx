import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** Thông tin phụ dạng "nhãn giá trị" (thay chuỗi "A · B · C"). Chỉ để xem; muốn bấm được thì dùng nút thật. */
export function MetaList({ items, className }: { items: Array<{ label: string; value: ReactNode }>; className?: string }) {
  return (
    <dl className={cn("flex flex-wrap items-center gap-x-5 gap-y-1 text-meta", className)}>
      {items.map((item) => (
        <div key={item.label} className="flex items-baseline gap-1.5">
          <dt className="text-muted-foreground">{item.label}</dt>
          <dd className="font-medium text-foreground">{item.value}</dd>
        </div>
      ))}
    </dl>
  );
}

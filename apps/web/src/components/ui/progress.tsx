import { Progress as P } from "radix-ui";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

/** Thanh tiến độ. `label` bắt buộc để trình đọc màn hình biết đang đo việc gì. */
export function Progress({
  className,
  value,
  label,
  ...props
}: ComponentProps<typeof P.Root> & { label: string }) {
  return (
    <P.Root
      aria-label={label}
      className={cn("h-1.5 w-full overflow-hidden rounded-full bg-muted", className)}
      value={value}
      {...props}
    >
      <P.Indicator
        className="h-full rounded-full bg-info transition-[width] duration-500"
        style={{ width: `${value ?? 0}%` }}
      />
    </P.Root>
  );
}

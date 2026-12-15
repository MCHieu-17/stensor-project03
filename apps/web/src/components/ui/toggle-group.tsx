import { ToggleGroup as T } from "radix-ui";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

export const ToggleGroup = T.Root;

/** Nhóm nút chọn một: cái đang chọn tô nền màu nhấn nhạt. */
export function ToggleGroupItem({ className, ...props }: ComponentProps<typeof T.Item>) {
  return (
    <T.Item
      className={cn(
        "inline-flex h-8 items-center rounded-md border border-input bg-surface px-3 text-[13px] font-semibold text-muted-foreground transition-colors hover:bg-muted data-[state=on]:border-primary data-[state=on]:bg-primary-soft data-[state=on]:text-primary disabled:opacity-50",
        className,
      )}
      {...props}
    />
  );
}

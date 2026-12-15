import { ToggleGroup as T } from "radix-ui";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

/** Thanh phân đoạn: các lựa chọn nằm chung một khay, cái đang chọn nổi lên thành ô trắng. Cao 36px như nút và ô nhập. */
export function ToggleGroup({ className, ...props }: ComponentProps<typeof T.Root>) {
  return (
    <T.Root
      className={cn("inline-flex max-w-full items-center gap-0.5 rounded-md bg-muted p-0.5 pointer-coarse:p-1", className)}
      {...props}
    />
  );
}

export function ToggleGroupItem({ className, ...props }: ComponentProps<typeof T.Item>) {
  return (
    <T.Item
      className={cn(
        "inline-flex h-8 items-center whitespace-nowrap rounded-[5px] px-3 text-meta font-medium text-muted-foreground transition-colors hover:text-foreground pointer-coarse:h-9 data-[state=on]:bg-surface data-[state=on]:font-semibold data-[state=on]:text-primary data-[state=on]:shadow-card disabled:opacity-50",
        className,
      )}
      {...props}
    />
  );
}

import { Progress as P } from "radix-ui";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

export function Progress({ className, value, ...props }: ComponentProps<typeof P.Root>) {
  return (
    <P.Root className={cn("h-1.5 w-full overflow-hidden rounded-full bg-muted", className)} value={value} {...props}>
      <P.Indicator
        className="h-full rounded-full bg-info transition-[width] duration-500"
        style={{ width: `${value ?? 0}%` }}
      />
    </P.Root>
  );
}

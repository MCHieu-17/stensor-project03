"use client";

import { ChevronDown } from "lucide-react";
import { Collapsible } from "radix-ui";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** Khối mở/đóng dùng chung (thay các <details> tự viết): nút có `aria-expanded`, không giống ô chọn. */
export function Disclosure({
  title,
  meta,
  defaultOpen,
  className,
  children,
}: {
  title: ReactNode;
  meta?: ReactNode;
  defaultOpen?: boolean;
  className?: string;
  children: ReactNode;
}) {
  return (
    <Collapsible.Root defaultOpen={defaultOpen} className={cn("group/disc", className)}>
      <Collapsible.Trigger className="group flex w-full items-center gap-1.5 rounded-sm py-1.5 text-left text-ui font-medium text-foreground hover:text-primary">
        <ChevronDown className="size-4 shrink-0 text-muted-foreground transition-transform duration-[var(--duration-fast)] group-data-[state=open]:rotate-180" aria-hidden />
        <span className="min-w-0">{title}</span>
        {meta ? <span className="ml-auto shrink-0 text-meta font-normal text-muted-foreground">{meta}</span> : null}
      </Collapsible.Trigger>
      <Collapsible.Content className="pt-2 data-[state=open]:animate-in data-[state=open]:fade-in-0 data-[state=closed]:animate-out data-[state=closed]:fade-out-0">
        {children}
      </Collapsible.Content>
    </Collapsible.Root>
  );
}

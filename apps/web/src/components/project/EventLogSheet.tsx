"use client";

import { ScrollText } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import type { ProjectEvent } from "@/lib/types";
import { friendlyText } from "./useProject";

export function EventLogSheet({ events }: { events: ProjectEvent[] }) {
  return (
    <Sheet>
      <SheetTrigger asChild>
        <Button size="sm">
          <ScrollText aria-hidden />
          Nhật ký ({events.length})
        </Button>
      </SheetTrigger>
      <SheetContent className="max-w-md">
        <SheetHeader>
          <SheetTitle>Nhật ký hoạt động</SheetTitle>
          <SheetDescription>Mới nhất ở trên cùng.</SheetDescription>
        </SheetHeader>
        <ul className="grid flex-1 content-start gap-3 overflow-y-auto pr-1">
          {[...events].reverse().map((event, index) => (
            <li key={index} className="grid gap-0.5 border-b border-border pb-3 text-ui last:border-0">
              <time className="text-meta text-muted-foreground">{new Date(event.at).toLocaleString("vi-VN")}</time>
              <span>{friendlyText(event.message)}</span>
            </li>
          ))}
          {events.length === 0 ? <li className="text-ui text-muted-foreground">Chưa có hoạt động nào.</li> : null}
        </ul>
      </SheetContent>
    </Sheet>
  );
}

"use client";

import { Mic } from "lucide-react";
import { useState } from "react";
import type { VoiceSnapshot } from "@contracts/types";
import { VoiceList } from "@/components/voices/VoiceList";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";

/** Nút mở ngăn kéo để nghe thử và đổi giọng ngay trong trang dự án. */
export function VoiceSheet({ voice, onChanged }: { voice: VoiceSnapshot; onChanged: (tts: VoiceSnapshot) => void }) {
  const [open, setOpen] = useState(false);
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <Button size="sm">
          <Mic aria-hidden />
          Đổi giọng
        </Button>
      </SheetTrigger>
      <SheetContent className="max-w-lg overflow-y-auto">
        <SheetHeader>
          <SheetTitle>Đổi giọng đọc</SheetTitle>
          <SheetDescription>Nghe thử rồi chọn. Giọng mới áp dụng cho video tạo từ bây giờ.</SheetDescription>
        </SheetHeader>
        <VoiceList compact onChanged={onChanged} />
      </SheetContent>
    </Sheet>
  );
}

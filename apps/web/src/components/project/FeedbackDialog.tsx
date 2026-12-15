"use client";

import { Loader2 } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/input";

/** Hộp nhập góp ý khi không ưng kế hoạch: hệ thống sẽ lên kế hoạch lại. */
export function FeedbackDialog({
  open,
  onOpenChange,
  busy,
  single = false,
  onSubmit,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  busy: boolean;
  single?: boolean;
  onSubmit: (feedback: string) => Promise<boolean>;
}) {
  const [text, setText] = useState("");
  const ok = text.trim().length >= 10;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Gửi góp ý để lên kế hoạch lại</DialogTitle>
          <DialogDescription>
            {single
              ? "Cho hệ thống biết kế hoạch này chưa ổn ở đâu và bạn muốn hướng nào. Hệ thống sẽ viết lại kế hoạch."
              : "Cho hệ thống biết các phương án này chưa ổn ở đâu và bạn muốn hướng nào. Hệ thống sẽ viết lại."}
          </DialogDescription>
        </DialogHeader>
        <Textarea
          autoFocus
          rows={5}
          placeholder="Ví dụ: bám sát ví dụ đời thường hơn, đừng dùng từ chuyên môn…"
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <p className="-mt-2 text-xs text-muted-foreground">Tối thiểu 10 ký tự ({text.trim().length}/10).</p>
        <DialogFooter>
          <DialogClose asChild>
            <Button>Huỷ</Button>
          </DialogClose>
          <Button
            variant="primary"
            disabled={!ok || busy}
            onClick={async () => {
              if (await onSubmit(text.trim())) {
                setText("");
                onOpenChange(false);
              }
            }}
          >
            {busy ? <Loader2 className="animate-spin" /> : null}
            Gửi & lên kế hoạch lại
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

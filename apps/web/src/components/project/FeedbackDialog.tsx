"use client";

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
import { Field } from "@/components/ui/field";
import { Textarea } from "@/components/ui/input";

/** Hộp nhập góp ý khi không chọn phương án nào: hệ thống sẽ lên kế hoạch lại. */
export function FeedbackDialog({
  open,
  onOpenChange,
  busy,
  onSubmit,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  busy: boolean;
  onSubmit: (feedback: string) => Promise<boolean>;
}) {
  const [text, setText] = useState("");
  const ok = text.trim().length >= 10;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Gửi góp ý để viết lại phương án</DialogTitle>
          <DialogDescription>
            Cho hệ thống biết 3 phương án này chưa ổn ở đâu và bạn muốn đổi gì. Hệ thống sẽ viết 3 phương án mới.
          </DialogDescription>
        </DialogHeader>
        <Field label="Góp ý của bạn" counter={`${text.trim().length}/10 ký tự tối thiểu`}>
          {(p) => (
            <Textarea
              {...p}
              autoFocus
              rows={5}
              placeholder="Ví dụ: bám sát ví dụ đời thường hơn, đừng dùng từ chuyên môn…"
              value={text}
              onChange={(event) => setText(event.target.value)}
            />
          )}
        </Field>
        <DialogFooter>
          <DialogClose asChild>
            <Button>Đóng</Button>
          </DialogClose>
          <Button
            variant="primary"
            loading={busy}
            disabled={!ok}
            onClick={async () => {
              if (await onSubmit(text.trim())) {
                setText("");
                onOpenChange(false);
              }
            }}
          >
            Gửi & viết lại
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

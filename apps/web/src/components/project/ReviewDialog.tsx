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
import { cn } from "@/lib/utils";

type Mode = "quick_fix" | "replan";

const MODES: Array<{ value: Mode; title: string; hint: string }> = [
  { value: "quick_fix", title: "Sửa nhanh", hint: "Giữ nguyên lời thoại, chỉ đổi hình ảnh." },
  { value: "replan", title: "Lên kế hoạch lại", hint: "Hệ thống viết 3 phương án mới." },
];

/** "Yêu cầu sửa": chọn cách sửa + nhập góp ý (tối thiểu 10 ký tự). */
export function ReviewDialog({
  open,
  onOpenChange,
  busy,
  onSubmit,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  busy: boolean;
  onSubmit: (mode: Mode, feedback: string) => Promise<boolean>;
}) {
  const [mode, setMode] = useState<Mode>("quick_fix");
  const [text, setText] = useState("");
  const ok = text.trim().length >= 10;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Yêu cầu sửa video</DialogTitle>
          <DialogDescription>Chọn cách sửa và cho hệ thống biết bạn muốn đổi gì.</DialogDescription>
        </DialogHeader>

        <fieldset className="grid gap-2 sm:grid-cols-2">
          <legend className="sr-only">Cách sửa</legend>
          {MODES.map((item) => (
            <label
              key={item.value}
              className={cn(
                "flex cursor-pointer gap-2.5 rounded-md border p-3 text-sm transition-colors",
                mode === item.value ? "border-primary bg-primary-soft" : "border-input hover:bg-muted",
              )}
            >
              <input
                type="radio"
                name="review-mode"
                value={item.value}
                checked={mode === item.value}
                onChange={() => setMode(item.value)}
                className="mt-1 accent-primary"
              />
              <span>
                <span className="block font-semibold">{item.title}</span>
                <span className="block text-[13px] text-muted-foreground">{item.hint}</span>
              </span>
            </label>
          ))}
        </fieldset>

        <Textarea
          rows={4}
          placeholder="Bạn muốn sửa gì? Càng cụ thể càng tốt."
          value={text}
          onChange={(event) => setText(event.target.value)}
          aria-label="Góp ý"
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
              if (await onSubmit(mode, text.trim())) {
                setText("");
                onOpenChange(false);
              }
            }}
          >
            {busy ? <Loader2 className="animate-spin" /> : null}
            Gửi yêu cầu
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

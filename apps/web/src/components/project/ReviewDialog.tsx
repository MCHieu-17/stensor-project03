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
import { cn } from "@/lib/utils";

type Mode = "quick_fix" | "replan";

const MODES: Array<{ value: Mode; title: string; hint: string }> = [
  { value: "quick_fix", title: "Sửa nhanh", hint: "Giữ nguyên lời thoại, chỉ đổi hình ảnh." },
  { value: "replan", title: "Viết lại phương án", hint: "Hệ thống viết 3 phương án mới." },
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
                "flex cursor-pointer gap-2.5 rounded-md border p-3 text-ui transition-colors",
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
                <span className="block font-medium">{item.title}</span>
                <span className="block text-meta text-muted-foreground">{item.hint}</span>
              </span>
            </label>
          ))}
        </fieldset>

        <Field label="Góp ý của bạn" counter={`${text.trim().length}/10 ký tự tối thiểu`}>
          {(p) => (
            <Textarea
              {...p}
              rows={4}
              placeholder="Bạn muốn sửa gì? Càng cụ thể càng tốt."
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
              if (await onSubmit(mode, text.trim())) {
                setText("");
                onOpenChange(false);
              }
            }}
          >
            Gửi yêu cầu
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

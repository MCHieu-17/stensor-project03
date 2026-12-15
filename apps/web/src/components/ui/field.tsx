"use client";

import { useId, type ReactNode } from "react";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";

type ControlProps = { id: string; "aria-describedby"?: string; "aria-invalid"?: true };

/**
 * Nhãn + ô nhập + gợi ý + lỗi + bộ đếm, nối bằng `aria-describedby` / `aria-invalid`.
 * Dùng: <Field label="Ý tưởng" counter="0/600" hint="…">{(p) => <Textarea {...p} />}</Field>
 */
export function Field({
  label,
  hint,
  error,
  counter,
  hideLabel,
  className,
  children,
}: {
  label: string;
  hint?: ReactNode;
  error?: string | null;
  counter?: ReactNode;
  /** Nhãn chỉ dành cho trình đọc màn hình (khi bố cục đã có tiêu đề gần ô). */
  hideLabel?: boolean;
  className?: string;
  children: (props: ControlProps) => ReactNode;
}) {
  const id = useId();
  const described = [hint ? `${id}-hint` : null, error ? `${id}-error` : null, counter ? `${id}-counter` : null]
    .filter(Boolean)
    .join(" ");
  return (
    <div className={cn("grid gap-1.5", className)}>
      <div className="flex items-baseline justify-between gap-3">
        <Label htmlFor={id} className={hideLabel ? "sr-only" : undefined}>
          {label}
        </Label>
        {counter ? (
          <span id={`${id}-counter`} className="text-caption text-muted-foreground">
            {counter}
          </span>
        ) : null}
      </div>
      {children({ id, "aria-describedby": described || undefined, "aria-invalid": error ? true : undefined })}
      {hint ? (
        <p id={`${id}-hint`} className="text-meta text-muted-foreground">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={`${id}-error`} className="text-meta text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}

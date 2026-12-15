"use client";

import { Check, Copy } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";

/** Nút copy dùng chung: báo "Đã copy" ngay trên nút (và cho trình đọc màn hình) trong ~1,5 giây. */
export function CopyButton({
  text,
  onCopy,
  children,
  variant = "ghost",
  size = "sm",
  className,
}: {
  text: string;
  onCopy: (text: string) => void | Promise<void>;
  children: ReactNode;
  variant?: "ghost" | "secondary";
  size?: "sm" | "default";
  className?: string;
}) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 1500);
    return () => clearTimeout(timer);
  }, [copied]);
  return (
    <Button
      variant={variant}
      size={size}
      className={className}
      onClick={async () => {
        await onCopy(text);
        setCopied(true);
      }}
    >
      {copied ? <Check aria-hidden /> : <Copy aria-hidden />}
      {copied ? "Đã copy" : children}
      <span role="status" className="sr-only">
        {copied ? "Đã copy" : ""}
      </span>
    </Button>
  );
}

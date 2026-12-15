"use client";

import { Notice } from "@/components/app/Notice";
import { Button } from "@/components/ui/button";

/** Lỗi không lường trước trong một trang: giữ khung, cho thử lại. (Next 16: `retry`, không phải `reset`.) */
export default function Error({ error, retry }: { error: unknown; retry: () => void }) {
  const detail = error instanceof globalThis.Error ? error.message : "";
  return (
    <Notice
      tone="danger"
      title="Trang gặp lỗi"
      action={
        <Button size="sm" onClick={() => retry()}>
          Tải lại trang này
        </Button>
      }
    >
      {detail || "Có lỗi không xác định. Hãy thử tải lại; nếu vẫn lỗi, báo cho quản trị viên."}
    </Notice>
  );
}

"use client";

import { Spinner } from "@/components/ui/spinner";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Notice } from "@/components/app/Notice";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { api, MARKETING } from "@/lib/api";

type Props = {
  projectId: string;
  idea: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Gọi sau khi xoá xong nếu không chuyển về trang chủ (vd. tải lại danh sách). */
  onDeleted?: () => void;
  /** Chuyển về trang chủ sau khi xoá (dùng ở trang chi tiết dự án). */
  redirectToHome?: boolean;
};

/** Hộp xác nhận xoá dự án. Điều khiển từ ngoài (menu ⋯) để không bị đóng theo menu. */
export function DeleteProjectDialog({ projectId, idea, open, onOpenChange, onDeleted, redirectToHome }: Props) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function remove() {
    setBusy(true);
    setError("");
    try {
      await api(`${MARKETING}/projects/${encodeURIComponent(projectId)}`, { method: "DELETE" });
      onOpenChange(false);
      if (redirectToHome) router.push("/");
      else onDeleted?.();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => {
        if (busy) return;
        if (!next) setError("");
        onOpenChange(next);
      }}
    >
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Xoá dự án này?</AlertDialogTitle>
          <AlertDialogDescription>
            Toàn bộ phương án, video đã tạo và video đã duyệt của dự án sẽ bị xoá vĩnh viễn. Không thể hoàn tác.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <p className="break-words rounded-md bg-muted px-3 py-2 text-ui font-medium">{idea}</p>
        {error ? <Notice tone="danger">{error}</Notice> : null}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={busy}>Giữ dự án</AlertDialogCancel>
          <AlertDialogAction
            destructive
            disabled={busy}
            onClick={(event) => {
              event.preventDefault();
              void remove();
            }}
          >
            {busy ? <Spinner className="size-4" /> : null}
            {busy ? "Đang xoá…" : "Xoá vĩnh viễn"}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

import { AlertCircle, Clock } from "lucide-react";
import { Spinner } from "@/components/ui/spinner";
import { cn } from "@/lib/utils";

/**
 * Khung video dọc 9:16.
 * - Có video/ảnh: khung đủ lớn để xem.
 * - Chờ / đang chạy / lỗi: dạng gọn (không chiếm khung lớn), chỉ có biểu tượng; chữ trạng thái nằm ở nhãn bên cạnh.
 */
export function VideoFrame({
  src,
  poster,
  state,
}: {
  src?: string;
  poster?: string;
  state: "ready" | "queued" | "running" | "failed";
}) {
  if (state === "ready" && (src || poster)) {
    return (
      <div className="aspect-[9/16] w-full max-w-[200px] overflow-hidden rounded-lg border border-border bg-brand-navy">
        {src ? (
          <video src={src} controls poster={poster || undefined} preload="metadata" className="size-full object-contain" />
        ) : (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={poster} alt="" className="size-full object-contain" />
        )}
      </div>
    );
  }
  return (
    <div
      aria-hidden
      className={cn(
        "flex aspect-[9/16] h-24 shrink-0 items-center justify-center rounded-md border border-border bg-muted text-muted-foreground",
        state === "failed" && "text-destructive",
      )}
    >
      {state === "running" ? <Spinner className="size-5 text-info" /> : state === "failed" ? <AlertCircle className="size-5" /> : <Clock className="size-5" />}
    </div>
  );
}

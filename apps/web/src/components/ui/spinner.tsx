import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

/** Vòng quay "đang xử lý". Trang trí; chữ trạng thái đi kèm do nơi dùng cung cấp. */
export function Spinner({ className }: { className?: string }) {
  return <Loader2 data-spinner className={cn("animate-spin", className)} aria-hidden />;
}

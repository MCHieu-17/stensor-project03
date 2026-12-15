import Link from "next/link";
import { cn } from "@/lib/utils";

/** Logo Stensor (ảnh đã cắt góc trong suốt) + tên sản phẩm. Một nơi duy nhất cho thanh bên và trang đăng nhập. `onDark`: chữ sáng trên nền navy. */
export function Brand({ size = 28, onDark = false }: { size?: number; onDark?: boolean }) {
  return (
    <Link href="/" className={cn("flex items-center gap-2.5 rounded-md px-2 text-subheading font-bold tracking-tight", onDark && "text-sidebar-foreground")}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/brand/stensor-logo-128.png" width={size} height={size} alt="" className="shrink-0" />
      <span>
        stensor <span className={cn("font-normal", onDark ? "text-sidebar-muted" : "text-muted-foreground")}>studio</span>
      </span>
    </Link>
  );
}

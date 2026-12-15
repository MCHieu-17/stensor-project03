import Link from "next/link";

/** Logo Stensor (ảnh đã cắt góc trong suốt) + tên sản phẩm. Một nơi duy nhất cho thanh bên và trang đăng nhập. */
export function Brand({ size = 28 }: { size?: number }) {
  return (
    <Link href="/" className="flex items-center gap-2.5 rounded-md px-2 text-subheading font-bold tracking-tight">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/brand/stensor-logo-128.png" width={size} height={size} alt="" className="shrink-0" />
      <span>
        stensor <span className="font-normal text-muted-foreground">studio</span>
      </span>
    </Link>
  );
}

import type { ReactNode } from "react";
import { Shell } from "@/components/Shell";

/** Khung có sidebar cho mọi trang đã đăng nhập. Nằm ở layout nên chuyển trang không dựng lại khung hay gọi lại /auth/me. */
export default function AppLayout({ children }: { children: ReactNode }) {
  return <Shell>{children}</Shell>;
}

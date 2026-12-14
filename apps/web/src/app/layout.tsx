import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "stensor studio — Video automation",
  description:
    "Từ một ý tưởng đến video dọc hoàn chỉnh: lên kế hoạch, viết lời, thu giọng đọc và dựng video.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}

import type { Metadata } from "next";
import localFont from "next/font/local";
import type { ReactNode } from "react";
import { Toaster } from "@/components/ui/sonner";
import "./globals.css";

const beVietnam = localFont({
  src: [
    { path: "../fonts/BeVietnamPro-Regular.ttf", weight: "400", style: "normal" },
    { path: "../fonts/BeVietnamPro-Medium.ttf", weight: "500", style: "normal" },
    { path: "../fonts/BeVietnamPro-SemiBold.ttf", weight: "600", style: "normal" },
    { path: "../fonts/BeVietnamPro-Bold.ttf", weight: "700", style: "normal" },
  ],
  variable: "--font-be-vietnam",
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "Stensor Studio", template: "%s · Stensor Studio" },
  description:
    "Từ một ý tưởng đến video dọc hoàn chỉnh: viết phương án, viết lời, thu giọng đọc và dựng video.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="vi" className={beVietnam.variable}>
      <body>
        {children}
        <Toaster />
      </body>
    </html>
  );
}

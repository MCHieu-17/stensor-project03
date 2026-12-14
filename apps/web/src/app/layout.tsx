import type { ReactNode } from "react";

export const metadata = { title: "Stensor Studio" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}

import type { Metadata } from "next";
import { VoicesPage } from "@/components/voices/VoicesPage";

export const metadata: Metadata = { title: "Giọng đọc" };

export default function Page() {
  return <VoicesPage />;
}

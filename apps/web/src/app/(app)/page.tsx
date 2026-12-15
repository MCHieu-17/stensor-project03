import type { Metadata } from "next";
import { HomeView } from "@/components/HomeView";

export const metadata: Metadata = { title: "Dự án" };

export default function HomePage() {
  return <HomeView />;
}

import type { Metadata } from "next";
import { FormatsLoader } from "@/components/formats/FormatsLoader";

export const metadata: Metadata = { title: "Mẫu & luật" };

export default function FormatsPage() {
  return <FormatsLoader />;
}

import { SiteHeader } from "@/components/SiteHeader";
import { VoicePicker } from "@/components/VoicePicker";

export const dynamic = "force-dynamic";

export default function VoicesPage() {
  return (
    <div className="shell">
      <SiteHeader />
      <VoicePicker />
    </div>
  );
}

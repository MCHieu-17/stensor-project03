"use client";

import { PageHeader } from "@/components/app/PageHeader";
import { VoiceList } from "@/components/voices/VoiceList";

export function VoicesPage() {
  return (
    <div className="max-w-3xl">
      <PageHeader
        title="Giọng đọc"
        description="Nghe thử từng giọng rồi chọn một giọng mặc định cho các video mới."
      />
      <VoiceList />
    </div>
  );
}

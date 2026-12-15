"use client";

import { PageContainer } from "@/components/app/PageContainer";
import { PageHeader } from "@/components/app/PageHeader";
import { VoiceList } from "@/components/voices/VoiceList";

export function VoicesPage() {
  return (
    <PageContainer size="read" className="grid gap-6">
      <PageHeader
        title="Giọng đọc"
        description="Nghe thử từng giọng rồi chọn giọng mặc định. Giọng mới chỉ áp dụng cho video tạo từ bây giờ."
      />
      <VoiceList />
    </PageContainer>
  );
}

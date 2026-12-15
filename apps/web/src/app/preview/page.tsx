import { Check, Play, Plus } from "lucide-react";
import { EmptyState } from "@/components/app/EmptyState";
import { Notice } from "@/components/app/Notice";
import { PageHeader } from "@/components/app/PageHeader";
import { PostStatusPill, StagePill } from "@/components/app/StatusPill";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input, Textarea } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";

// Trang xem trước phong cách (P1). Xoá ở P6.
export default function Preview() {
  return (
    <main className="mx-auto grid max-w-3xl gap-8 px-6 py-10">
      <PageHeader
        title="Xem trước phong cách"
        description="Nền trung tính, viền 1px, một màu nhấn xanh lục đậm. Không đổ bóng, không in hoa đơn cách."
        actions={<Button variant="primary"><Plus />Tạo video mới</Button>}
      />

      <section className="grid gap-3">
        <h2 className="text-base font-semibold">Nút</h2>
        <div className="flex flex-wrap gap-2">
          <Button variant="primary">Duyệt & lưu</Button>
          <Button>Yêu cầu sửa</Button>
          <Button variant="ghost">Huỷ</Button>
          <Button variant="destructive">Xoá vĩnh viễn</Button>
          <Button variant="primary" disabled>Đang xử lý</Button>
        </div>
      </section>

      <section className="grid gap-3">
        <h2 className="text-base font-semibold">Trạng thái</h2>
        <div className="flex flex-wrap gap-2">
          <StagePill stage="planning" />
          <StagePill stage="plan_review" />
          <StagePill stage="producing" />
          <StagePill stage="final_review" />
          <StagePill stage="done" />
          <PostStatusPill status="failed" />
          <Badge tone="outline">~45s</Badge>
        </div>
      </section>

      <section className="grid gap-3">
        <h2 className="text-base font-semibold">Ô nhập</h2>
        <Textarea placeholder="Ý tưởng video…" />
        <Input placeholder="Tên đăng nhập" />
      </section>

      <section className="grid gap-3">
        <h2 className="text-base font-semibold">Hàng giọng đọc</h2>
        <Card className="divide-y divide-border">
          {[
            ["Mai Chi", "Nữ · Bắc · Tin tức", true],
            ["Bảo Trang", "Nữ · Nam · Ấm áp", false],
          ].map(([name, meta, active]) => (
            <div key={String(name)} className="flex items-center gap-3 px-4 py-3">
              <button
                aria-label={`Nghe thử ${name}`}
                className="flex size-10 items-center justify-center rounded-full border border-input bg-surface hover:bg-muted"
              >
                <Play className="size-4" />
              </button>
              <div className="min-w-0 flex-1">
                <div className="font-semibold">{name}</div>
                <div className="text-[13px] text-muted-foreground">{meta}</div>
              </div>
              {active ? (
                <Badge tone="primary"><Check />Đang dùng</Badge>
              ) : (
                <Button size="sm">Chọn giọng này</Button>
              )}
            </div>
          ))}
        </Card>
      </section>

      <section className="grid gap-3">
        <h2 className="text-base font-semibold">Thông báo</h2>
        <Notice tone="info" title="Việc của bạn">Chọn ít nhất 1 phương án rồi bấm “Tạo video”.</Notice>
        <Notice tone="warn" title="Bộ đọc chưa sẵn sàng">Vui lòng thử lại sau ít phút.</Notice>
        <Notice tone="danger" title="Có lỗi">Không kết nối được máy chủ.</Notice>
        <Card>
          <CardContent className="grid gap-2">
            <div className="flex justify-between text-[13px] text-muted-foreground"><span>Tạo giọng đọc</span><span>40%</span></div>
            <Progress value={40} />
          </CardContent>
        </Card>
        <EmptyState title="Chưa có dự án nào">Nhập một ý tưởng ở trên để bắt đầu.</EmptyState>
      </section>
    </main>
  );
}

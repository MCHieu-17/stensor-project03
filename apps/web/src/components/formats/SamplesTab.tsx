"use client";

import { Loader2, MoreHorizontal, RotateCcw, ScanSearch, Trash2, Upload } from "lucide-react";
import { useRef } from "react";
import { EmptyState } from "@/components/app/EmptyState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { MARKETING } from "@/lib/api";
import { SAMPLE_STATUS_LABEL, Swatches, formatSeconds, type SampleView } from "./shared";

export function SamplesTab({
  samples,
  busy,
  onUpload,
  onScan,
  onRetry,
  onRemove,
}: {
  samples: SampleView[];
  busy: string | null;
  onUpload: (file: File) => void;
  onScan: () => void;
  onRetry: (id: string) => void;
  onRemove: (sample: SampleView, removeFile: boolean) => void;
}) {
  const fileRef = useRef<HTMLInputElement>(null);
  return (
    <div className="grid gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <p className="max-w-2xl text-sm text-muted-foreground">
          Video trong thư mục <code className="rounded bg-muted px-1.5 py-0.5 text-[13px]">storage/samples/</code> hoặc
          tải lên tại đây. Mẫu được đọc trên máy; một vài khung hình được gửi tới dịch vụ AI để đọc bố cục.
        </p>
        <div className="flex flex-wrap gap-2">
          <input
            ref={fileRef}
            type="file"
            accept="video/mp4,video/quicktime,video/webm"
            hidden
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = "";
              if (file) onUpload(file);
            }}
          />
          <Button variant="primary" disabled={Boolean(busy)} onClick={() => fileRef.current?.click()}>
            {busy === "upload" ? <Loader2 className="animate-spin" /> : <Upload />}
            {busy === "upload" ? "Đang tải lên…" : "Thêm video mẫu"}
          </Button>
          <Button disabled={Boolean(busy)} onClick={onScan}>
            {busy === "scan" ? <Loader2 className="animate-spin" /> : <ScanSearch />}
            {busy === "scan" ? "Đang quét…" : "Quét thư mục mẫu"}
          </Button>
        </div>
      </div>

      {samples.length === 0 ? (
        <EmptyState title="Chưa có video mẫu">Thêm một video dọc 9:16 để bắt đầu.</EmptyState>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {samples.map((sample) => {
            const analysis = sample.analysis;
            const tone = sample.status === "ready" ? "primary" : sample.status === "failed" ? "danger" : "warn";
            return (
              <Card key={sample.id} className="flex flex-col overflow-hidden">
                <div className="aspect-[9/12] max-h-64 w-full bg-muted">
                  {sample.status === "ready" ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={`${MARKETING}/formats/samples/${sample.id}/frames/0`}
                      alt={`Khung hình đầu của ${sample.fileName}`}
                      className="size-full object-cover"
                    />
                  ) : (
                    <div className="flex size-full items-center justify-center gap-2 text-sm text-muted-foreground">
                      {sample.status !== "failed" ? <Loader2 className="size-4 animate-spin" /> : null}
                      {SAMPLE_STATUS_LABEL[sample.status]}
                    </div>
                  )}
                </div>
                <div className="grid flex-1 content-start gap-2.5 p-4">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0 break-words font-semibold" title={sample.fileName}>
                      {sample.fileName}
                    </div>
                    <Badge tone={tone}>{SAMPLE_STATUS_LABEL[sample.status]}</Badge>
                  </div>
                  {analysis ? (
                    <div className="text-[13px] text-muted-foreground">
                      {formatSeconds(analysis.durationSec)} · {analysis.width}×{analysis.height} · {analysis.fps} fps
                      {analysis.speechRateWpm ? ` · ~${Math.round(analysis.speechRateWpm)} từ/phút` : ""}
                      {analysis.estimatedChapters ? ` · ~${analysis.estimatedChapters} nhịp` : ""}
                    </div>
                  ) : null}
                  {analysis?.palette?.length ? (
                    <Swatches palette={Object.fromEntries(analysis.palette.map((color, index) => [`c${index}`, color]))} />
                  ) : null}
                  {sample.error ? <p className="text-[13px] text-destructive">{sample.error}</p> : null}

                  {analysis?.visualNotes || analysis?.transcriptExcerpt ? (
                    <details className="rounded-md border border-border">
                      <summary className="cursor-pointer px-3 py-1.5 text-[13px] font-semibold">Xem phân tích</summary>
                      <div className="grid gap-2 border-t border-border px-3 py-2.5 text-[13px]">
                        {analysis?.visualNotes ? <p>{analysis.visualNotes}</p> : null}
                        {analysis?.transcriptExcerpt ? (
                          <p className="text-muted-foreground">“{analysis.transcriptExcerpt}”</p>
                        ) : null}
                        {analysis?.warnings?.length ? (
                          <ul className="list-disc pl-4">
                            {analysis.warnings.map((warning) => (
                              <li key={warning}>{warning}</li>
                            ))}
                          </ul>
                        ) : null}
                      </div>
                    </details>
                  ) : null}

                  <div className="mt-auto flex items-center gap-2 pt-1">
                    {sample.status === "failed" ? (
                      <Button size="sm" disabled={Boolean(busy)} onClick={() => onRetry(sample.id)}>
                        <RotateCcw />
                        Thử lại
                      </Button>
                    ) : null}
                    <DropdownMenu>
                      <DropdownMenuTrigger asChild>
                        <Button variant="ghost" size="sm" className="ml-auto" disabled={Boolean(busy)} aria-label={`Tuỳ chọn ${sample.fileName}`}>
                          <MoreHorizontal />
                          Tuỳ chọn
                        </Button>
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        <DropdownMenuItem onSelect={() => onRemove(sample, false)}>
                          <Trash2 />
                          Bỏ khỏi thư viện
                        </DropdownMenuItem>
                        <DropdownMenuItem destructive onSelect={() => onRemove(sample, true)}>
                          <Trash2 />
                          Xoá cả tệp
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}

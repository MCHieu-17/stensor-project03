"use client";

import { MoreHorizontal, RotateCcw, ScanSearch, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { EmptyState } from "@/components/app/EmptyState";
import { MetaList } from "@/components/app/MetaList";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Disclosure } from "@/components/ui/disclosure";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Spinner } from "@/components/ui/spinner";
import { MARKETING } from "@/lib/api";
import { SAMPLE_STATUS_LABEL, Swatches, formatSeconds, type SampleView } from "./shared";

/** Khung ảnh 9:16 cho video mẫu; ảnh lỗi thì hiện khung xám có chữ. */
function SamplePoster({ sample }: { sample: SampleView }) {
  const [failed, setFailed] = useState(false);
  return (
    <div className="aspect-[9/16] w-full max-w-36 overflow-hidden rounded-md border border-border bg-muted">
      {sample.status === "ready" && !failed ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={`${MARKETING}/formats/samples/${sample.id}/frames/0`}
          alt={`Khung hình đầu của ${sample.fileName}`}
          className="size-full object-cover"
          onError={() => setFailed(true)}
        />
      ) : (
        <div className="flex size-full flex-col items-center justify-center gap-2 p-2 text-center text-meta text-muted-foreground">
          {sample.status === "queued" || sample.status === "processing" ? <Spinner className="size-4" /> : null}
          {sample.status === "ready" ? "Không tải được ảnh" : SAMPLE_STATUS_LABEL[sample.status]}
        </div>
      )}
    </div>
  );
}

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
    <div className="grid gap-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <p className="max-w-2xl text-ui text-muted-foreground">
          Thêm video mẫu bằng cách tải lên, hoặc quét thư mục mẫu trên máy chủ. Mẫu được đọc trên máy; một vài khung hình được gửi tới dịch vụ AI để đọc bố cục.
        </p>
        <div className="flex flex-wrap gap-2">
          <input
            ref={fileRef}
            type="file"
            accept="video/mp4,video/quicktime,video/webm"
            hidden
            aria-label="Chọn tệp video mẫu"
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = "";
              if (file) onUpload(file);
            }}
          />
          <Button variant="primary" loading={busy === "upload"} disabled={Boolean(busy)} onClick={() => fileRef.current?.click()}>
            {busy === "upload" ? null : <Upload aria-hidden />}
            {busy === "upload" ? "Đang tải lên…" : "Thêm video mẫu"}
          </Button>
          <Button loading={busy === "scan"} disabled={Boolean(busy)} onClick={onScan}>
            {busy === "scan" ? null : <ScanSearch aria-hidden />}
            {busy === "scan" ? "Đang quét…" : "Quét thư mục mẫu"}
          </Button>
        </div>
      </div>

      {samples.length === 0 ? (
        <EmptyState title="Chưa có video mẫu">Thêm một video dọc 9:16 để bắt đầu.</EmptyState>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {samples.map((sample) => {
            const analysis = sample.analysis;
            const tone = sample.status === "ready" ? "primary" : sample.status === "failed" ? "danger" : "warn";
            return (
              <li key={sample.id} className="grid content-start gap-3 rounded-lg border border-border bg-surface p-4">
                <div className="flex items-start gap-3">
                  <SamplePoster sample={sample} />
                  <div className="grid min-w-0 flex-1 content-start gap-2">
                    <div className="break-words font-medium" title={sample.fileName}>
                      {sample.fileName}
                    </div>
                    <div>
                      <Badge tone={tone}>{SAMPLE_STATUS_LABEL[sample.status]}</Badge>
                    </div>
                    {analysis ? (
                      <MetaList
                        className="flex-col items-start gap-y-0.5"
                        items={[
                          { label: "Thời lượng", value: formatSeconds(analysis.durationSec) },
                          { label: "Khung hình", value: `${analysis.width}×${analysis.height}, ${analysis.fps} fps` },
                          ...(analysis.speechRateWpm ? [{ label: "Tốc độ nói", value: `~${Math.round(analysis.speechRateWpm)} từ/phút` }] : []),
                          ...(analysis.estimatedChapters ? [{ label: "Số nhịp", value: `~${analysis.estimatedChapters}` }] : []),
                        ]}
                      />
                    ) : null}
                  </div>
                </div>

                {analysis?.palette?.length ? (
                  <Swatches palette={Object.fromEntries(analysis.palette.map((color, index) => [`màu ${index + 1}`, color]))} />
                ) : null}
                {sample.error ? <p className="text-meta text-destructive">{sample.error}</p> : null}

                {analysis?.visualNotes || analysis?.transcriptExcerpt ? (
                  <Disclosure title="Xem phân tích">
                    <div className="grid gap-2 text-meta">
                      {analysis?.visualNotes ? <p>{analysis.visualNotes}</p> : null}
                      {analysis?.transcriptExcerpt ? <p className="text-muted-foreground">“{analysis.transcriptExcerpt}”</p> : null}
                      {analysis?.warnings?.length ? (
                        <ul className="list-disc pl-4">
                          {analysis.warnings.map((warning) => (
                            <li key={warning}>{warning}</li>
                          ))}
                        </ul>
                      ) : null}
                    </div>
                  </Disclosure>
                ) : null}

                <div className="flex items-center gap-2">
                  {sample.status === "failed" ? (
                    <Button size="sm" disabled={Boolean(busy)} onClick={() => onRetry(sample.id)}>
                      <RotateCcw aria-hidden />
                      Thử lại
                    </Button>
                  ) : null}
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button variant="ghost" size="sm" className="ml-auto" disabled={Boolean(busy)} aria-label={`Tuỳ chọn cho ${sample.fileName}`}>
                        <MoreHorizontal aria-hidden />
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
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

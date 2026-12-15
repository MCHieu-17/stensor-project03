import type { FormatProfile, SampleRecord } from "@contracts/types";

export type VersionEntry = {
  id: string;
  status: string;
  createdAt: string;
  publishedAt?: string | null;
  checksum: string;
  sampleHashes: string[];
  summary: string;
};
export type SampleView = SampleRecord & { frameCount?: number; videoUrl?: string | null };

export const SAMPLE_STATUS_LABEL: Record<SampleRecord["status"], string> = {
  queued: "Chờ đọc",
  processing: "Đang đọc",
  ready: "Sẵn sàng",
  failed: "Lỗi",
};

export const LIMIT_LABELS: Array<[keyof FormatProfile["limits"], string]> = [
  ["chapters", "Số chương"],
  ["narrationWordsMin", "Từ tối thiểu mỗi chương"],
  ["narrationWordsMax", "Từ tối đa mỗi chương"],
  ["narrationWordsTotalMin", "Tổng từ tối thiểu"],
  ["narrationWordsTotalMax", "Tổng từ tối đa"],
  ["captionCharsMax", "Ký tự caption tối đa"],
  ["postCaptionWordsMax", "Từ caption đăng bài"],
  ["durationSecMin", "Thời lượng tối thiểu (giây)"],
  ["durationSecMax", "Thời lượng tối đa (giây)"],
  ["chapterLabelMax", "Ký tự nhãn chương"],
  ["sourceCharsMax", "Ký tự credit nguồn"],
];

export function formatSeconds(value: number): string {
  const seconds = Math.max(0, Math.round(value));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

export function when(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function Swatches({ palette }: { palette: object }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {Object.entries(palette as Record<string, string>).map(([name, color]) => (
        <span
          key={name}
          title={`${name}: ${color}`}
          className="size-6 rounded-md border border-border"
          style={{ background: color }}
        />
      ))}
    </div>
  );
}

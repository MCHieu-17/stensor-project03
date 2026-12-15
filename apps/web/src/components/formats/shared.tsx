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
export type SignalView = { id: number; source: string; label: string; text: string; projectId: string | null; at: string };
export type RuleHealth = { days: number; attempts: number; failed: number; incomplete: number; signalsOpen: number; signalsTotal: number };

export type SampleView = SampleRecord & { frameCount?: number; videoUrl?: string | null };

export const SAMPLE_STATUS_LABEL: Record<SampleRecord["status"], string> = {
  queued: "Chờ đọc",
  processing: "Đang đọc",
  ready: "Sẵn sàng",
  failed: "Lỗi",
};

export const LIMIT_LABELS: Array<[keyof FormatProfile["limits"], string]> = [
  ["chaptersMin", "Số chương tối thiểu"],
  ["chaptersMax", "Số chương tối đa"],
  ["narrationWordsMin", "Từ tối thiểu mỗi chương"],
  ["narrationWordsMax", "Từ tối đa mỗi chương"],
  ["wordsTolerancePct", "Cho phép vượt (%)"],
  ["narrationWordsTotalMin", "Tổng từ tối thiểu"],
  ["narrationWordsTotalMax", "Tổng từ tối đa"],
  ["sentenceWordsMax", "Từ tối đa mỗi câu"],
  ["chapterSecMax", "Giây tối đa mỗi chương"],
  ["captionCharsMax", "Ký tự mỗi chương (gợi ý)"],
  ["postCaptionWordsMax", "Từ caption đăng bài"],
  ["durationSecMin", "Thời lượng tối thiểu (giây)"],
  ["durationSecMax", "Thời lượng tối đa (giây)"],
  ["chapterLabelMax", "Ký tự nhãn chương"],
  ["sourceCharsMax", "Ký tự credit nguồn"],
];

export type MotionRules = NonNullable<FormatProfile["motion"]>;
export type ContentRules = NonNullable<FormatProfile["content"]>;

export const MOTION_LABELS: Array<[keyof MotionRules, string]> = [
  ["maxStaticSec", "Đứng yên tối đa (giây)"],
  ["shotEverySec", "Đổi cảnh ít nhất mỗi (giây)"],
  ["onScreenWordsMax", "Chữ tối đa mỗi cảnh"],
  ["kineticText", "Chữ động"],
  ["canvas", "Canvas tự do"],
  ["enter", "Hiệu ứng xuất hiện"],
  ["emphasis", "Nhấn mạnh"],
  ["camera", "Camera"],
  ["transitions", "Chuyển cảnh"],
];

export function showValue(value: unknown): string {
  if (Array.isArray(value)) return value.join(", ");
  if (typeof value === "boolean") return value ? "Bật" : "Tắt";
  return String(value ?? "");
}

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
  const entries = Object.entries(palette as Record<string, string>);
  return (
    <ul className="flex flex-wrap gap-2" aria-label="Bảng màu">
      {entries.map(([name, color]) => (
        <li key={name} className="flex items-center gap-1.5 text-meta text-muted-foreground">
          <span aria-hidden className="size-5 rounded-sm border border-border" style={{ background: color }} />
          {color.startsWith("#") ? <span className="tabular-nums">{color}</span> : <span className="sr-only">{name}</span>}
        </li>
      ))}
    </ul>
  );
}

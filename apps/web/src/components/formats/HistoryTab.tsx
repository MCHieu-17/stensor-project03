import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { when, type VersionEntry } from "./shared";

export function HistoryTab({ versions }: { versions: VersionEntry[] }) {
  const sorted = versions.slice().sort((a, b) => b.id.localeCompare(a.id, undefined, { numeric: true }));
  return (
    <Card className="divide-y divide-border">
      {sorted.map((version) => (
        <div key={version.id} className="flex flex-wrap items-start justify-between gap-3 px-5 py-4">
          <div className="min-w-0">
            <div className="flex items-baseline gap-2">
              <span className="font-semibold">{version.id}</span>
              <span className="text-[13px] text-muted-foreground">{when(version.createdAt)}</span>
            </div>
            <p className="mt-1 text-sm">{version.summary}</p>
          </div>
          <Badge tone={version.status === "active" ? "primary" : "neutral"}>
            {version.status === "active" ? "Đang dùng" : "Lưu trữ"}
          </Badge>
        </div>
      ))}
    </Card>
  );
}

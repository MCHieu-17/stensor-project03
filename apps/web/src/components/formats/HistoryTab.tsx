import { Badge } from "@/components/ui/badge";
import { when, type VersionEntry } from "./shared";

export function HistoryTab({ versions }: { versions: VersionEntry[] }) {
  const sorted = versions.slice().sort((a, b) => b.id.localeCompare(a.id, undefined, { numeric: true }));
  return (
    <ul className="max-w-180 divide-y divide-border border-y border-border">
      {sorted.map((version) => (
        <li key={version.id} className="flex flex-wrap items-start justify-between gap-3 py-4">
          <div className="min-w-0">
            <div className="flex items-baseline gap-3">
              <span className="font-medium">{version.id}</span>
              <time className="text-meta text-muted-foreground" dateTime={version.createdAt}>
                {when(version.createdAt)}
              </time>
            </div>
            <p className="mt-1 text-ui">{version.summary}</p>
          </div>
          <Badge tone={version.status === "active" ? "primary" : "neutral"}>
            {version.status === "active" ? "Đang dùng" : "Lưu trữ"}
          </Badge>
        </li>
      ))}
    </ul>
  );
}

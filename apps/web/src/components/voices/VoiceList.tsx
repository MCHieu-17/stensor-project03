"use client";

import { Check, Loader2, Play, RotateCcw, Square } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import type { VoiceSnapshot } from "@contracts/types";
import { Notice } from "@/components/app/Notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/input";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { api, MARKETING } from "@/lib/api";
import { DEFAULT_PREVIEW_TEXT, previewUrl, type CatalogEngine, type CatalogVoice, type TtsCatalog } from "@/lib/tts";
import { useVoicePreview } from "@/lib/use-voice-preview";
import { cn } from "@/lib/utils";
import { toast } from "sonner";

type AppSettings = { tts: VoiceSnapshot };
type Payload = { catalog: TtsCatalog; settings: AppSettings };

const cap = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

type Row = { engine: CatalogEngine; voice: CatalogVoice };

/** Giọng đang dùng có thể lưu theo id hoặc theo nhãn (dữ liệu cũ). */
function isCurrent(current: VoiceSnapshot | undefined, row: Row): boolean {
  if (!current || current.provider !== "local" || current.engine !== row.engine.id) return false;
  return current.voice === row.voice.id || current.voice === row.voice.label;
}

/**
 * Danh sách giọng đọc: nghe thử ▶ ở từng hàng, bấm "Chọn giọng này" là lưu luôn.
 * Dùng chung cho trang /voices và ngăn kéo "Đổi giọng" trong dự án.
 */
export function VoiceList({
  onChanged,
  compact = false,
}: {
  onChanged?: (tts: VoiceSnapshot) => void;
  compact?: boolean;
}) {
  const [data, setData] = useState<Payload | null>(null);
  const [sample, setSample] = useState(DEFAULT_PREVIEW_TEXT);
  const [loading, setLoading] = useState(true);
  const [savingKey, setSavingKey] = useState("");
  const [error, setError] = useState("");
  const [engineFilter, setEngineFilter] = useState("all");
  const [genderFilter, setGenderFilter] = useState("all");
  const [regionFilter, setRegionFilter] = useState("all");
  const preview = useVoicePreview((message) => toast.error(message));

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setData(await api<Payload>(`${MARKETING}/voices`));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const engines = useMemo(
    () => (data?.catalog.engines ?? []).filter((engine) => engine.available && engine.voices.length),
    [data],
  );
  const rows = useMemo<Row[]>(() => engines.flatMap((engine) => engine.voices.map((voice) => ({ engine, voice }))), [engines]);
  const genders = useMemo(() => [...new Set(rows.map((r) => r.voice.gender).filter(Boolean) as string[])], [rows]);
  const regions = useMemo(() => [...new Set(rows.map((r) => r.voice.region).filter(Boolean) as string[])], [rows]);

  const visible = rows.filter(
    (r) =>
      (engineFilter === "all" || r.engine.id === engineFilter) &&
      (genderFilter === "all" || r.voice.gender === genderFilter) &&
      (regionFilter === "all" || r.voice.region === regionFilter),
  );

  const current = data?.settings.tts;
  const currentRow = rows.find((r) => isCurrent(current, r));

  async function choose(row: Row) {
    const key = `${row.engine.id}:${row.voice.id}`;
    setSavingKey(key);
    setError("");
    try {
      const raw = await api<{ settings?: AppSettings }>(`${MARKETING}/voices/select`, {
        body: { provider: "local", engine: row.engine.id, voice: row.voice.id, speed: current?.speed ?? 1 },
      });
      const tts: VoiceSnapshot = raw.settings?.tts ?? {
        provider: "local",
        engine: row.engine.id,
        voice: row.voice.id,
        speed: current?.speed ?? 1,
      };
      setData((prev) => (prev ? { ...prev, settings: { tts } } : prev));
      toast.success(`Đã đổi giọng mặc định: ${row.voice.label}. Áp dụng cho video mới.`);
      onChanged?.(tts);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSavingKey("");
    }
  }

  if (loading && !data) {
    return (
      <div className="grid gap-3" aria-busy="true" aria-label="Đang tải danh mục giọng">
        <Skeleton className="h-16 w-full" />
        <Skeleton className="h-16 w-full" />
        <Skeleton className="h-16 w-full" />
      </div>
    );
  }

  return (
    <div className="grid gap-5 [&>*]:min-w-0">
      {error ? (
        <Notice
          tone="danger"
          action={
            <Button variant="link" size="sm" onClick={() => setError("")}>
              Đóng
            </Button>
          }
        >
          {error}
        </Notice>
      ) : null}

      {data && rows.length === 0 ? (
        <Notice
          tone="warn"
          title="Bộ đọc chưa sẵn sàng"
          action={
            <Button size="sm" onClick={() => void load()} disabled={loading}>
              <RotateCcw />
              Tải lại
            </Button>
          }
        >
          Vui lòng thử lại sau ít phút.
        </Notice>
      ) : null}

      <div className="flex items-center gap-3 rounded-lg border border-primary/25 bg-primary-soft px-4 py-3">
        <Check className="size-4 shrink-0 text-primary" />
        <div className="min-w-0 text-sm">
          <span className="text-muted-foreground">Đang dùng: </span>
          <span className="font-semibold">
            {currentRow ? `${currentRow.voice.label} · ${currentRow.engine.label}` : current?.voice ?? "—"}
          </span>
        </div>
      </div>

      <div className="grid gap-1.5">
        <div className="flex items-baseline justify-between">
          <Label htmlFor="sample-text">Câu nghe thử</Label>
          {sample !== DEFAULT_PREVIEW_TEXT ? (
            <Button variant="link" size="sm" className="text-[13px]" onClick={() => setSample(DEFAULT_PREVIEW_TEXT)}>
              Khôi phục câu mẫu
            </Button>
          ) : null}
        </div>
        <Textarea
          id="sample-text"
          value={sample}
          maxLength={400}
          rows={2}
          className="min-h-16"
          onChange={(event) => {
            setSample(event.target.value);
            preview.stop();
          }}
        />
        <p className="text-[13px] text-muted-foreground">Bấm nút ▶ ở mỗi giọng để nghe câu này.</p>
      </div>

      {rows.length > 0 ? (
        <div className={cn("flex flex-wrap gap-x-6 gap-y-3", compact && "flex-col gap-y-3")}>
          {engines.length > 1 ? (
            <FilterGroup
              label="Bộ đọc"
              value={engineFilter}
              onChange={setEngineFilter}
              options={engines.map((e) => ({ value: e.id, label: e.label }))}
            />
          ) : null}
          {genders.length > 1 ? (
            <FilterGroup
              label="Giới tính"
              value={genderFilter}
              onChange={setGenderFilter}
              options={genders.map((g) => ({ value: g, label: cap(g) }))}
            />
          ) : null}
          {regions.length > 1 ? (
            <FilterGroup
              label="Vùng"
              value={regionFilter}
              onChange={setRegionFilter}
              options={regions.map((r) => ({ value: r, label: cap(r) }))}
            />
          ) : null}
        </div>
      ) : null}

      {rows.length > 0 ? (
        visible.length === 0 ? (
          <p className="rounded-lg border border-dashed border-input px-4 py-6 text-center text-sm text-muted-foreground">
            Không có giọng nào khớp bộ lọc.
          </p>
        ) : (
          <Card className="divide-y divide-border">
            {visible.map((row) => {
              const key = `${row.engine.id}:${row.voice.id}`;
              const active = isCurrent(current, row);
              const state = preview.state?.key === key ? preview.state.status : null;
              const tags = [row.voice.gender, row.voice.region, row.voice.character].filter(Boolean) as string[];
              return (
                <div key={key} className={cn("flex items-center gap-3 px-4 py-3", active && "bg-primary-soft/50")}>
                  <button
                    type="button"
                    onClick={() => preview.toggle(key, previewUrl({ engine: row.engine.id, voice: row.voice.id, text: sample, speed: 1 }))}
                    aria-label={state ? `Dừng nghe ${row.voice.label}` : `Nghe thử ${row.voice.label}`}
                    className={cn(
                      "flex size-10 shrink-0 items-center justify-center rounded-full border transition-colors",
                      state ? "border-primary bg-primary text-primary-foreground" : "border-input bg-surface hover:bg-muted",
                    )}
                  >
                    {state === "loading" ? (
                      <Loader2 className="size-4 animate-spin" />
                    ) : state === "playing" ? (
                      <Square className="size-3.5 fill-current" />
                    ) : (
                      <Play className="size-4 fill-current" />
                    )}
                  </button>
                  <div className="min-w-0 flex-1">
                    <div className="truncate font-semibold">{row.voice.label}</div>
                    <div className="truncate text-[13px] text-muted-foreground">
                      {state === "loading"
                        ? "Đang tạo giọng…"
                        : state === "playing"
                          ? "Đang phát…"
                          : [...tags.map(cap), row.engine.label].join(" · ")}
                    </div>
                  </div>
                  {active ? (
                    <Badge tone="primary">
                      <Check />
                      Đang dùng
                    </Badge>
                  ) : (
                    <Button size="sm" disabled={Boolean(savingKey)} onClick={() => void choose(row)}>
                      {savingKey === key ? <Loader2 className="animate-spin" /> : null}
                      Chọn giọng này
                    </Button>
                  )}
                </div>
              );
            })}
          </Card>
        )
      ) : null}

      <p className="text-[13px] text-muted-foreground">
        Giọng này áp dụng cho video mới. Mỗi video lưu lại giọng lúc tạo nên thử lại hay dựng lại không bị đổi giọng.
      </p>
    </div>
  );
}

function FilterGroup({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: Array<{ value: string; label: string }>;
}) {
  return (
    <div className="grid gap-1.5">
      <span className="text-[13px] font-semibold text-muted-foreground">{label}</span>
      <ToggleGroup
        type="single"
        value={value}
        onValueChange={(next) => next && onChange(next)}
        aria-label={label}
        className="flex flex-wrap gap-1.5"
      >
        <ToggleGroupItem value="all">Tất cả</ToggleGroupItem>
        {options.map((option) => (
          <ToggleGroupItem key={option.value} value={option.value}>
            {option.label}
          </ToggleGroupItem>
        ))}
      </ToggleGroup>
    </div>
  );
}

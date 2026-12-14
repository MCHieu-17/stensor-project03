"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import type { AppSettings, TtsSettings } from "@/lib/settings";
import { DEFAULT_PREVIEW_TEXT, type TtsCatalog } from "@/lib/tts/catalog";
type Payload = {
  catalog: TtsCatalog;
  settings: AppSettings;
};

function previewSrc(engine: string, voice: string, text: string, speed: number): string {
  const search = new URLSearchParams({
    engine,
    voice,
    text,
    speed: String(speed),
  });
  return `/api/voices/preview?${search.toString()}`;
}

function localChoice(catalog: TtsCatalog, current: TtsSettings): TtsSettings {
  if (current.provider === "local") {
    const engine = catalog.engines.find((item) => item.id === current.engine);
    const voice = engine?.voices.find(
      (item) => item.id === current.voice || item.label === current.voice,
    );
    return voice ? { ...current, voice: voice.id } : current;
  }
  const engine = catalog.engines.find((item) => item.available && item.voices.length);
  if (!engine) return { ...current, provider: "local" };
  return {
    provider: "local",
    engine: engine.id,
    voice: engine.voices[0].id,
    speed: current.speed,
  };
}

export function VoicePicker() {
  const [data, setData] = useState<Payload | null>(null);
  const [choice, setChoice] = useState<TtsSettings | null>(null);
  const [sample, setSample] = useState(DEFAULT_PREVIEW_TEXT);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  const load = useCallback(async (refresh = false) => {
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`/api/voices${refresh ? "?refresh=1" : ""}`, { cache: "no-store" });
      const raw = (await res.json()) as Payload & { error?: string };
      if (!res.ok) throw new Error(raw?.error || "Không tải được danh mục giọng.");
      setData(raw);
      setChoice(localChoice(raw.catalog, raw.settings.tts));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(""), 2600);
    return () => clearTimeout(timer);
  }, [toast]);

  const availableEngines = useMemo(
    () => (data?.catalog.engines ?? []).filter((engine) => engine.available && engine.voices.length),
    [data],
  );
  const totalVoices = useMemo(
    () => availableEngines.reduce((sum, engine) => sum + engine.voices.length, 0),
    [availableEngines],
  );

  const selectionLabel = useMemo(() => {
    if (!choice) return "—";
    const engine = data?.catalog.engines.find((item) => item.id === choice.engine);
    const voice = engine?.voices.find((item) => item.id === choice.voice);
    return `${engine?.label ?? choice.engine} · ${voice?.label ?? choice.voice}`;
  }, [choice, data]);

  function select(engineId: string, voiceId: string) {
    setChoice((current) => ({
      provider: "local",
      engine: engineId,
      voice: voiceId,
      speed: current?.speed ?? 1,
    }));
  }

  async function save() {
    if (!choice) return;
    setSaving(true);
    setError("");
    try {
      const res = await fetch("/api/voices/select", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...choice, provider: "local" }),
      });
      const raw = (await res.json()) as { settings?: AppSettings; error?: string };
      if (!res.ok) throw new Error(raw?.error || "Không lưu được giọng.");
      if (raw.settings) {
        setData((current) => (current ? { ...current, settings: raw.settings! } : current));
        setChoice(raw.settings.tts);
      }
      setToast("Đã lưu giọng mặc định.");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  }

  if (loading && !data) {
    return (
      <div className="card card-pad running">
        <span className="spinner" /> Đang tải danh mục giọng…
      </div>
    );
  }

  const catalog = data?.catalog;
  const dirty =
    choice &&
    data &&
    (choice.provider !== data.settings.tts.provider ||
      choice.engine !== data.settings.tts.engine ||
      choice.voice !== data.settings.tts.voice);

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Giọng đọc</h1>
          <p className="lede">
            Nghe thử từng giọng rồi chọn một giọng mặc định. Video mới sẽ dùng giọng này; mỗi video
            lưu lại giọng tại lúc sinh nên retry không bị đổi.
          </p>
        </div>
        <span className={`badge ${totalVoices ? "blue" : "muted"}`}>
          {totalVoices ? `${totalVoices} giọng` : "Chưa sẵn sàng"}
        </span>
      </div>

      {error ? (
        <div className="alert" style={{ marginBottom: 16 }} role="alert">
          <div style={{ flex: 1, whiteSpace: "pre-wrap" }}>{error}</div>
          <button className="link-btn" onClick={() => setError("")}>
            Đóng
          </button>
        </div>
      ) : null}

      {catalog && !totalVoices ? (
        <div className="alert warn" style={{ marginBottom: 16 }}>
          <div style={{ flex: 1 }}>
            <strong>Bộ đọc chưa sẵn sàng</strong>
            <div className="small" style={{ marginTop: 6 }}>
              Vui lòng thử lại sau ít phút.
            </div>
          </div>
          <button className="btn btn-ghost btn-sm" onClick={() => void load(true)} disabled={loading}>
            Tải lại
          </button>
        </div>
      ) : null}

      <div className="card card-pad" style={{ display: "grid", gap: 10 }}>
        <label className="field-label" htmlFor="sample-text">
          Câu mẫu để nghe thử
        </label>
        <textarea
          id="sample-text"
          className="input"
          value={sample}
          maxLength={400}
          onChange={(event) => setSample(event.target.value)}
        />
        <p className="small muted" style={{ margin: 0 }}>
          Bấm ▶ trên mỗi giọng để nghe. Bạn có thể sửa câu mẫu trước khi nghe.
        </p>
      </div>

      {availableEngines.map((engine) => (
        <section key={engine.id} style={{ marginTop: 26 }}>
          <div className="row-between" style={{ alignItems: "flex-start" }}>
            <h2>{engine.label}</h2>
            <span className="badge">{engine.voices.length} giọng</span>
          </div>

          <div className="voice-grid">
            {engine.voices.map((voice) => {
              const selected = choice?.engine === engine.id && choice?.voice === voice.id;
              const tags = [voice.gender, voice.region, voice.character].filter(
                Boolean,
              ) as string[];
              return (
                <div
                  key={voice.id}
                  className={`card voice-card ${selected ? "selected" : ""}`}
                  onClick={() => select(engine.id, voice.id)}
                  role="button"
                  aria-pressed={selected}
                  tabIndex={0}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      select(engine.id, voice.id);
                    }
                  }}
                >
                  <div className="row-between">
                    <div className="voice-name">{voice.label}</div>
                    <div className="select-mark">{selected ? "✓" : ""}</div>
                  </div>
                  <div className="voice-meta">
                    {tags.length ? (
                      tags.map((tag, index) => (
                        <span className="badge" key={`${tag}-${index}`}>
                          {tag}
                        </span>
                      ))
                    ) : (
                      <span className="badge">Giọng có sẵn</span>
                    )}
                  </div>
                  {/* eslint-disable-next-line jsx-a11y/media-has-caption */}
                  <audio
                    controls
                    preload="none"
                    aria-label={`Nghe thử ${voice.label}`}
                    src={previewSrc(engine.id, voice.id, sample, 1)}
                    onClick={(event) => event.stopPropagation()}
                    onKeyDown={(event) => event.stopPropagation()}
                  />
                </div>
              );
            })}
          </div>
        </section>
      ))}

      <div className="sticky-bar" style={{ marginTop: 30 }}>
        <div>
          <div className="count">Giọng đang chọn: {selectionLabel}</div>
          <div className="hint">
            {dirty ? "Có thay đổi chưa lưu. " : ""}
            Áp dụng cho video mới; video đã tạo giữ nguyên giọng cũ.
          </div>
        </div>
        <div className="sticky-actions">
          <button className="btn btn-ghost" onClick={() => void load(true)} disabled={loading}>
            Tải lại
          </button>
          <button className="btn btn-primary" onClick={() => void save()} disabled={saving || !choice}>
            {saving ? "Đang lưu…" : "Lưu giọng"}
          </button>
        </div>
      </div>

      {toast ? <div className="toast">{toast}</div> : null}
    </div>
  );
}

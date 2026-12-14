import fs from "node:fs/promises";
import path from "node:path";
import { DATA_DIR, readJson, writeJsonAtomic } from "./store";
import type { TtsProvider, VoiceSnapshot } from "../tts/voice";
import { clamp } from "./util";

export type TtsSettings = VoiceSnapshot;

export interface AppSettings {
  tts: TtsSettings;
}

const SETTINGS_FILE = path.join(DATA_DIR, "settings.json");

export function defaultTtsSettings(): TtsSettings {
  const provider: TtsProvider =
    (process.env.TTS_PROVIDER?.trim() || "local").toLowerCase() === "elevenlabs"
      ? "elevenlabs"
      : "local";
  return {
    provider,
    engine: process.env.TTS_ENGINE?.trim() || "vieneu",
    voice: process.env.TTS_VOICE?.trim() || "Mai Anh",
    speed: clamp(Number(process.env.TTS_SPEED ?? 1) || 1, 0.5, 2),
  };
}

export function defaultSettings(): AppSettings {
  return { tts: defaultTtsSettings() };
}

function text(value: unknown, fallback: string, max = 120): string {
  const raw = typeof value === "string" ? value.trim() : "";
  return raw ? raw.slice(0, max) : fallback;
}

function sanitize(raw: unknown): AppSettings {
  const fallback = defaultTtsSettings();
  const source =
    raw && typeof raw === "object" && "tts" in raw
      ? (raw as { tts?: Record<string, unknown> }).tts ?? {}
      : {};

  const provider: TtsProvider =
    String(source.provider ?? fallback.provider) === "elevenlabs" ? "elevenlabs" : "local";
  const speed = Number(source.speed ?? fallback.speed);

  return {
    tts: {
      provider,
      engine: text(source.engine, fallback.engine, 40),
      voice: text(source.voice, fallback.voice, 120),
      speed: clamp(Number.isFinite(speed) ? speed : fallback.speed, 0.5, 2),
    },
  };
}

export async function readSettings(): Promise<AppSettings> {
  try {
    const raw = await readJson<unknown>(SETTINGS_FILE);
    return sanitize(raw);
  } catch (error) {
    const code = (error as NodeJS.ErrnoException).code;
    if (code !== "ENOENT" && code !== "EISDIR") {
      console.warn("[settings] không đọc được settings.json:", error);
    }
    return defaultSettings();
  }
}

export async function writeTtsSettings(patch: Partial<TtsSettings>): Promise<AppSettings> {
  const current = await readSettings();
  const next = sanitize({ tts: { ...current.tts, ...patch } });
  await fs.mkdir(DATA_DIR, { recursive: true });
  await writeJsonAtomic(SETTINGS_FILE, next);
  return next;
}

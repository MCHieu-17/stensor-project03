import fs from "node:fs/promises";
import path from "node:path";
import { TTS_CACHE_DIR, ensureDirs } from "../core/store";
import { readSettings, type TtsSettings } from "../core/settings";
import { localTtsBase } from "../tts/catalog";
import { sha256, sleep } from "../core/util";
import type { Alignment } from "../video/timing";
import { silentWavBuffer } from "./silence";

export interface TtsResult {
  cacheKey: string;
  file: string;
  durationSec: number;
  alignment: Alignment;
  mocked: boolean;
}

type Overrides = Array<[string, string]>;

export type VoiceSettings = {
  stability: number;
  similarity_boost: number;
  style: number;
  speed: number;
  use_speaker_boost: boolean;
};

export type TtsBody = {
  text: string;
  model_id: string;
  voice_settings: VoiceSettings;
  previous_text?: string;
  next_text?: string;
};

class NonRetryableTtsError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "NonRetryableTtsError";
  }
}

/** eleven_v3 does not support previous_text/next_text. */
export function supportsStitching(model: string): boolean {
  return !model.trim().toLowerCase().startsWith("eleven_v3");
}

export function buildTtsBody(input: {
  text: string;
  model: string;
  previousText?: string;
  nextText?: string;
  voiceSettings: VoiceSettings;
}): TtsBody {
  const body: TtsBody = {
    text: input.text,
    model_id: input.model,
    voice_settings: input.voiceSettings,
  };
  if (supportsStitching(input.model)) {
    if (input.previousText) body.previous_text = input.previousText;
    if (input.nextText) body.next_text = input.nextText;
  }
  return body;
}

function parseOverrides(raw: string | undefined): Overrides {
  if (!raw?.trim()) return [];
  return raw
    .split(";")
    .map((pair) => pair.split("=").map((s) => s.trim()))
    .filter((pair) => pair.length === 2 && pair[0] && pair[1]) as Overrides;
}

function applyOverrides(text: string, overrides: Overrides): string {
  let out = text;
  for (const [from, to] of overrides) {
    const escaped = from.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    out = out.replace(new RegExp(`(?<![\\p{L}\\p{N}])${escaped}(?![\\p{L}\\p{N}])`, "giu"), to);
  }
  return out;
}

function estimateDuration(text: string): number {
  const words = text.trim().split(/\s+/).filter(Boolean).length;
  return Math.max(2.5, words / 2.45 + 0.35);
}

function elevenLabsSettings(): VoiceSettings {
  return {
    stability: Number(process.env.ELEVENLABS_STABILITY ?? 0.5),
    similarity_boost: Number(process.env.ELEVENLABS_SIMILARITY ?? 0.75),
    style: Number(process.env.ELEVENLABS_STYLE ?? 0.05),
    speed: Number(process.env.ELEVENLABS_SPEED ?? 1),
    use_speaker_boost: true,
  };
}

function normalizeAlignment(raw: unknown, alignText: string): Alignment {
  if (!raw || typeof raw !== "object") return null;
  const item = raw as {
    characters?: unknown;
    character_start_times_seconds?: unknown;
    character_end_times_seconds?: unknown;
  };
  if (
    !Array.isArray(item.characters) ||
    !Array.isArray(item.character_start_times_seconds) ||
    !Array.isArray(item.character_end_times_seconds)
  ) {
    return null;
  }
  const characters = item.characters.filter((char): char is string => typeof char === "string");
  const starts = item.character_start_times_seconds.map((value) => Number(value));
  const ends = item.character_end_times_seconds.map((value) => Number(value));
  if (
    characters.length !== alignText.length ||
    starts.length !== alignText.length ||
    ends.length !== alignText.length
  ) {
    return null;
  }
  if (starts.some((value) => !Number.isFinite(value)) || ends.some((value) => !Number.isFinite(value))) {
    return null;
  }
  return { characters, starts, ends };
}

/**
 * Synthesises one chapter with the configured provider and caches by content
 * hash. Re-renders / quick fixes never re-bill unchanged chapters.
 *
 * `voice` is snapshotted on the post when it is created, so retries keep the
 * same engine/voice even if the global default changes later.
 */
export async function synthesizeChapter(input: {
  text: string;
  previousText?: string;
  nextText?: string;
  index: number;
  voice?: TtsSettings;
}): Promise<TtsResult> {
  await ensureDirs();

  const choice = input.voice ?? (await readSettings()).tts;
  const isLocal = choice.provider === "local";
  const overrides = parseOverrides(
    process.env.TTS_OVERRIDES?.trim() || process.env.ELEVENLABS_TTS_OVERRIDES,
  );
  const ttsText = applyOverrides(input.text, overrides);

  const elevenVoiceId = process.env.ELEVENLABS_VOICE_ID?.trim() ?? "";
  const elevenModel = process.env.ELEVENLABS_MODEL?.trim() || "eleven_v3";
  const elevenFormat = process.env.ELEVENLABS_OUTPUT_FORMAT?.trim() || "mp3_44100_128";

  const cacheKey = sha256(
    JSON.stringify({
      text: ttsText,
      alignText: input.text,
      provider: choice.provider,
      engine: isLocal ? choice.engine : null,
      voice: isLocal ? choice.voice : elevenVoiceId,
      speed: choice.speed,
      model: isLocal ? null : elevenModel,
      outputFormat: isLocal ? "wav" : elevenFormat,
      settings: isLocal ? null : elevenLabsSettings(),
      mockSeconds: process.env.MOCK_TTS === "1" ? process.env.MOCK_TTS_SECONDS ?? "" : "",
      v: 2,
    }),
  );

  const metaFile = path.join(TTS_CACHE_DIR, `${cacheKey}.json`);
  const cached = await readMeta(metaFile);
  if (cached) return cached;

  const mocked = process.env.MOCK_TTS === "1";
  if (mocked) {
    const cap = Number(process.env.MOCK_TTS_SECONDS ?? 0);
    const durationSec = cap > 0 ? cap : estimateDuration(input.text);
    const file = path.join(TTS_CACHE_DIR, `${cacheKey}.wav`);
    await fs.writeFile(file, silentWavBuffer(durationSec));
    const meta: TtsResult = {
      cacheKey,
      file,
      durationSec,
      alignment: null,
      mocked: true,
    };
    await fs.writeFile(metaFile, JSON.stringify(meta, null, 2), "utf8");
    return meta;
  }

  if (!isLocal) {
    if (!process.env.ELEVENLABS_API_KEY?.trim()) {
      throw new Error(
        "Thiếu ELEVENLABS_API_KEY. Điền key vào .env.local (hoặc đặt MOCK_TTS=1 để chạy thử bằng audio im lặng).",
      );
    }
    if (!elevenVoiceId) {
      throw new Error(
        "Thiếu ELEVENLABS_VOICE_ID. Hãy chọn giọng trong ElevenLabs và dán voice ID vào .env.local.",
      );
    }
    return synthesizeElevenLabs({
      input,
      choice,
      ttsText,
      cacheKey,
      metaFile,
      elevenVoiceId,
      elevenModel,
      elevenFormat,
    });
  }

  return synthesizeLocal({
    input,
    choice,
    ttsText,
    cacheKey,
    metaFile,
  });
}

async function synthesizeLocal(args: {
  input: { text: string; previousText?: string; nextText?: string; index: number };
  choice: TtsSettings;
  ttsText: string;
  cacheKey: string;
  metaFile: string;
}): Promise<TtsResult> {
  const { input, choice, ttsText, cacheKey, metaFile } = args;
  const base = localTtsBase();
  const url = `${base}/tts-with-timestamps`;
  const timeout = Number(process.env.LOCAL_TTS_TIMEOUT_MS ?? 900_000);

  let lastError: Error | null = null;
  for (let attempt = 0; attempt < 3; attempt += 1) {
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({
          engine: choice.engine,
          voice: choice.voice,
          text: ttsText,
          align_text: input.text,
          speed: choice.speed,
          align: true,
        }),
        signal: AbortSignal.timeout(timeout),
      });

      if (!res.ok) {
        const detail = (await res.text()).slice(0, 600);
        const retryable = res.status === 429 || res.status >= 500;
        const error = new Error(`TTS local ${res.status}: ${detail}`);
        if (!retryable) throw new NonRetryableTtsError(error.message);
        lastError = error;
        await sleep(1500 * (attempt + 1));
        continue;
      }

      const json = (await res.json()) as {
        audio_base64?: string;
        durationSec?: number;
        alignment?: unknown;
      };

      if (!json.audio_base64) throw new Error("TTS sidecar không trả về audio_base64.");

      const file = path.join(TTS_CACHE_DIR, `${cacheKey}.wav`);
      await fs.writeFile(file, Buffer.from(json.audio_base64, "base64"));

      const alignment = normalizeAlignment(json.alignment, input.text);
      const durationSec =
        typeof json.durationSec === "number" && json.durationSec > 0
          ? json.durationSec
          : alignment && alignment.ends.length
            ? Math.max(...alignment.ends) + 0.05
            : estimateDuration(input.text);

      const meta: TtsResult = {
        cacheKey,
        file,
        durationSec,
        // The sidecar aligns against the caption, so overrides no longer drop it.
        alignment,
        mocked: false,
      };
      await fs.writeFile(metaFile, JSON.stringify(meta, null, 2), "utf8");
      return meta;
    } catch (error) {
      if (error instanceof NonRetryableTtsError) throw error;
      lastError = error instanceof Error ? error : new Error(String(error));
      if (attempt === 2) break;
      await sleep(1200 * (attempt + 1));
    }
  }

  const hint = `Không gọi được TTS sidecar tại ${base}. Chạy "docker compose up -d tts" (hoặc "npm run tts:serve") rồi thử lại.`;
  if (lastError) {
    if (lastError.message.startsWith("TTS local")) throw lastError;
    throw new Error(`${hint}\nChi tiết: ${lastError.message}`);
  }
  throw new Error(hint);
}

async function synthesizeElevenLabs(args: {
  input: { text: string; previousText?: string; nextText?: string; index: number };
  choice: TtsSettings;
  ttsText: string;
  cacheKey: string;
  metaFile: string;
  elevenVoiceId: string;
  elevenModel: string;
  elevenFormat: string;
}): Promise<TtsResult> {
  const { input, ttsText, cacheKey, metaFile, elevenVoiceId, elevenModel, elevenFormat } = args;
  const apiKey = process.env.ELEVENLABS_API_KEY!.trim();
  const url = `https://api.elevenlabs.io/v1/text-to-speech/${elevenVoiceId}/with-timestamps?output_format=${encodeURIComponent(elevenFormat)}`;

  const body = buildTtsBody({
    text: ttsText,
    model: elevenModel,
    previousText: input.previousText,
    nextText: input.nextText,
    voiceSettings: elevenLabsSettings(),
  });

  let lastError: Error | null = null;
  for (let attempt = 0; attempt < 3; attempt += 1) {
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: {
          "xi-api-key": apiKey,
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(180_000),
      });

      if (!res.ok) {
        const detail = (await res.text()).slice(0, 600);
        const retryable = res.status === 429 || res.status >= 500;
        const error = new Error(`ElevenLabs ${res.status}: ${detail}`);
        if (!retryable) throw new NonRetryableTtsError(error.message);
        lastError = error;
        await sleep(1500 * (attempt + 1));
        continue;
      }

      const json = (await res.json()) as {
        audio_base64?: string;
        alignment?: {
          characters: string[];
          character_start_times_seconds: number[];
          character_end_times_seconds: number[];
        } | null;
      };

      if (!json.audio_base64) throw new Error("ElevenLabs không trả về audio_base64.");

      const ext = elevenFormat.startsWith("mp3")
        ? "mp3"
        : elevenFormat.startsWith("wav")
          ? "wav"
          : "audio";
      const file = path.join(TTS_CACHE_DIR, `${cacheKey}.${ext}`);
      await fs.writeFile(file, Buffer.from(json.audio_base64, "base64"));

      const alignment: Alignment = json.alignment
        ? {
            characters: json.alignment.characters,
            starts: json.alignment.character_start_times_seconds,
            ends: json.alignment.character_end_times_seconds,
          }
        : null;

      const durationSec =
        alignment && alignment.ends.length
          ? Math.max(...alignment.ends) + 0.05
          : estimateDuration(input.text);

      const meta: TtsResult = {
        cacheKey,
        file,
        durationSec,
        // Alignment indexes the raw TTS text; only usable when no override ran.
        alignment: ttsText === input.text ? alignment : null,
        mocked: false,
      };
      await fs.writeFile(metaFile, JSON.stringify(meta, null, 2), "utf8");
      return meta;
    } catch (error) {
      if (error instanceof NonRetryableTtsError) throw error;
      lastError = error instanceof Error ? error : new Error(String(error));
      if (attempt === 2) break;
      await sleep(1200 * (attempt + 1));
    }
  }

  throw lastError ?? new Error("Không gọi được ElevenLabs.");
}

async function readMeta(metaFile: string): Promise<TtsResult | null> {
  try {
    const raw = JSON.parse(await fs.readFile(metaFile, "utf8")) as TtsResult;
    await fs.access(raw.file);
    return raw;
  } catch {
    return null;
  }
}

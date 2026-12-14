import { spawn } from "node:child_process";
import fs from "node:fs/promises";
import path from "node:path";
import { createRequire } from "node:module";
import { getVideoMetadata } from "@remotion/renderer";
import { decode as decodeJpeg } from "jpeg-js";
import { localTtsBase } from "../tts/catalog";
import { nowIso } from "../core/util";
import { getSample, safeSamplePath, SAMPLES_DIR, saveSample } from "./samples";
import type { SampleRecord } from "./schema";
import { analyzeFrames } from "./vision";

const require = createRequire(import.meta.url);

function ffmpegBinary(): string {
  const candidates =
    process.platform === "win32"
      ? ["@remotion/compositor-win32-x64-msvc"]
      : process.platform === "darwin"
        ? ["@remotion/compositor-darwin-arm64", "@remotion/compositor-darwin-x64"]
        : ["@remotion/compositor-linux-x64-gnu", "@remotion/compositor-linux-arm64-gnu"];
  for (const pkg of candidates) {
    try {
      const entry = require.resolve(pkg);
      const binary = path.join(path.dirname(entry), process.platform === "win32" ? "ffmpeg.exe" : "ffmpeg");
      return binary;
    } catch {
      /* try next package */
    }
  }
  return "ffmpeg";
}

function run(command: string, args: string[], timeoutMs = 120_000): Promise<Buffer> {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { windowsHide: true });
    const chunks: Buffer[] = [];
    const errors: Buffer[] = [];
    const timer = setTimeout(() => {
      child.kill();
      reject(new Error(`${command} quá thời gian.`));
    }, timeoutMs);
    child.stdout.on("data", (chunk) => chunks.push(Buffer.from(chunk)));
    child.stderr.on("data", (chunk) => errors.push(Buffer.from(chunk)));
    child.on("error", (error) => {
      clearTimeout(timer);
      reject(error);
    });
    child.on("close", (code) => {
      clearTimeout(timer);
      if (code === 0) resolve(Buffer.concat(chunks));
      else reject(new Error(`${command} mã ${code}: ${Buffer.concat(errors).toString("utf8").slice(-500)}`));
    });
  });
}

function frameTimes(durationSec: number): number[] {
  const fractions = [0.1, 0.25, 0.4, 0.55, 0.7, 0.85];
  return fractions.map((fraction) => Math.max(0.1, Math.min(durationSec - 0.2, durationSec * fraction)));
}

async function extractFrame(input: string, atSec: number, output: string): Promise<void> {
  await run(ffmpegBinary(), [
    "-hide_banner",
    "-loglevel",
    "error",
    "-ss",
    atSec.toFixed(3),
    "-i",
    input,
    "-frames:v",
    "1",
    "-vf",
    "scale=360:-2",
    "-q:v",
    "3",
    "-y",
    output,
  ]);
}

async function paletteFromFrame(file: string, top = 6): Promise<string[]> {
  const image = decodeJpeg(await fs.readFile(file), { useTArray: true });
  const counts = new Map<number, number>();
  const pixels = image.width * image.height;
  const step = Math.max(1, Math.floor(pixels / 5000));
  for (let pixel = 0; pixel < pixels; pixel += step) {
    const offset = pixel * 4;
    const key =
      ((image.data[offset] >> 3) << 10) |
      ((image.data[offset + 1] >> 3) << 5) |
      (image.data[offset + 2] >> 3);
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, top)
    .map(([key]) => {
      const r = (((key >> 10) & 0x1f) << 3) | 4;
      const g = (((key >> 5) & 0x1f) << 3) | 4;
      const b = ((key & 0x1f) << 3) | 4;
      return `#${[r, g, b].map((value) => value.toString(16).padStart(2, "0")).join("")}`;
    });
}

type TranscriptResponse = {
  text?: string;
  words?: Array<{ text: string; start: number; end: number }>;
  segments?: Array<{ text: string; start: number; end: number }>;
  aligner?: { error?: string };
};

async function transcribeAudio(wavFile: string): Promise<TranscriptResponse> {
  const audio = await fs.readFile(wavFile);
  if (audio.length > 45_000_000) {
    throw new Error("Audio quá lớn để gửi sang sidecar (giới hạn 45MB).");
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 240_000);
  try {
    const response = await fetch(`${localTtsBase()}/transcribe`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ audioBase64: audio.toString("base64"), language: "vi" }),
      signal: controller.signal,
    });
    if (!response.ok) {
      throw new Error(`Sidecar /transcribe trả ${response.status}: ${(await response.text()).slice(0, 200)}`);
    }
    return (await response.json()) as TranscriptResponse;
  } finally {
    clearTimeout(timer);
  }
}

function speechStats(words: Array<{ start: number; end: number }>): {
  wordCount: number;
  speechRateWpm?: number;
  pauseCount: number;
  estimatedChapters?: number;
} {
  if (!words.length) return { wordCount: 0, pauseCount: 0 };
  const sorted = [...words].sort((a, b) => a.start - b.start);
  const first = sorted[0].start;
  const last = sorted[sorted.length - 1].end;
  const speechSec = Math.max(0.1, last - first);
  const pauses: number[] = [];
  for (let i = 1; i < sorted.length; i += 1) {
    const gap = sorted[i].start - sorted[i - 1].end;
    if (gap >= 0.6) pauses.push(gap);
  }
  const chapterPauses = pauses.filter((gap) => gap >= 0.9).length;
  return {
    wordCount: sorted.length,
    speechRateWpm: Math.round((sorted.length / speechSec) * 60),
    pauseCount: pauses.length,
    estimatedChapters: Math.min(20, Math.max(2, chapterPauses + 1)),
  };
}

/**
 * Downloads nothing: analyses the local sample, writes frames + a compact
 * analysis record, and leaves the original video untouched.
 */
export async function analyzeSample(sampleId: string, force = false): Promise<SampleRecord> {
  const sample = await getSample(sampleId);
  if (!sample) throw new Error(`Không tìm thấy mẫu ${sampleId}.`);
  if (sample.status === "ready" && sample.analysis && !force) return sample;
  const input = safeSamplePath(sample);
  if (!input) throw new Error("Đường dẫn video mẫu không hợp lệ.");

  const working = path.join(SAMPLES_DIR, sample.id);
  const framesDir = path.join(working, "frames");
  await fs.mkdir(framesDir, { recursive: true });
  await saveSample({ ...sample, status: "processing", error: undefined });

  const warnings: string[] = [];
  try {
    const tech = await getVideoMetadata(input);
    const durationSec = tech.durationInSeconds ?? 0;
    if (!durationSec) throw new Error("Không đọc được thời lượng video.");
    const stat = await fs.stat(input);
    const bitrate = Math.round((stat.size * 8) / durationSec);
    const times = frameTimes(durationSec);
    const frames: Array<{ atSec: number; file: string }> = [];
    const paletteCounts = new Map<string, number>();

    for (let index = 0; index < times.length; index += 1) {
      const file = path.join(framesDir, `${index + 1}.jpg`);
      await extractFrame(input, times[index], file);
      frames.push({ atSec: times[index], file });
      try {
        for (const color of await paletteFromFrame(file)) {
          paletteCounts.set(color, (paletteCounts.get(color) ?? 0) + 1);
        }
      } catch {
        warnings.push(`Không lấy được palette ở ${times[index].toFixed(1)}s.`);
      }
    }

    const palette = [...paletteCounts.entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, 8)
      .map(([color]) => color);

    let transcript: TranscriptResponse | null = null;
    const audioFile = path.join(working, "audio.wav");
    try {
      await run(ffmpegBinary(), [
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        input,
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        "-y",
        audioFile,
      ]);
      transcript = await transcribeAudio(audioFile);
      if (!transcript.words?.length) {
        warnings.push(
          transcript.aligner?.error
            ? `Không nhận dạng được lời thoại: ${transcript.aligner.error}`
            : "Không nhận dạng được lời thoại trong video mẫu.",
        );
      }
    } catch (error) {
      warnings.push(
        `Không trích được transcript: ${error instanceof Error ? error.message : String(error)}`,
      );
    }

    const stats = speechStats(transcript?.words ?? []);
    const estimatedChapters =
      stats.estimatedChapters && stats.estimatedChapters >= 4
        ? stats.estimatedChapters
        : undefined;
    if (transcript?.words?.length && !estimatedChapters) {
      warnings.push(
        "Không ước lượng được số nhịp từ khoảng lặng (video cắt cứng, nói liên tục); giữ cấu trúc hiện tại.",
      );
    }
    const transcriptExcerpt = (transcript?.text ?? "").replace(/\s+/g, " ").slice(0, 1800);
    const vision = await analyzeFrames({
      frames,
      tech: {
        durationSec,
        width: tech.width,
        height: tech.height,
        fps: tech.fps,
        bitrate,
        audioCodec: tech.audioCodec ?? undefined,
      },
      transcriptExcerpt,
    });
    warnings.push(...vision.warnings);

    const ready: SampleRecord = {
      ...sample,
      status: "ready",
      error: undefined,
      analysis: {
        durationSec,
        width: tech.width,
        height: tech.height,
        fps: tech.fps,
        videoCodec: tech.codec,
        audioCodec: tech.audioCodec ?? undefined,
        bitrate,
        wordCount: stats.wordCount || undefined,
        speechRateWpm: stats.speechRateWpm,
        pauseCount: stats.pauseCount,
        estimatedChapters,
        palette,
        visualNotes: vision.notes,
        transcriptExcerpt: transcriptExcerpt || undefined,
        warnings,
      },
    };
    await saveSample(ready);
    return ready;
  } catch (error) {
    const failed: SampleRecord = {
      ...sample,
      status: "failed",
      error: error instanceof Error ? error.message : String(error),
      analysis: undefined,
    };
    await saveSample(failed);
    throw error;
  } finally {
    await fs.rm(path.join(working, "audio.wav"), { force: true }).catch(() => undefined);
  }
}

/** Ensures the sample is analysed before the format agent runs. */
export async function ensureSampleAnalysis(sampleId: string): Promise<SampleRecord> {
  const sample = await getSample(sampleId);
  if (!sample) throw new Error(`Không tìm thấy mẫu ${sampleId}.`);
  if (sample.status === "ready" && sample.analysis) return sample;
  return analyzeSample(sampleId);
}

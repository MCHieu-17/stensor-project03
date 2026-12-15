import { spawn } from "node:child_process";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { getVideoMetadata } from "@remotion/renderer";
import { decode as decodeJpeg } from "jpeg-js";
import type { Json, TaskContext } from "./tasks";
import { TaskFailure } from "./tasks";

const require = createRequire(import.meta.url);

/** ffmpeg shipped inside Remotion's compositor package; falls back to a system binary. */
export function ffmpegBinary(): string {
  const packages =
    process.platform === "win32"
      ? ["@remotion/compositor-win32-x64-msvc"]
      : process.platform === "darwin"
        ? ["@remotion/compositor-darwin-arm64", "@remotion/compositor-darwin-x64"]
        : ["@remotion/compositor-linux-x64-gnu", "@remotion/compositor-linux-arm64-gnu"];
  for (const name of packages) {
    try {
      return path.join(path.dirname(require.resolve(name)), process.platform === "win32" ? "ffmpeg.exe" : "ffmpeg");
    } catch {
      /* try the next one */
    }
  }
  return "ffmpeg";
}

function run(args: string[], signal: AbortSignal, timeoutMs = 120_000): Promise<void> {
  return new Promise((resolve, reject) => {
    const child = spawn(ffmpegBinary(), ["-hide_banner", "-loglevel", "error", ...args], { windowsHide: true });
    const errors: Buffer[] = [];
    const kill = () => child.kill();
    signal.addEventListener("abort", kill, { once: true });
    const timer = setTimeout(() => {
      child.kill();
      reject(new Error("ffmpeg quá thời gian."));
    }, timeoutMs);
    child.stderr.on("data", (chunk) => errors.push(Buffer.from(chunk)));
    child.on("error", (error) => {
      clearTimeout(timer);
      reject(error);
    });
    child.on("close", (code) => {
      clearTimeout(timer);
      signal.removeEventListener("abort", kill);
      if (code === 0) resolve();
      else reject(new Error(`ffmpeg mã ${code}: ${Buffer.concat(errors).toString("utf8").slice(-400)}`));
    });
  });
}

/** Mean absolute luma difference between two same-size frames, 0..1. */
export function frameDiff(a: Uint8Array, b: Uint8Array): number {
  const n = Math.min(a.length, b.length);
  if (!n) return 0;
  let sum = 0;
  for (let i = 0; i < n; i++) sum += Math.abs(a[i] - b[i]);
  return sum / n / 255;
}

/** Seconds of hard cuts: where consecutive sampled frames differ by more than ``threshold``. */
export function cutsFromDiffs(
  diffs: number[],
  fps: number,
  threshold = 0.16,
  limit = 200,
  mergeWithinSec = 0.7,
): number[] {
  const out: number[] = [];
  diffs.forEach((diff, i) => {
    if (diff <= threshold || out.length >= limit) return;
    const at = Math.round(((i + 1) / fps) * 100) / 100;
    // a transition animation spans several frames: keep only its first
    if (out.length === 0 || at - out[out.length - 1] > mergeWithinSec) out.push(at);
  });
  return out;
}

function lumaOf(file: Uint8Array): Uint8Array {
  const image = decodeJpeg(file, { useTArray: true });
  const gray = new Uint8Array(image.width * image.height);
  for (let i = 0; i < gray.length; i++) {
    const o = i * 4;
    gray[i] = (image.data[o] * 299 + image.data[o + 1] * 587 + image.data[o + 2] * 114) / 1000;
  }
  return gray;
}

/**
 * Rhythm of a sample (hard cuts), measured instead of guessed by a model. Remotion's bundled ffmpeg
 * has no ``select``/``rawvideo``, so tiny JPEGs are written and compared here.
 */
export async function sceneCuts(source: string, durationSec: number, signal: AbortSignal): Promise<number[]> {
  const fps = durationSec > 300 ? 3 : 6;
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), "cuts-"));
  try {
    await run(["-i", source, "-an", "-r", String(fps), "-vf", "scale=48:80", "-q:v", "6", "-y", path.join(dir, "%05d.jpg")], signal, 180_000);
    const files = (await fs.readdir(dir)).filter((f) => f.endsWith(".jpg")).sort();
    const diffs: number[] = [];
    let previous: Uint8Array | null = null;
    for (const name of files) {
      const luma = lumaOf(await fs.readFile(path.join(dir, name)));
      if (previous) diffs.push(frameDiff(previous, luma));
      previous = luma;
    }
    return cutsFromDiffs(diffs, fps);
  } finally {
    await fs.rm(dir, { recursive: true, force: true });
  }
}

export function frameTimes(durationSec: number, count: number): number[] {
  const first = 0.1;
  const last = 0.85;
  return Array.from({ length: count }, (_, i) => {
    const fraction = count === 1 ? 0.4 : first + ((last - first) * i) / (count - 1);
    return Math.max(0.1, Math.min(durationSec - 0.2, durationSec * fraction));
  });
}

/** Dominant colours of a JPEG, quantised to 5 bits per channel. */
export function paletteFromJpeg(data: Uint8Array, top = 6): string[] {
  const image = decodeJpeg(data, { useTArray: true });
  const counts = new Map<number, number>();
  const pixels = image.width * image.height;
  const step = Math.max(1, Math.floor(pixels / 5000));
  for (let pixel = 0; pixel < pixels; pixel += step) {
    const o = pixel * 4;
    const key = ((image.data[o] >> 3) << 10) | ((image.data[o + 1] >> 3) << 5) | (image.data[o + 2] >> 3);
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, top)
    .map(([key]) => {
      const rgb = [(((key >> 10) & 0x1f) << 3) | 4, (((key >> 5) & 0x1f) << 3) | 4, ((key & 0x1f) << 3) | 4];
      return `#${rgb.map((v) => v.toString(16).padStart(2, "0")).join("")}`;
    });
}

export async function inspectMedia(
  ctx: TaskContext,
  input: { file: string; frames_dir: string; audio_file?: string | null; frame_count: number },
): Promise<Json> {
  const source = ctx.storage.resolve(input.file);
  const framesDir = ctx.storage.resolve(input.frames_dir);
  await fs.mkdir(framesDir, { recursive: true });
  const warnings: string[] = [];

  const tech = await getVideoMetadata(source).catch((error: Error) => {
    throw new TaskFailure("unreadable_media", `Không đọc được video: ${error.message}`);
  });
  const durationSec = tech.durationInSeconds ?? 0;
  if (!durationSec) throw new TaskFailure("unreadable_media", "Không đọc được thời lượng video.");
  const { size } = await fs.stat(source);

  const frames: Array<{ at_sec: number; file: string }> = [];
  const palette = new Map<string, number>();
  const times = frameTimes(durationSec, input.frame_count);
  for (const [index, at] of times.entries()) {
    const file = path.join(framesDir, `${index + 1}.jpg`);
    await run(["-ss", at.toFixed(3), "-i", source, "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "3", "-y", file], ctx.signal);
    frames.push({ at_sec: at, file: ctx.storage.relative(file) });
    try {
      for (const color of paletteFromJpeg(await fs.readFile(file))) palette.set(color, (palette.get(color) ?? 0) + 1);
    } catch {
      warnings.push(`Không lấy được palette ở ${at.toFixed(1)}s.`);
    }
    ctx.progress((index + 1) / (times.length + 1), "Đang trích frame");
  }

  let cuts: number[] = [];
  try {
    cuts = await sceneCuts(source, durationSec, ctx.signal);
  } catch (error) {
    warnings.push(`Không đo được nhịp cắt cảnh: ${error instanceof Error ? error.message : String(error)}`);
  }

  let audioFile: string | null = null;
  if (input.audio_file) {
    const target = await ctx.storage.output(input.audio_file);
    try {
      await run(["-i", source, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", "-y", target], ctx.signal, 240_000);
      audioFile = input.audio_file;
    } catch (error) {
      warnings.push(`Không trích được audio: ${error instanceof Error ? error.message : String(error)}`);
    }
  }

  return {
    tech: {
      duration_sec: durationSec,
      width: tech.width,
      height: tech.height,
      fps: tech.fps ?? 0,
      video_codec: tech.codec,
      audio_codec: tech.audioCodec ?? null,
      bitrate: Math.round((size * 8) / durationSec),
      size_bytes: size,
    },
    frames,
    palette: [...palette.entries()].sort((a, b) => b[1] - a[1]).slice(0, 8).map(([color]) => color),
    scene_cuts: cuts,
    audio_file: audioFile,
    warnings,
  };
}

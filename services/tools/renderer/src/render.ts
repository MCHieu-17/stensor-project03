import { bundle } from "@remotion/bundler";
import { makeCancelSignal, renderMedia, renderStill as remotionStill, selectComposition } from "@remotion/renderer";
import render from "../config/render-v1.json" with { type: "json" };
import type { ExplainerProps as WireProps } from "../../../../packages/contracts/generated/types";
import { MEASURE_MARKER } from "../remotion/measure-marker";
import type { ExplainerProps } from "../remotion/types";
import { config } from "./config";
import type { FileServer } from "./files";
import type { Storage } from "./storage";
import type { Json, TaskContext } from "./tasks";

const CHROMIUM = { disableWebSecurity: true, flags: { "no-sandbox": true } } as never;
let bundlePromise: Promise<string> | null = null;

/** The webpack bundle is built once per process (~10 s) and reused by every task. */
export function getBundle(): Promise<string> {
  bundlePromise ??= bundle({ entryPoint: config.remotionEntry }).catch((error) => {
    bundlePromise = null;
    throw error;
  });
  return bundlePromise;
}

const isUrl = (value: string) => /^https?:\/\//.test(value);

/** Audio/bgm arrive as storage-relative paths; the browser needs URLs of our file server. */
export function resolveProps(wire: WireProps, base: string): ExplainerProps {
  const url = (path: string) => (isUrl(path) ? path : `${base}/storage/${path.replace(/^\/+/, "")}`);
  return {
    ...wire,
    mediaBase: base,
    bgmVolume: wire.bgmVolume ?? 0.09,
    bgmSrc: wire.bgmSrc ? url(wire.bgmSrc) : null,
    format: wire.format ?? undefined,
    bgmDuck: wire.bgmDuck ?? 1,
    bgmFadeSec: wire.bgmFadeSec ?? 1,
    sfx: (wire.sfx ?? []).map((cue) => ({ ...cue, src: url(cue.src) })),
    chapters: wire.chapters.map((chapter) => ({
      ...chapter,
      audioSrc: chapter.audioSrc ? url(chapter.audioSrc) : "",
      segments: (chapter.segments ?? []).map((segment) => ({ ...segment, audioSrc: url(segment.audioSrc) })),
    })),
  };
}

interface Deps {
  storage: Storage;
  files: FileServer;
}

export async function renderVideo(
  ctx: TaskContext,
  input: { props: unknown; output_file: string; concurrency?: number | null },
  { storage, files }: Deps,
): Promise<Json> {
  const props = resolveProps(input.props as WireProps, files.base);
  const outputLocation = await storage.output(input.output_file);
  const { cancelSignal, cancel } = makeCancelSignal();
  ctx.signal.addEventListener("abort", () => cancel(), { once: true });

  ctx.progress(0.02, "Đang chuẩn bị bundle");
  const serveUrl = await getBundle();
  const composition = await selectComposition({
    serveUrl,
    id: "Explainer",
    inputProps: props,
    timeoutInMilliseconds: 180_000,
    chromiumOptions: CHROMIUM,
  });

  await renderMedia({
    composition,
    serveUrl,
    codec: render.export.codec as "h264",
    outputLocation,
    inputProps: props,
    crf: render.export.crf,
    audioBitrate: render.export.audioBitrate as `${number}k`,
    audioCodec: "aac",
    imageFormat: render.export.imageFormat as "jpeg",
    jpegQuality: render.export.jpegQuality,
    concurrency: input.concurrency ?? config.renderConcurrency,
    overwrite: true,
    logLevel: "warn",
    timeoutInMilliseconds: 120_000,
    cancelSignal,
    chromiumOptions: CHROMIUM,
    onProgress: ({ progress }) => ctx.progress(0.05 + progress * 0.95, "Đang dựng hình"),
  });

  return {
    file: input.output_file,
    duration_sec: composition.durationInFrames / composition.fps,
    frames: composition.durationInFrames,
  };
}

export async function renderStill(
  ctx: TaskContext,
  input: { props: unknown; output_file: string; frame: number; measure?: boolean; scale?: number },
  { storage, files }: Deps,
): Promise<Json> {
  const props = { ...resolveProps(input.props as WireProps, files.base), measure: Boolean(input.measure) };
  const output = await storage.output(input.output_file);
  const serveUrl = await getBundle();
  const composition = await selectComposition({
    serveUrl,
    id: "Explainer",
    inputProps: props,
    timeoutInMilliseconds: 180_000,
    chromiumOptions: CHROMIUM,
  });
  let overflow: unknown[] = [];
  await remotionStill({
    composition,
    serveUrl,
    output,
    frame: Math.min(input.frame, composition.durationInFrames - 1),
    inputProps: props,
    imageFormat: "jpeg",
    jpegQuality: 90,
    scale: input.scale ?? 1,
    logLevel: "warn",
    timeoutInMilliseconds: 120_000,
    chromiumOptions: CHROMIUM,
    onBrowserLog: (log) => {
      if (!log.text.startsWith(MEASURE_MARKER)) return;
      try {
        overflow = JSON.parse(log.text.slice(MEASURE_MARKER.length));
      } catch {
        /* a malformed report is not worth failing the still */
      }
    },
  });
  ctx.progress(1);
  return { file: input.output_file, overflow } as Json;
}

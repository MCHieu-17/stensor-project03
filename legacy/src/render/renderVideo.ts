import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderMedia, renderStill, selectComposition, type CancelSignal } from "@remotion/renderer";
import type { ExplainerProps } from "../video/spec";
import { ROOT } from "../core/store";

let bundlePromise: Promise<string> | null = null;

export function getBundle(): Promise<string> {
  if (!bundlePromise) {
    bundlePromise = bundle({
      entryPoint: path.join(ROOT, "remotion", "index.ts"),
      onProgress: (progress) => {
        if (progress % 25 === 0) console.log(`[bundle] ${progress}%`);
      },
    });
  }
  return bundlePromise;
}

function defaultConcurrency(): number {
  const raw = Number(process.env.RENDER_CONCURRENCY ?? 4);
  return Number.isFinite(raw) && raw > 0 ? Math.floor(raw) : 4;
}

export async function renderExplainerVideo(options: {
  props: ExplainerProps;
  outputFile: string;
  onProgress?: (progress: number) => void;
  cancelSignal?: CancelSignal;
  concurrency?: number;
}): Promise<void> {
  const serveUrl = await getBundle();
  const composition = await selectComposition({
    serveUrl,
    id: "Explainer",
    inputProps: options.props,
    timeoutInMilliseconds: 180_000,
  });

  await renderMedia({
    composition,
    serveUrl,
    codec: "h264",
    outputLocation: options.outputFile,
    inputProps: options.props,
    crf: 20,
    audioBitrate: "192k",
    audioCodec: "aac",
    imageFormat: "jpeg",
    jpegQuality: 92,
    concurrency:
      options.concurrency && options.concurrency > 0
        ? Math.floor(options.concurrency)
        : defaultConcurrency(),
    overwrite: true,
    logLevel: "warn",
    timeoutInMilliseconds: 120_000,
    cancelSignal: options.cancelSignal,
    chromiumOptions: { disableWebSecurity: true, flags: { "no-sandbox": true } },
    onProgress: ({ progress }) => options.onProgress?.(progress),
  });
}

export async function renderExplainerStill(options: {
  props: ExplainerProps;
  outputFile: string;
  frame: number;
}): Promise<void> {
  const serveUrl = await getBundle();
  const composition = await selectComposition({
    serveUrl,
    id: "Explainer",
    inputProps: options.props,
    timeoutInMilliseconds: 180_000,
  });

  await renderStill({
    composition,
    serveUrl,
    output: options.outputFile,
    frame: options.frame,
    inputProps: options.props,
    imageFormat: "jpeg",
    jpegQuality: 90,
    logLevel: "warn",
    timeoutInMilliseconds: 120_000,
    chromiumOptions: { disableWebSecurity: true, flags: { "no-sandbox": true } },
  });
}

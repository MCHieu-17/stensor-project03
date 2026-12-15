import { z } from "zod";
import { config } from "./config";
import type { FileServer } from "./files";
import { inspectMedia } from "./inspect";
import { renderStill, renderVideo } from "./render";
import type { Storage } from "./storage";
import type { Capability } from "./tasks";

const props = z.object({ chapters: z.array(z.looseObject({})) }).loose();

const renderVideoInput = z.object({
  props,
  output_file: z.string().min(1),
  concurrency: z.number().int().min(1).max(32).nullish(),
});
const renderStillInput = z.object({
  scale: z.number().min(0.2).max(1).optional(), // a smaller picture for a model to look at
  props,
  output_file: z.string().min(1),
  frame: z.number().int().min(0).default(0),
  measure: z.boolean().default(false),
});
const inspectInput = z.object({
  file: z.string().min(1),
  frames_dir: z.string().min(1),
  audio_file: z.string().nullish(),
  frame_count: z.number().int().min(1).max(12).default(6),
  motion_strips: z.number().int().min(0).max(10).default(6),
});

export function capabilities(deps: { storage: Storage; files: FileServer }): Map<string, Capability<any>> {
  const list: Capability<any>[] = [
    {
      name: "tools.render.video",
      description: "Render an Explainer composition to an H.264 mp4 (1080x1920).",
      maxConcurrency: config.maxParallelRenders,
      input: renderVideoInput,
      handler: (ctx, input) => renderVideo(ctx, input, deps),
    },
    {
      name: "tools.render.still",
      description: "Render one frame of an Explainer composition to a JPEG; with measure, also report text that overflows its box.",
      maxConcurrency: config.maxParallelRenders,
      input: renderStillInput,
      handler: (ctx, input) => renderStill(ctx, input, deps),
    },
    {
      name: "tools.media.inspect",
      description: "Probe a video, sample frames + palette, optionally extract 16 kHz mono audio.",
      maxConcurrency: 2,
      input: inspectInput,
      handler: (ctx, input) => inspectMedia(ctx, input),
    },
  ];
  return new Map(list.map((cap) => [cap.name, cap]));
}

import format from "../../docs/format.json";
import type { ExplainerProps, RenderChapter, VideoSpec } from "./spec";
import type { Alignment } from "./timing";
import { buildWordTimings } from "./timing";

const T = format.timing;
const FPS = format.canvas.fps;

export type ChapterAudioInput = {
  url: string;
  durationSec: number;
  alignment?: Alignment;
};

export function buildExplainerProps(input: {
  spec: VideoSpec;
  audio: ChapterAudioInput[];
  mediaBase: string;
  bgmSrc?: string | null;
  brand?: string;
}): ExplainerProps {
  let cursor = 0;
  const chapters: RenderChapter[] = input.spec.chapters.map((chapter, index) => {
    const audio = input.audio[index];
    const audioDuration = Math.max(1, audio?.durationSec ?? 3);
    const totalSec = T.leadSec + audioDuration + T.tailSec;
    const leadFrames = Math.round(T.leadSec * FPS);
    const durationInFrames = Math.max(24, Math.round(totalSec * FPS));
    const startFrame = cursor;
    cursor += durationInFrames;

    return {
      label: chapter.label,
      narration: chapter.narration,
      caption: chapter.caption,
      highlights: chapter.highlights,
      source: chapter.source,
      scene: chapter.scene,
      audioSrc: audio?.url ?? "",
      audioDurationSec: audioDuration,
      startFrame,
      durationInFrames,
      leadFrames,
      words: buildWordTimings(
        chapter.caption,
        chapter.highlights,
        audio?.alignment ?? null,
        audioDuration,
      ),
    };
  });

  return {
    title: input.spec.title,
    brand: input.brand ?? format.brand.wordmark,
    chapters,
    bgmSrc: input.bgmSrc ?? null,
    bgmVolume: Number(process.env.BGM_VOLUME ?? 0.09),
    mediaBase: input.mediaBase,
  };
}

export function totalFrames(props: ExplainerProps): number {
  return props.chapters.reduce((sum, chapter) => sum + chapter.durationInFrames, 0);
}

export function totalSeconds(props: ExplainerProps): number {
  return totalFrames(props) / FPS;
}

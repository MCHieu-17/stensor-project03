/** Background-music mix: duck under the voice, fade at both ends. Pure, so it is unit-tested. */
import type { RenderChapter } from "./types";

export type FrameRange = [start: number, end: number];

const RAMP_FRAMES = 9;
const MERGE_GAP_FRAMES = 15; // a breath between sentences is not a reason for the music to pump

/** When somebody speaks, in composition frames: one range per sentence (or per chapter clip). */
export function speechRanges(chapters: RenderChapter[], fps: number): FrameRange[] {
  const raw: FrameRange[] = [];
  for (const chapter of chapters) {
    const base = chapter.startFrame + chapter.leadFrames;
    if (chapter.segments?.length) {
      for (const seg of chapter.segments) {
        const start = base + Math.round(seg.startSec * fps);
        raw.push([start, start + Math.round(seg.durationSec * fps)]);
      }
    } else if (chapter.audioSrc) {
      raw.push([base, base + Math.round(chapter.audioDurationSec * fps)]);
    }
  }
  raw.sort((a, b) => a[0] - b[0]);
  const merged: FrameRange[] = [];
  for (const range of raw) {
    const last = merged[merged.length - 1];
    if (last && range[0] - last[1] <= MERGE_GAP_FRAMES) last[1] = Math.max(last[1], range[1]);
    else merged.push([range[0], range[1]]);
  }
  return merged;
}

/** 1 away from speech, `duckTo` under it, a short ramp in between. */
export function duckGain(frame: number, ranges: FrameRange[], duckTo: number): number {
  if (duckTo >= 1) return 1;
  let gain = 1;
  for (const [start, end] of ranges) {
    const distance = frame < start ? start - frame : frame > end ? frame - end : 0;
    gain = Math.min(gain, distance >= RAMP_FRAMES ? 1 : duckTo + (1 - duckTo) * (distance / RAMP_FRAMES));
  }
  return gain;
}

export function bgmVolume(
  frame: number,
  totalFrames: number,
  base: number,
  duckTo: number,
  ranges: FrameRange[],
  fadeFrames: number,
): number {
  const fadeIn = fadeFrames > 0 ? Math.min(1, frame / fadeFrames) : 1;
  const fadeOut = fadeFrames > 0 ? Math.min(1, Math.max(0, (totalFrames - frame) / (fadeFrames * 1.5))) : 1;
  return Math.max(0, base * duckGain(frame, ranges, duckTo) * fadeIn * fadeOut);
}

/** Which sentence is on screen: the last one that has started (the first one before any starts). */
export function activeSegment(chapter: RenderChapter, frame: number, fps: number): number {
  const segments = chapter.segments ?? [];
  const t = (frame - chapter.leadFrames) / fps;
  let active = 0;
  segments.forEach((seg, index) => {
    if (seg.startSec <= t + 0.02) active = index;
  });
  return active;
}

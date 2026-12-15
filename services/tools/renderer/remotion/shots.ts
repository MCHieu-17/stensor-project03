/** Where each shot of a chapter starts and ends, and when a spoken phrase lands. Pure, so it is unit-tested. */
import type { RenderChapter, RenderShot } from "./types";

export type ShotWindow = {
  shot: RenderShot;
  /** chapter-relative frames: the shot is "current" from `start` until `end` (exclusive) */
  start: number;
  end: number;
  /** frames the shot stays on screen after `end` so the next one can transition over it */
  overlap: number;
};

/** The chapter's shots in order; a chapter without any (older specs) is one shot lasting the whole chapter. */
export function shotsOf(chapter: RenderChapter): RenderShot[] {
  const shots = [...(chapter.shots ?? [])].sort((a, b) => a.startFrame - b.startFrame);
  if (!shots.length) return [{ startFrame: 0, scene: chapter.scene, cues: [] }];
  return shots[0].startFrame === 0 ? shots : [{ startFrame: 0, scene: chapter.scene, cues: [] }, ...shots];
}

export function shotWindows(chapter: RenderChapter, transitionFrames: number): ShotWindow[] {
  const shots = shotsOf(chapter);
  return shots.map((shot, i) => {
    const next = shots[i + 1];
    const end = next ? Math.min(next.startFrame, chapter.durationInFrames) : chapter.durationInFrames;
    return { shot, start: Math.min(shot.startFrame, end), end, overlap: next ? transitionFrames : 0 };
  });
}

/** Chapter-relative frame at which ``phrase`` starts being spoken, or null when the caption does not contain it. */
export function phraseStartFrame(chapter: RenderChapter, phrase: string, fps: number): number | null {
  const needle = phrase.toLowerCase().trim();
  if (!needle) return null;
  const at = chapter.caption.toLowerCase().indexOf(needle);
  if (at < 0) return null;
  const word = chapter.words.find((w) => w.charStart >= at) ?? chapter.words[chapter.words.length - 1];
  return word ? chapter.leadFrames + Math.round(word.start * fps) : null;
}

import assert from "node:assert/strict";
import { test } from "node:test";
import { activeSegment, bgmVolume, duckGain, speechRanges } from "../remotion/duck";
import type { RenderChapter } from "../remotion/types";

const FPS = 30;

function chapter(startFrame: number, segments: Array<[number, number]>, lead = 6): RenderChapter {
  return {
    startFrame,
    leadFrames: lead,
    audioSrc: "",
    audioDurationSec: 0,
    segments: segments.map(([startSec, durationSec], i) => ({ text: `s${i}`, audioSrc: `a${i}.wav`, startSec, durationSec, charStart: i * 10 })),
  } as unknown as RenderChapter;
}

test("speech ranges follow each sentence and close breaths between them", () => {
  // two sentences 0.2 s apart → one range; the next chapter is far away → its own range
  const ranges = speechRanges([chapter(0, [[0, 2], [2.2, 1]]), chapter(300, [[0, 1]])], FPS);
  assert.deepEqual(ranges, [[6, 102], [306, 336]]);
});

test("a chapter without segments falls back to its single clip", () => {
  const legacy = { startFrame: 30, leadFrames: 6, audioSrc: "a.wav", audioDurationSec: 2, segments: [] } as unknown as RenderChapter;
  assert.deepEqual(speechRanges([legacy], FPS), [[36, 96]]);
});

test("music ducks under the voice with a short ramp and returns after it", () => {
  const ranges: Array<[number, number]> = [[100, 200]];
  assert.equal(duckGain(150, ranges, 0.4), 0.4);
  assert.equal(duckGain(100, ranges, 0.4), 0.4);
  assert.equal(duckGain(80, ranges, 0.4), 1);
  assert.ok(duckGain(96, ranges, 0.4) > 0.4 && duckGain(96, ranges, 0.4) < 1);
  assert.ok(duckGain(204, ranges, 0.4) > 0.4 && duckGain(204, ranges, 0.4) < 1);
  assert.equal(duckGain(150, ranges, 1), 1); // duckTo 1 = no ducking
});

test("music fades in and out and never goes negative", () => {
  const total = 900;
  assert.equal(bgmVolume(0, total, 0.12, 1, [], 30), 0);
  assert.ok(Math.abs(bgmVolume(450, total, 0.12, 1, [], 30) - 0.12) < 1e-9);
  assert.equal(bgmVolume(total, total, 0.12, 1, [], 30), 0);
  assert.ok(Math.abs(bgmVolume(450, total, 0.12, 0.5, [[400, 500]], 30) - 0.06) < 1e-9);
  assert.ok(bgmVolume(5000, total, 0.12, 1, [], 30) >= 0);
});

test("the subtitle shows the last sentence that has started", () => {
  const c = chapter(0, [[0, 2], [2.5, 2], [5, 1]], 6);
  assert.equal(activeSegment(c, 0, FPS), 0); // before the audio starts: the first sentence
  assert.equal(activeSegment(c, 6 + 74, FPS), 0); // 2.47 s: still the first (second starts at 2.5)
  assert.equal(activeSegment(c, 6 + 76, FPS), 1);
  assert.equal(activeSegment(c, 6 + 200, FPS), 2);
});

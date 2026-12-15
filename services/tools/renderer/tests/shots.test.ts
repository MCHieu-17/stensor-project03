import assert from "node:assert/strict";
import test from "node:test";
import { phraseStartFrame, shotWindows, shotsOf } from "../remotion/shots";
import type { RenderChapter } from "../remotion/types";

const scene = { layout: "heroCard", title: "x", subtitle: "y" } as unknown as RenderChapter["scene"];
const chapter = {
  caption: "Mô hình thế giới học cách dự đoán. Nó thấy 867 tham số.",
  scene,
  durationInFrames: 300,
  leadFrames: 10,
  words: [
    { text: "Mô", start: 0, end: 0.2, charStart: 0, highlight: false },
    { text: "hình", start: 0.2, end: 0.4, charStart: 3, highlight: false },
    { text: "Nó", start: 2, end: 2.2, charStart: 35, highlight: false },
    { text: "867", start: 2.6, end: 3, charStart: 41, highlight: true },
  ],
  shots: [],
} as unknown as RenderChapter;

test("a chapter without shots is one shot for the whole chapter", () => {
  assert.equal(shotsOf(chapter).length, 1);
  const [w] = shotWindows(chapter, 10);
  assert.deepEqual([w.start, w.end, w.overlap], [0, 300, 0]);
});

test("shots are ordered, the first always starts at 0 and the previous one stays under the next for the overlap", () => {
  const withShots = { ...chapter, shots: [{ startFrame: 150, scene, cues: [] }, { startFrame: 60, scene, cues: [] }] } as unknown as RenderChapter;
  const windows = shotWindows(withShots, 10);
  assert.deepEqual(windows.map((w) => [w.start, w.end, w.overlap]), [[0, 60, 10], [60, 150, 10], [150, 300, 0]]);
});

test("a phrase lands on the first word of the phrase, in chapter frames", () => {
  assert.equal(phraseStartFrame(chapter, "867 tham số", 30), 10 + Math.round(2.6 * 30));
  assert.equal(phraseStartFrame(chapter, "MÔ HÌNH", 30), 10);
  assert.equal(phraseStartFrame(chapter, "không có trong lời", 30), null);
  assert.equal(phraseStartFrame(chapter, "  ", 30), null);
});

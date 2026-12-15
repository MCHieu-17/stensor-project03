import assert from "node:assert/strict";
import test from "node:test";
import { cutsFromDiffs, frameDiff, motionFromDiffs } from "../src/inspect";

test("frameDiff is 0 for identical frames and 1 for black vs white", () => {
  const black = new Uint8Array(100).fill(0);
  const white = new Uint8Array(100).fill(255);
  assert.equal(frameDiff(black, black), 0);
  assert.equal(frameDiff(black, white), 1);
});

test("cutsFromDiffs reports the second of each big change and ignores small drift", () => {
  // diff i compares frame i and i+1, so a change at index 5 happens at (5+1)/fps seconds
  const diffs = [0.01, 0.02, 0.01, 0.03, 0.02, 0.5, 0.02, 0.01, 0.01, 0.01, 0.01, 0.01, 0.01, 0.4];
  assert.deepEqual(cutsFromDiffs(diffs, 6), [1, 2.33]);
  assert.deepEqual(cutsFromDiffs([0.05, 0.1], 6), []);
});

test("cutsFromDiffs merges the frames of one transition into a single cut", () => {
  const diffs = [0, 0.4, 0.4, 0.4, 0, 0, 0, 0, 0, 0, 0, 0, 0.5, 0.5, 0];
  assert.deepEqual(cutsFromDiffs(diffs, 6), [0.33, 2.17]);
});

test("cutsFromDiffs caps the list", () => {
  const spaced = Array.from({ length: 500 }, (_, i) => (i % 10 === 0 ? 0.9 : 0));
  assert.equal(cutsFromDiffs(spaced, 6, 0.16, 20).length, 20);
});

test("motionFromDiffs measures moving time, the longest still stretch and the liveliest moments", () => {
  const fps = 6;
  // 12 still frames (2 s), 6 moving frames (1 s), 18 still frames (3 s), one cut, 6 moving frames
  const diffs = [
    ...Array(12).fill(0),
    ...Array(6).fill(0.02),
    ...Array(18).fill(0.001),
    0.4,
    ...Array(5).fill(0.03),
  ];
  const m = motionFromDiffs(diffs, fps);
  assert.equal(m.longest_static_sec, 3);
  assert.equal(m.static_long_sec, 3);
  assert.equal(m.shot_changes, 1);
  assert.equal(m.moving_share, 0.286); // 12 moving frames of 42
  assert.equal(m.events_rate, Math.round((2 / (diffs.length / fps)) * 10 * 10) / 10); // two bursts after a still moment
  assert.equal(m.energy.length, 7);
  assert.ok(m.peaks.length >= 1 && m.peaks.every((p) => p >= 0));
});

test("motionFromDiffs on an empty or fully still video is all static", () => {
  assert.equal(motionFromDiffs([], 6).static_share, 1);
  const still = motionFromDiffs(Array(60).fill(0), 6);
  assert.equal(still.moving_share, 0);
  assert.equal(still.longest_static_sec, 10);
  assert.deepEqual(still.peaks, []);
});

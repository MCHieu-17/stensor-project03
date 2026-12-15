import assert from "node:assert/strict";
import test from "node:test";
import { cutsFromDiffs, frameDiff } from "../src/inspect";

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

import test from "node:test";
import assert from "node:assert/strict";
import { applyRepairPatch } from "./repair";
import { validVariant, wordsText } from "../video/testFixtures";

test("applyRepairPatch chỉ thay chương và trường được chỉ định", () => {
  const variant = validVariant();
  const originalChapter = variant.outline[2].narration;
  const narration = wordsText(30, "mới");
  const caption = "Caption mới ngắn gọn cho video này, chỉ một hai câu.";

  const next = applyRepairPatch(variant, {
    caption,
    hashtags: ["ai", "congnghe", "stensor"],
    chapters: [{ index: 3, narration }],
  });

  assert.equal(next.outline[2].narration, narration);
  assert.equal(next.outline[0].narration, variant.outline[0].narration);
  assert.equal(next.caption, caption);
  assert.equal(next.outline.length, 8);
  // The input variant is not mutated.
  assert.equal(variant.outline[2].narration, originalChapter);
});

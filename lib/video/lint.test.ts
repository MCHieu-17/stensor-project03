import test from "node:test";
import assert from "node:assert/strict";
import { countWords, lintPlan, lintPlanFinal } from "./lint";
import { BASE_TEXT, validVariant, wordsText } from "./testFixtures";

test("fixture đúng ngân sách", () => {
  assert.equal(countWords(BASE_TEXT), 30);
  assert.deepEqual(lintPlan(validVariant()), []);
});

test("chương 43 từ bị chặn", () => {
  const variant = validVariant();
  variant.outline[2] = {
    ...variant.outline[2],
    narration: `${BASE_TEXT} ${wordsText(13)}`,
  };
  const errors = lintPlan(variant);
  assert.ok(errors.some((error) => error.includes("Chương 3") && error.includes("43 từ")));
});

test("narration 230 ký tự bị chặn dù đúng 30 từ", () => {
  const variant = validVariant();
  variant.outline[3] = {
    ...variant.outline[3],
    narration: wordsText(30, "nghiêncứu"),
  };
  const errors = lintPlan(variant);
  assert.ok(errors.some((error) => error.includes("Chương 4") && error.includes("ký tự")));
});

test("caption đăng bài 46 từ bị chặn", () => {
  const variant = validVariant({ caption: wordsText(46) });
  const errors = lintPlan(variant);
  assert.ok(errors.some((error) => error.includes("Caption đăng bài 46 từ")));
});

test("lintPlan bỏ qua thời lượng, lintPlanFinal mới chặn", () => {
  const variant = validVariant({ estDurationSec: 60 });
  assert.equal(
    lintPlan(variant).some((error) => error.includes("Thời lượng")),
    false,
  );
  assert.ok(lintPlanFinal(variant).some((error) => error.includes("Thời lượng")));
});

import test from "node:test";
import assert from "node:assert/strict";
import v1 from "../../content/formats/v1.json";
import { contrastRatio, formatProfileSchema } from "./schema";
import { limitsForProfile } from "../video/limits";

const base = structuredClone(v1);

test("profile v1 hợp lệ và khớp render spec", () => {
  const parsed = formatProfileSchema.parse(base);
  assert.equal(parsed.id, "v1");
  assert.equal(parsed.limits.chapters, parsed.structure.length);
  assert.ok(parsed.limits.narrationWordsTotalMax <= parsed.limits.chapters * parsed.limits.narrationWordsMax);
  assert.ok(limitsForProfile(parsed).wordsPerSecond > 0);
});

test("profile từ chối tổng từ vượt số chương", () => {
  const broken = structuredClone(base);
  broken.limits.narrationWordsTotalMax = 999;
  assert.equal(formatProfileSchema.safeParse(broken).success, false);
});

test("profile từ chối caption quá ngắn cho số từ", () => {
  const broken = structuredClone(base);
  broken.limits.captionCharsMax = 120;
  assert.equal(formatProfileSchema.safeParse(broken).success, false);
});

test("profile từ chối cấu trúc lệch số chương", () => {
  const broken = structuredClone(base);
  broken.structure = broken.structure.slice(0, 7);
  assert.equal(formatProfileSchema.safeParse(broken).success, false);
});

test("profile từ chối palette thiếu tương phản", () => {
  const broken = structuredClone(base);
  broken.palette.navy = "#F0F0F0";
  broken.palette.cream = "#F5F5F5";
  assert.equal(formatProfileSchema.safeParse(broken).success, false);
});

test("contrastRatio tính đúng hai màu cơ bản", () => {
  assert.ok((contrastRatio("#000000", "#FFFFFF") ?? 0) > 20);
  assert.equal(contrastRatio("rgba(0,0,0,0.5)", "#FFFFFF"), null);
});

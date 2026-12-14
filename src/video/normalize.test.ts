import test from "node:test";
import assert from "node:assert/strict";
import { countWords, lintPlan } from "./lint";
import { estimateDurationSec, normalizePlanVariant, trimCaption, trimChapter } from "./normalize";
import { planVariantSchema } from "./spec";
import { BASE_TEXT, validVariant, wordsText } from "./testFixtures";

const EXTRA = "Phần này giải thích thêm về cách hệ thống xử lý dữ liệu đầu vào.";

test("trimChapter rút chương 45 từ / 228 ký tự về ngân sách", () => {
  const chapter = {
    label: "BẰNG CHỨNG",
    narration: `${BASE_TEXT} ${EXTRA}`,
    visualIdea: "Card minh hoạ.",
  };
  assert.equal(countWords(chapter.narration), 45);

  const trimmed = trimChapter(chapter, false);
  assert.ok(trimmed);
  assert.equal(trimmed.overflow, false);
  assert.ok(countWords(trimmed.chapter.narration) >= 28);
  assert.ok(countWords(trimmed.chapter.narration) <= 45);
  assert.ok(trimmed.chapter.narration.length <= 260);
  assert.ok(!trimmed.chapter.narration.includes("…"));
});

test("normalizePlanVariant rút chương quá dài và tính lại thời lượng", () => {
  const variant = validVariant();
  variant.outline[4] = {
    ...variant.outline[4],
    narration: `${BASE_TEXT} ${EXTRA} ${EXTRA}`,
  };

  const { variant: normalized, notes } = normalizePlanVariant(variant);
  const chapter = normalized.outline[4];
  assert.ok(countWords(chapter.narration) <= 45);
  assert.ok(chapter.narration.length <= 260);
  assert.ok(normalized.estDurationSec >= 85);
  assert.ok(normalized.estDurationSec <= 150);
  assert.ok(notes.some((note) => note.includes("Rút chương 5")));
});

test("normalizePlanVariant gộp 9 chương về 8", () => {
  const text28 =
    "Đây là một câu giải thích ngắn gọn về công nghệ. Nó cho thấy cách hệ thống học từ dữ liệu và đưa ra dự đoán thực tế.";
  assert.equal(countWords(text28), 28);

  const variant = validVariant({
    outline: Array.from({ length: 9 }, (_, index) => ({
      label: `CHƯƠNG ${index + 1}`,
      narration: text28,
      visualIdea: "Card minh hoạ.",
    })),
  });

  const { variant: normalized } = normalizePlanVariant(variant);
  assert.equal(normalized.outline.length, 8);
  const total = normalized.outline.reduce((sum, chapter) => sum + countWords(chapter.narration), 0);
  assert.ok(total >= 224);
  assert.ok(total <= 256);
});

test("trimChapter không cắt giữa câu khi không thể bỏ câu trọn vẹn", () => {
  const text = `${wordsText(43)}, ${wordsText(7)}.`;
  assert.equal(countWords(text), 50);
  const chapter = {
    label: "SẢN PHẨM",
    narration: text,
    visualIdea: "Card minh hoạ.",
  };

  const trimmed = trimChapter(chapter, false);
  assert.ok(trimmed);
  assert.equal(trimmed.overflow, true);
  assert.equal(trimmed.chapter.narration, text);
  assert.ok(!trimmed.chapter.narration.includes("…"));
});

test("trimCaption giữ caption dưới 45 từ", () => {
  const caption = trimCaption(wordsText(50));
  assert.ok(countWords(caption) <= 45);
  assert.ok(caption.length <= 320);
});

test("estimateDurationSec tính từ 2,45 từ/giây", () => {
  assert.equal(estimateDurationSec(224), 91);
  assert.equal(estimateDurationSec(256), 104);
});

test("schema chấp nhận angle 106 ký tự để chuẩn hoá thay vì loại plan", () => {
  const variant = validVariant({ angle: "a".repeat(106) });
  assert.equal(planVariantSchema.safeParse(variant).success, true);
});

test("normalize cắt trường hiển thị và bù hashtag", () => {
  const variant = validVariant({
    angle: "a".repeat(160),
    title: "t".repeat(160),
    hook: "h".repeat(180),
    whyItWorks: "w".repeat(600),
    hashtags: ["ai"],
  });
  variant.outline[0] = {
    ...variant.outline[0],
    label: "L".repeat(40),
    source: "s".repeat(200),
    visualIdea: "v".repeat(400),
  };

  const { variant: normalized, notes } = normalizePlanVariant(variant);
  assert.ok(normalized.angle.length <= 100);
  assert.ok(normalized.title.length <= 100);
  assert.ok(normalized.hook.length <= 110);
  assert.ok(normalized.whyItWorks.length <= 280);
  assert.ok(normalized.hashtags.length >= 3);
  assert.ok(normalized.outline[0].label.length <= 24);
  // Sources are canonicalised after research; the normalizer must not cut them.
  assert.equal(normalized.outline[0].source, "s".repeat(200));
  assert.ok(normalized.outline[0].visualIdea.length <= 180);
  assert.ok(notes.length > 0);
  assert.deepEqual(lintPlan(normalized), []);
});

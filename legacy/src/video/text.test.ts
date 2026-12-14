import test from "node:test";
import assert from "node:assert/strict";
import {
  assertSpeakable,
  endsCompleteSentence,
  hasEllipsis,
  truncateAtWordBoundary,
  truncateForDisplay,
} from "./text";

test("phát hiện dấu ba chấm kiểu ASCII và Unicode", () => {
  assert.equal(hasEllipsis("Những việc như mở file, gửi tin nhắn, sao chép dữ..."), true);
  assert.equal(hasEllipsis("Câu này bị cắt…"), true);
  assert.equal(hasEllipsis("Câu này đã hoàn chỉnh."), false);
});

test("chỉ chấp nhận câu kết thúc bằng dấu câu", () => {
  assert.equal(endsCompleteSentence("Một câu hoàn chỉnh."), true);
  assert.equal(endsCompleteSentence('Cô ấy hỏi: "Thật sao?"'), true);
  assert.equal(endsCompleteSentence("Một câu bị bỏ lửng"), false);
  assert.equal(endsCompleteSentence("Một câu bị cắt..."), false);
});

test("truncateAtWordBoundary không bao giờ cắt giữa từ", () => {
  const text = "Những việc như mở file, gửi tin nhắn, sao chép dữ liệu";
  const cut = truncateAtWordBoundary(text, 40);
  assert.ok(cut.length <= 40);
  assert.ok(text.startsWith(cut));
  assert.ok(!cut.endsWith("dữ liệ"));
});

test("truncateForDisplay giữ dấu ba chấm trong giới hạn", () => {
  const cut = truncateForDisplay("a".repeat(10) + " " + "b".repeat(50), 30);
  assert.ok(cut.length <= 30);
  assert.ok(cut.endsWith("…"));
});

test("assertSpeakable chặn câu bị cắt trước khi gọi TTS", () => {
  assert.throws(
    () => assertSpeakable("Những việc như mở file, gửi tin nhắn, sao chép dữ...", "Chương 3"),
    /dấu ba chấm/,
  );
  assert.throws(() => assertSpeakable("Một câu bỏ lửng", "Chương 2"), /dấu câu/);
  assert.doesNotThrow(() => assertSpeakable("Một câu hoàn chỉnh.", "Chương 1"));
});

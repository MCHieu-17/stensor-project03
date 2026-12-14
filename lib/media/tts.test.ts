import test from "node:test";
import assert from "node:assert/strict";
import { buildTtsBody, supportsStitching, type VoiceSettings } from "./tts";

const voiceSettings: VoiceSettings = {
  stability: 0.5,
  similarity_boost: 0.75,
  style: 0.05,
  speed: 1,
  use_speaker_boost: true,
};

test("eleven_v3 không gửi previous_text/next_text", () => {
  assert.equal(supportsStitching("eleven_v3"), false);
  assert.equal(supportsStitching("eleven_v3_conversational"), false);

  const body = buildTtsBody({
    text: "xin chào",
    model: "eleven_v3",
    previousText: "chương trước",
    nextText: "chương sau",
    voiceSettings,
  });

  assert.equal("previous_text" in body, false);
  assert.equal("next_text" in body, false);
  assert.equal(body.model_id, "eleven_v3");
  assert.equal(body.text, "xin chào");
});

test("eleven_flash_v2_5 vẫn gửi context để nối chương", () => {
  assert.equal(supportsStitching("eleven_flash_v2_5"), true);

  const body = buildTtsBody({
    text: "xin chào",
    model: "eleven_flash_v2_5",
    previousText: "chương trước",
    nextText: "chương sau",
    voiceSettings,
  });

  assert.equal(body.previous_text, "chương trước");
  assert.equal(body.next_text, "chương sau");
});

test("context rỗng không được thêm vào body", () => {
  const body = buildTtsBody({
    text: "xin chào",
    model: "eleven_multilingual_v2",
    voiceSettings,
  });
  assert.equal("previous_text" in body, false);
  assert.equal("next_text" in body, false);
});

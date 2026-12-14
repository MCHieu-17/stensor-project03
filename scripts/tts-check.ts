import path from "node:path";
import dotenv from "dotenv";

const envFile = path.join(process.cwd(), process.env.ENV_FILE?.trim() || ".env");
for (const key of [
  "TTS_PROVIDER",
  "TTS_ENGINE",
  "TTS_VOICE",
  "TTS_SPEED",
  "ELEVENLABS_API_KEY",
  "ELEVENLABS_VOICE_ID",
  "ELEVENLABS_MODEL",
  "ELEVENLABS_OUTPUT_FORMAT",
  "ELEVENLABS_STABILITY",
  "ELEVENLABS_SIMILARITY",
  "ELEVENLABS_STYLE",
  "ELEVENLABS_SPEED",
  "ELEVENLABS_TTS_OVERRIDES",
]) {
  delete process.env[key];
}
dotenv.config({ path: envFile, quiet: true });
process.env.MOCK_TTS = "0";

function arg(name: string): string | undefined {
  const index = process.argv.indexOf(`--${name}`);
  return index >= 0 ? process.argv[index + 1]?.trim() : undefined;
}

const provider = (arg("provider") || process.env.TTS_PROVIDER?.trim() || "local") as
  | "local"
  | "elevenlabs";
const engineArg = arg("engine");
const engine = engineArg || process.env.TTS_ENGINE?.trim() || "vieneu";
const engineDefaultVoice =
  engine === "zerotts" ? "maichi" : engine === "omnivoice" ? "nu-bac-tin-tuc" : "Mai Anh";
const voice =
  arg("voice") ||
  (engineArg ? engineDefaultVoice : process.env.TTS_VOICE?.trim() || engineDefaultVoice);
const speed = Number(arg("speed") || process.env.TTS_SPEED || 1) || 1;

if (provider === "elevenlabs" && arg("voice")) {
  process.env.ELEVENLABS_VOICE_ID = arg("voice");
}

import { synthesizeChapter, supportsStitching } from "../lib/media/tts";
import { countWords } from "../lib/video/lint";

const TEXT =
  "Xin chào, đây là bài kiểm tra giọng đọc tiếng Việt cho kênh stensor. " +
  "Team mình vừa deploy con app React lên AWS bằng Docker, nhớ backup database trước khi update nhé.";

async function main() {
  const model = process.env.ELEVENLABS_MODEL?.trim() || "eleven_v3";
  console.log({
    envFile,
    provider,
    engine: provider === "local" ? engine : undefined,
    voice,
    model: provider === "elevenlabs" ? model : undefined,
    supportsStitching: provider === "elevenlabs" ? supportsStitching(model) : undefined,
    words: countWords(TEXT),
  });

  if (provider === "elevenlabs" && !process.env.ELEVENLABS_API_KEY?.trim()) {
    throw new Error(`Thiếu ELEVENLABS_API_KEY trong ${envFile}`);
  }

  const started = Date.now();
  const result = await synthesizeChapter({
    text: TEXT,
    index: 0,
    voice: { provider, engine, voice, speed },
  });
  const elapsedMs = Date.now() - started;

  const alignment = result.alignment;
  const characters = alignment ? alignment.characters.join("") : "";
  const charCoverage = alignment
    ? alignment.starts.filter((value) => value >= 0).length / alignment.starts.length
    : 0;
  const firstWord = alignment?.characters.slice(0, 12).join("");

  console.log({
    elapsedMs,
    file: result.file,
    durationSec: Number(result.durationSec.toFixed(2)),
    rtf: Number((elapsedMs / 1000 / Math.max(0.1, result.durationSec)).toFixed(3)),
    alignment: Boolean(alignment),
    charCoverage: Number(charCoverage.toFixed(3)),
    firstWord,
    mocked: result.mocked,
  });

  if (result.mocked) throw new Error("MOCK_TTS vẫn bật; không phải kiểm tra thật.");
  if (!alignment) {
    throw new Error(
      "Không nhận được alignment. Kiểm tra sidecar (TTS_ALIGN=1, faster-whisper đã tải) rồi chạy lại.",
    );
  }
  if (characters !== TEXT) {
    throw new Error("alignment.characters không khớp caption — pipeline highlight sẽ sai.");
  }
  if (result.durationSec < 4) {
    throw new Error(`Audio quá ngắn (${result.durationSec}s) — kiểm tra engine/voice.`);
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

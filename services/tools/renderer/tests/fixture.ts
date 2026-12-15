import fs from "node:fs/promises";
import path from "node:path";
import type { ExplainerProps } from "../../../../packages/contracts/generated/types";

/** A silent 16-bit mono WAV, enough for Remotion's <Audio> to load. */
export function silentWav(seconds: number, rate = 16000): Buffer {
  const samples = Math.round(seconds * rate);
  const header = Buffer.alloc(44);
  header.write("RIFF", 0);
  header.writeUInt32LE(36 + samples * 2, 4);
  header.write("WAVEfmt ", 8);
  header.writeUInt32LE(16, 16);
  header.writeUInt16LE(1, 20);
  header.writeUInt16LE(1, 22);
  header.writeUInt32LE(rate, 24);
  header.writeUInt32LE(rate * 2, 28);
  header.writeUInt16LE(2, 32);
  header.writeUInt16LE(16, 34);
  header.write("data", 36);
  header.writeUInt32LE(samples * 2, 40);
  return Buffer.concat([header, Buffer.alloc(samples * 2)]);
}

const FPS = 30;

/** Three chapters (hook, stat, CTA) with silent audio written under `<root>/cache/tts`. */
export async function writeFixture(root: string, seconds = 1.5): Promise<ExplainerProps> {
  await fs.mkdir(path.join(root, "cache", "tts"), { recursive: true });
  const frames = Math.round(seconds * FPS);
  const scenes = [
    { layout: "hookAnalogy", badge: "THỬ NGHIỆM", payoff: "Hiểu nhanh", illustration: "ball-fall" },
    { layout: "statHero", value: "62", unit: "giờ", label: "dữ liệu huấn luyện" },
    { layout: "ctaCard", title: "Theo dõi stensor", action: "Bình luận", subtitle: "Cảm ơn bạn đã xem", illustration: "chat" },
  ] as const;

  const chapters = [];
  for (const [index, scene] of scenes.entries()) {
    const file = `cache/tts/fixture-${index}.wav`;
    await fs.writeFile(path.join(root, file), silentWav(seconds));
    // chapter 1 plays one clip per sentence (with a pause); the others keep the single-clip path
    const two = index === 0;
    const caption = two ? "Đây là câu thứ nhất. Và đây là câu thứ hai." : "Đây là một câu thử nghiệm ngắn.";
    const segments = [];
    if (two) {
      for (const [i, startSec] of [0, 0.7].entries()) {
        const clip = `cache/tts/fixture-0-${i}.wav`;
        await fs.writeFile(path.join(root, clip), silentWav(0.5));
        segments.push({
          text: i === 0 ? "Đây là câu thứ nhất." : "Và đây là câu thứ hai.",
          audioSrc: clip,
          startSec,
          durationSec: 0.5,
          charStart: i === 0 ? 0 : caption.indexOf("Và"),
        });
      }
    }
    chapters.push({
      label: `CHƯƠNG ${index + 1}`,
      narration: caption,
      caption,
      highlights: ["câu thử nghiệm"],
      scene: scene as never,
      audioSrc: two ? "" : file,
      segments,
      audioDurationSec: seconds,
      startFrame: index * frames,
      durationInFrames: frames,
      leadFrames: 8,
      words: caption.split(" ").map((text, i) => ({
        text,
        start: i * 0.2,
        end: i * 0.2 + 0.18,
        charStart: caption.indexOf(text),
        highlight: i >= 3 && i <= 4,
      })),
    });
  }
  // music that ducks under the voice, and one sound effect on the way into chapter 2
  for (const dir of ["bgm", "sfx"]) await fs.mkdir(path.join(root, "audio", dir), { recursive: true });
  await fs.writeFile(path.join(root, "audio/bgm/fixture.wav"), silentWav(2));
  await fs.writeFile(path.join(root, "audio/sfx/fixture.wav"), silentWav(0.3));
  return {
    title: "Fixture",
    brand: "stensor",
    chapters,
    bgmSrc: "audio/bgm/fixture.wav",
    bgmVolume: 0.12,
    bgmDuck: 0.4,
    bgmFadeSec: 0.5,
    sfx: [{ src: "audio/sfx/fixture.wav", startFrame: frames - 3, volume: 0.5 }],
  } as ExplainerProps;
}

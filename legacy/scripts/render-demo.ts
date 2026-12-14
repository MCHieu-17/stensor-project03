import fs from "node:fs/promises";
import path from "node:path";
import dotenv from "dotenv";

dotenv.config({ path: path.join(process.cwd(), ".env.local"), quiet: true });
dotenv.config({ quiet: true });

import { mockPlans, mockSpec } from "../src/agents/mock";
import { buildExplainerProps, totalFrames, totalSeconds } from "../src/video/build";
import { lintPlan, lintSpec } from "../src/video/lint";
import { silentWavBuffer } from "../src/media/silence";
import { startMediaServer } from "../src/media/server";
import { renderExplainerStill, renderExplainerVideo } from "../src/render/renderVideo";
import { TTS_CACHE_DIR, ensureDirs, writeJsonAtomic } from "../src/core/store";
import { activeProfile } from "../src/format/store";
import { limitsForProfile } from "../src/video/limits";

const IDEA = process.argv[2] ?? "world model";
const WITH_VIDEO = process.argv.includes("--video");

async function main() {
  await ensureDirs();
  const server = await startMediaServer(Number(process.env.MEDIA_PORT ?? 3987));
  console.log(`[demo] media server ${server.base}`);

  const profile = await activeProfile();
  const limits = limitsForProfile(profile);
  const variants = mockPlans(IDEA);
  const variant = variants[0];
  const planErrors = lintPlan(variant, limits);
  if (planErrors.length) console.warn("[demo] plan lint:", planErrors);

  const spec = mockSpec(variant);
  const specErrors = lintSpec(spec, variant.outline, limits);
  if (specErrors.length) throw new Error(`spec lint: ${specErrors.join(" | ")}`);

  const audio = [] as Array<{ url: string; durationSec: number; alignment: null }>;
  for (let i = 0; i < spec.chapters.length; i += 1) {
    const words = spec.chapters[i].narration.split(/\s+/).filter(Boolean).length;
    const cap = Number(process.env.MOCK_TTS_SECONDS ?? 0);
    const durationSec = cap > 0 ? cap : Math.max(5, words / 2.45 + 0.3);
    const fileName = `demo-${i}.wav`;
    await fs.writeFile(path.join(TTS_CACHE_DIR, fileName), silentWavBuffer(durationSec));
    audio.push({
      url: `${server.base}/tts/${fileName}`,
      durationSec,
      alignment: null,
    });
  }

  const props = buildExplainerProps({
    spec,
    audio,
    mediaBase: server.base,
    format: profile,
  });

  const outDir = path.join(process.cwd(), "data", "demo");
  await fs.mkdir(path.join(outDir, "frames"), { recursive: true });
  await writeJsonAtomic(path.join(outDir, "props.json"), props);
  console.log(
    `[demo] ${props.chapters.length} chapters, ${totalSeconds(props).toFixed(1)}s, ${totalFrames(props)} frames`,
  );

  for (let i = 0; i < props.chapters.length; i += 1) {
    const chapter = props.chapters[i];
    const frame = Math.min(
      chapter.startFrame + chapter.durationInFrames - 2,
      chapter.startFrame + Math.round(chapter.durationInFrames * 0.62),
    );
    const file = path.join(outDir, "frames", `ch${String(i + 1).padStart(2, "0")}.jpg`);
    await renderExplainerStill({ props, outputFile: file, frame });
    console.log(`[demo] still ${i + 1}/${props.chapters.length} -> ${file}`);
  }

  if (WITH_VIDEO) {
    const file = path.join(outDir, "demo.mp4");
    let last = -1;
    await renderExplainerVideo({
      props,
      outputFile: file,
      onProgress: (progress) => {
        const pct = Math.floor(progress * 100);
        if (pct !== last && pct % 10 === 0) {
          last = pct;
          console.log(`[demo] render ${pct}%`);
        }
      },
    });
    console.log(`[demo] video -> ${file}`);
  }

  await server.close();
}

main().catch(async (error) => {
  console.error(error);
  process.exit(1);
});

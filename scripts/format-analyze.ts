import path from "node:path";
import dotenv from "dotenv";

for (const key of ["OPENAI_BASE_URL", "OPENAI_API_KEY", "OPENAI_MODEL"]) {
  delete process.env[key];
}
dotenv.config({ path: path.join(process.cwd(), ".env"), quiet: true });

import { analyzeSample } from "../src/format/analyze";
import { listSamples, registerSampleFile, scanVideosFolder } from "../src/format/samples";

async function main() {
  const args = process.argv.slice(2);
  const scan = args.includes("--scan");
  const target = args.find((arg) => !arg.startsWith("--"));
  if (!scan && !target) {
    console.error("Cách dùng: npm run format:analyze -- videos/template_video.mp4 [--force]");
    process.exit(1);
  }

  const samples = scan
    ? await scanVideosFolder()
    : [await registerSampleFile(path.resolve(target as string))];
  for (const sample of samples) {
    const result = await analyzeSample(sample.id, args.includes("--force"));
    console.log(`\n${result.id} · ${result.fileName} · ${result.status}`);
    if (result.analysis) {
      console.log(JSON.stringify(result.analysis, null, 2));
    }
    if (result.error) console.log(`Lỗi: ${result.error}`);
  }
  const all = await listSamples();
  console.log(`\nTổng số mẫu: ${all.length}`);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

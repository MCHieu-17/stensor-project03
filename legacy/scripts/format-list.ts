import path from "node:path";
import dotenv from "dotenv";

for (const key of [
  "OPENAI_BASE_URL",
  "OPENAI_API_KEY",
  "OPENAI_MODEL",
  "OPENAI_JSON_MODE",
  "OPENAI_TIMEOUT_MS",
]) {
  delete process.env[key];
}
dotenv.config({ path: path.join(process.cwd(), ".env"), quiet: true });

import { activeProfile, listDrafts, listVersions } from "../src/format/store";
import { listSamples } from "../src/format/samples";

async function main() {
  const active = await activeProfile();
  const versions = await listVersions();
  const samples = await listSamples();
  const drafts = await listDrafts();
  console.log(`Đang dùng: ${active.id} · ${active.summary}`);
  console.log(`Lịch sử: ${versions.map((profile) => profile.id).join(", ")}`);
  console.log(`Video mẫu: ${samples.length}`);
  for (const sample of samples) {
    console.log(
      `  ${sample.id} · ${sample.fileName} · ${sample.status}${
        sample.analysis?.speechRateWpm ? ` · ${sample.analysis.speechRateWpm} wpm` : ""
      }`,
    );
  }
  console.log(`Bản nháp: ${drafts.length}`);
  for (const draft of drafts) {
    console.log(`  ${draft.id} · ${draft.status} · ${draft.instruction.slice(0, 80)}`);
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

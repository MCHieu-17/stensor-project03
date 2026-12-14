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

import { shortId } from "../src/core/util";
import { processFormatDraft } from "../src/format/agent";
import { listSamples } from "../src/format/samples";
import { activeProfile, createDraft, readDraft } from "../src/format/store";

async function main() {
  const instruction = process.argv.slice(2).join(" ").trim();
  if (instruction.length < 10) {
    console.error('Cách dùng: npm run format:draft -- "nhịp nhanh hơn, caption ngắn hơn"');
    process.exit(1);
  }
  const [active, samples] = await Promise.all([activeProfile(), listSamples()]);
  const ready = samples.filter((sample) => sample.status === "ready");
  if (!ready.length) throw new Error("Chưa có video mẫu nào phân tích xong.");
  const draft = await createDraft({
    id: `draft-${shortId(4)}`,
    instruction,
    baseVersion: active.id,
    sampleHashes: ready.map((sample) => sample.hash),
  });
  console.log(`[format] bản nháp ${draft.id}, đang chạy agent…`);
  await processFormatDraft(draft.id);
  const done = await readDraft(draft.id);
  console.log(`[format] trạng thái: ${done.status}`);
  if (done.proposed) {
    console.log(`\nTóm tắt: ${done.proposed.summary}`);
    console.log(`\nGiới hạn mới: ${JSON.stringify(done.proposed.limits)}`);
    console.log(`\nÁp dụng bằng: npm run format:publish -- ${done.id}`);
  }
  if (done.error) console.error(done.error);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

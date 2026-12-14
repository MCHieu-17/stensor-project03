import path from "node:path";
import fs from "node:fs/promises";
import { FORMATS_DIR, profileChecksum, readIndex, readProfile } from "../src/format/store";
import { formatProfileSchema } from "../src/format/schema";

async function main() {
  const index = await readIndex();
  const entries = await fs.readdir(FORMATS_DIR, { withFileTypes: true });
  const files = entries
    .filter((entry) => entry.isFile() && /^v\d+\.json$/.test(entry.name))
    .map((entry) => entry.name);
  let failed = 0;
  for (const file of files) {
    const id = file.replace(/\.json$/, "");
    try {
      const raw = JSON.parse(await fs.readFile(path.join(FORMATS_DIR, file), "utf8"));
      const profile = formatProfileSchema.parse(raw);
      const listed = index.versions.find((entry) => entry.id === id);
      const checksum = profileChecksum(profile);
      if (!listed) {
        console.log(`FAIL ${id}: không có trong index.json`);
        failed += 1;
      } else if (listed.checksum !== checksum) {
        console.log(`FAIL ${id}: checksum lệch (${listed.checksum.slice(0, 8)} vs ${checksum.slice(0, 8)})`);
        failed += 1;
      } else {
        console.log(`OK   ${id} · ${profile.limits.chapters} chương · ${profile.summary.slice(0, 60)}`);
      }
    } catch (error) {
      console.log(`FAIL ${id}: ${error instanceof Error ? error.message : String(error)}`);
      failed += 1;
    }
  }
  for (const entry of index.versions) {
    try {
      await readProfile(entry.id);
    } catch {
      console.log(`FAIL index trỏ tới ${entry.id} nhưng không đọc được file.`);
      failed += 1;
    }
  }
  if (failed) process.exit(1);
  console.log(`\nĐã kiểm tra ${files.length} phiên bản · active ${index.active}.`);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

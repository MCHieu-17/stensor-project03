import path from "node:path";
import dotenv from "dotenv";

// Dùng cùng file .env với Docker. Xoá các biến OPENAI_* đang có trong shell
// (ví dụ terminal của agent) để .env luôn thắng, nhưng vẫn giữ MOCK_AGENTS
// nếu người dùng đặt tạm trong shell.
const envFile = path.join(process.cwd(), process.env.ENV_FILE?.trim() || ".env");
for (const key of [
  "OPENAI_BASE_URL",
  "OPENAI_API_KEY",
  "OPENAI_MODEL",
  "OPENAI_JSON_MODE",
  "OPENAI_TIMEOUT_MS",
]) {
  delete process.env[key];
}
dotenv.config({ path: envFile, quiet: true });

import { collectResearch } from "../src/research/collect";
import type { ResearchBundle, ResearchPolicy } from "../src/research/schema";
import { generateAndPreparePlans } from "../src/pipeline/producer";
import { countWords, lintPlanFinal } from "../src/video/lint";
import { activeProfile } from "../src/format/store";
import { limitsForProfile } from "../src/video/limits";

async function main() {
  const args = process.argv.slice(2);
  const idea = args.filter((arg) => !arg.startsWith("--")).join(" ").trim();
  if (!idea) {
    console.error('Cách dùng: npm run check:plan -- "ý tưởng video" [--no-research] [--research=auto|always|off]');
    process.exit(1);
  }

  const noResearch = args.includes("--no-research");
  const policyArg = args.find((arg) => arg.startsWith("--research="))?.split("=")[1];
  const policy: ResearchPolicy =
    policyArg === "always" || policyArg === "off" ? policyArg : "auto";

  let research: ResearchBundle | null = null;
  if (!noResearch && policy !== "off") {
    const result = await collectResearch({
      idea,
      policy,
      force: args.includes("--force"),
    });
    research = result.record.bundle ?? null;
    console.log(
      `\n[check:research] ${result.meta.status} · needsSearch=${result.record.decision.needsSearch} · ${
        result.meta.sourceCount ?? 0
      } nguồn · ${result.meta.credits ?? 0} credit`,
    );
    console.log(`  lý do (${result.record.decision.confidence}): ${result.record.decision.reason}`);
    for (const query of result.record.decision.queries) {
      console.log(`  - [${query.lang}/${query.topic}] ${query.q}`);
    }
    for (const source of research?.sources ?? []) {
      console.log(`  ${source.id}. ${source.publisher} — ${source.title}`);
    }
  }

  const profile = await activeProfile();
  console.log(`[check:format] ${profile.id} · ${profile.limits.chapters} chương · ${profile.limits.narrationWordsMin}–${profile.limits.narrationWordsMax} từ`);

  const started = Date.now();
  const { variants, failures, adjustments } = await generateAndPreparePlans({
    idea,
    research,
    profile,
  });
  const elapsed = ((Date.now() - started) / 1000).toFixed(1);

  console.log(`\n[check:plan] ${variants.length} phương án trong ${elapsed}s`);

  variants.forEach((variant, index) => {
    const total = variant.outline.reduce((sum, chapter) => sum + countWords(chapter.narration), 0);
    const maxWords = Math.max(...variant.outline.map((chapter) => countWords(chapter.narration)));
    const maxChars = Math.max(...variant.outline.map((chapter) => chapter.narration.length));
    console.log(
      `\nPhương án ${index + 1} · ${variant.platform} · ~${variant.estDurationSec}s · ${total} từ · caption ${countWords(
        variant.caption,
      )} từ`,
    );
    console.log(
      `  ${variant.outline.length} chương · max ${maxWords} từ / ${maxChars} ký tự · title: ${variant.title}`,
    );
    variant.outline.forEach((chapter, chapterIndex) => {
      console.log(
        `  ${chapterIndex + 1}. [${chapter.label}] ${countWords(chapter.narration)} từ / ${chapter.narration.length} ký tự`,
      );
    });
    const problems = lintPlanFinal(variant, limitsForProfile(profile));
    console.log(problems.length ? `  LINT: ${problems.join(" | ")}` : "  LINT: OK");
  });

  if (failures.length) console.log(`\nLỗi:\n${failures.join("\n")}`);
  if (adjustments.length) console.log(`\nĐã chuẩn hoá:\n${adjustments.join("\n")}`);

  if (variants.length < 3 || failures.length || variants.some((v) => lintPlanFinal(v, limitsForProfile(profile)).length)) {
    process.exitCode = 2;
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

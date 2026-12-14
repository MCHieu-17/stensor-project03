import path from "node:path";
import dotenv from "dotenv";

const envFile = path.join(process.cwd(), process.env.ENV_FILE?.trim() || ".env");
for (const key of [
  "TAVILY_API_KEY",
  "SEARCH_PROVIDER",
  "RESEARCH_MODE",
  "RESEARCH_MAX_SEARCHES",
  "OPENAI_BASE_URL",
  "OPENAI_API_KEY",
  "OPENAI_MODEL",
  "OPENAI_JSON_MODE",
  "OPENAI_TIMEOUT_MS",
]) {
  delete process.env[key];
}
dotenv.config({ path: envFile, quiet: true });

import { collectResearch, decideResearch } from "../lib/research/collect";
import type { ResearchPolicy } from "../lib/research/schema";

const IDEAS = [
  "GPT-5.3 ra mắt ngày nào, giá bao nhiêu",
  "So sánh iPhone 17 và Pixel 10",
  "OpenClaw là gì",
  "World model là gì",
  "Cách thuật toán gợi ý hoạt động",
  "Tin công nghệ mới nhất tuần này",
  "Reverse anything là gì",
  "Vì sao video dọc giữ chân người xem",
];

async function main() {
  const args = process.argv.slice(2);
  const search = args.includes("--search");
  const policyArg = args.find((arg) => arg.startsWith("--policy="))?.split("=")[1];
  const policy: ResearchPolicy =
    policyArg === "always" || policyArg === "off" ? policyArg : "auto";

  for (const idea of IDEAS) {
    if (search) {
      const result = await collectResearch({ idea, policy });
      console.log(
        `\n${result.record.decision.needsSearch ? "SEARCH" : "SKIP  "} · ${idea}\n  ${result.meta.status} · ${result.record.decision.reason}`,
      );
      for (const query of result.record.decision.queries) {
        console.log(`  - [${query.lang}/${query.topic}] ${query.q}`);
      }
      continue;
    }

    const decision = await decideResearch({ idea, policy });
    console.log(
      `\n${decision.needsSearch ? "SEARCH" : "SKIP  "} · ${idea}\n  ${decision.reason} (${decision.confidence})`,
    );
    for (const query of decision.queries) {
      console.log(`  - [${query.lang}/${query.topic}] ${query.q}`);
    }
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

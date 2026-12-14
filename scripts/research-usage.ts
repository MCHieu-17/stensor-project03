import path from "node:path";
import dotenv from "dotenv";

const envFile = path.join(process.cwd(), process.env.ENV_FILE?.trim() || ".env");
dotenv.config({ path: envFile, quiet: true });

import { usageSummary } from "../src/research/usage";

async function main() {
  const summary = await usageSummary();
  console.log(`\n[research] tháng ${summary.ledger.month}: ${summary.monthCredits} credit`);
  console.log(
    `hôm nay ${summary.today}: ${summary.todayUsage.credits} credit · ${summary.todayUsage.searches} truy vấn · ${summary.todayUsage.projects} dự án`,
  );
  console.log(
    `hạn mức ngày: ${Number.isFinite(summary.dailyLimit) ? summary.dailyLimit : "không giới hạn"} · còn lại: ${
      Number.isFinite(summary.remainingToday) ? summary.remainingToday : "∞"
    }`,
  );
  if (summary.ledger.quotaExhaustedAt) {
    console.log(`Tavily báo hết hạn mức lúc ${summary.ledger.quotaExhaustedAt}.`);
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

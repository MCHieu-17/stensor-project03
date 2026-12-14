import path from "node:path";
import dotenv from "dotenv";

const envFile = path.join(process.cwd(), process.env.ENV_FILE?.trim() || ".env");
for (const key of [
  "TAVILY_API_KEY",
  "SEARCH_PROVIDER",
  "TAVILY_SEARCH_DEPTH",
  "TAVILY_MAX_RESULTS",
  "RESEARCH_MODE",
  "RESEARCH_TIMEOUT_MS",
]) {
  delete process.env[key];
}
dotenv.config({ path: envFile, quiet: true });

import { getSearchProvider, isSearchConfigured } from "../src/research/search";

async function main() {
  const query = process.argv.slice(2).join(" ").trim();
  if (!query) {
    console.error('Cách dùng: npm run check:search -- "world model 2026"');
    process.exit(1);
  }

  if (!isSearchConfigured()) {
    console.error(
      "Chưa cấu hình tìm kiếm. Đặt SEARCH_PROVIDER=tavily và TAVILY_API_KEY trong .env.",
    );
    process.exit(1);
  }

  const provider = getSearchProvider();
  if (!provider) {
    console.error("Không tạo được search provider.");
    process.exit(1);
  }

  const started = Date.now();
  const response = await provider.search({
    q: query,
    lang: "vi",
    topic: "general",
    timeRange: "any",
  });
  const elapsed = Date.now() - started;

  console.log(`\n[check:search] ${response.hits.length} kết quả · ${elapsed}ms · ${response.credits ?? "?"} credit`);
  response.hits.forEach((hit, index) => {
    console.log(`\n${index + 1}. ${hit.title || "(không tiêu đề)"}`);
    console.log(`   ${hit.url}`);
    console.log(`   score=${hit.score.toFixed(3)}${hit.publishedAt ? ` · ${hit.publishedAt}` : ""}`);
    console.log(`   ${hit.content.slice(0, 220).replace(/\s+/g, " ")}…`);
  });
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

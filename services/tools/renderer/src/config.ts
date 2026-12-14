import path from "node:path";
import { fileURLToPath } from "node:url";

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

const DEV_TOKEN = "dev-internal-token";

/** This tool's own token. With REQUIRE_SECRETS=1 (docker compose) a missing/placeholder one is fatal. */
function serviceToken(): string {
  const token = (process.env.INTERNAL_TOKEN ?? "").trim() || DEV_TOKEN;
  const weak = ["change-me", DEV_TOKEN].includes(token) || token.length < 24;
  if (weak && process.env.REQUIRE_SECRETS === "1") {
    throw new Error(
      "INTERNAL_TOKEN của renderer chưa được đặt hoặc còn giá trị mẫu (cần >= 24 ký tự). " +
        "Chạy scripts/gen-secrets.sh rồi dán RENDERER_TOKEN vào .env.",
    );
  }
  return token;
}

export const config = {
  port: Number(process.env.PORT ?? 8000),
  internalToken: serviceToken(),
  storageRoot: path.resolve(process.env.STORAGE_ROOT ?? "/storage"),
  renderConcurrency: Math.max(1, Math.floor(Number(process.env.RENDER_CONCURRENCY ?? 4)) || 4),
  /** Videos rendered at the same time; each one already fans out over `renderConcurrency` tabs. */
  maxParallelRenders: Math.max(1, Math.floor(Number(process.env.RENDER_PARALLEL ?? 1)) || 1),
  fontsDir: path.join(ROOT, "assets", "fonts"),
  remotionEntry: path.join(ROOT, "remotion", "index.ts"),
};

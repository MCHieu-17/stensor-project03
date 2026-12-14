import path from "node:path";
import { fileURLToPath } from "node:url";

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

export const config = {
  port: Number(process.env.PORT ?? 8000),
  internalToken: process.env.INTERNAL_TOKEN ?? "dev-internal-token",
  storageRoot: path.resolve(process.env.STORAGE_ROOT ?? "/storage"),
  renderConcurrency: Math.max(1, Math.floor(Number(process.env.RENDER_CONCURRENCY ?? 4)) || 4),
  /** Videos rendered at the same time; each one already fans out over `renderConcurrency` tabs. */
  maxParallelRenders: Math.max(1, Math.floor(Number(process.env.RENDER_PARALLEL ?? 1)) || 1),
  fontsDir: path.join(ROOT, "assets", "fonts"),
  remotionEntry: path.join(ROOT, "remotion", "index.ts"),
};

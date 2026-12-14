import path from "node:path";
import dotenv from "dotenv";

dotenv.config({ path: path.join(process.cwd(), ".env.local"), quiet: true });
dotenv.config({ quiet: true });

import { ensureDirs, listProjects } from "../core/store";
import { recoverStaleDrafts } from "../format/store";
import { recoverStaleSamples } from "../format/samples";
import { startMediaServer } from "../media/server";
import { isSearchConfigured } from "../research/search";
import { fetchCatalog, localTtsBase } from "../tts/catalog";
import { recoverStaleJobs } from "../pipeline/producer";
import { listWorkerJobs, runWorkerJob, type WorkerJob } from "./jobs";
import {
  JobScheduler,
  positiveInt,
  renderConcurrencyForPosts,
} from "./scheduler";

const PORT = Number(process.env.MEDIA_PORT ?? 3987);
const BASE = `http://127.0.0.1:${PORT}`;

async function main(): Promise<void> {
  await ensureDirs();

  const limits = {
    sample: positiveInt(process.env.SAMPLE_CONCURRENCY, 1),
    format: positiveInt(process.env.FORMAT_CONCURRENCY, 1),
    plan: positiveInt(process.env.PLAN_CONCURRENCY, 2),
    post: positiveInt(process.env.POST_CONCURRENCY, 2),
  };
  const scheduler = new JobScheduler<WorkerJob>({
    limits,
    list: listWorkerJobs,
    run: (job) => runWorkerJob(job, BASE, renderConcurrencyForPosts()),
    onError: (error, job) => {
      console.error(`[worker] job lỗi${job ? ` (${job.id})` : ""}:`, error);
    },
  });

  let media: Awaited<ReturnType<typeof startMediaServer>>;
  try {
    media = await startMediaServer(PORT, () => ({
      jobs: scheduler.status(),
      renderConcurrency: renderConcurrencyForPosts(),
    }));
  } catch (error) {
    const code = (error as NodeJS.ErrnoException).code;
    if (code === "EADDRINUSE") {
      console.error(
        `[worker] Port ${PORT} đang bị chiếm. Có thể một worker khác đang chạy — tắt nó trước khi chạy worker mới.`,
      );
      process.exit(1);
    }
    throw error;
  }

  const projects = await listProjects();
  await recoverStaleJobs(projects);
  await recoverStaleSamples();
  await recoverStaleDrafts();

  console.log(`[worker] media server: ${media.base}`);
  console.log(
    `[worker] sẵn sàng · ${projects.length} project · song song plan=${limits.plan} post=${limits.post} sample=${limits.sample} format=${limits.format} · MOCK_AGENTS=${
      process.env.MOCK_AGENTS === "1" ? "on" : "off"
    } · MOCK_TTS=${process.env.MOCK_TTS === "1" ? "on" : "off"}`,
  );
  if (!process.env.OPENAI_API_KEY?.trim()) {
    console.warn("[worker] Chưa có OPENAI_API_KEY — Agent 01/02 sẽ lỗi khi chạy.");
  }
  if (process.env.MOCK_AGENTS !== "1" && !isSearchConfigured()) {
    console.warn(
      "[worker] Chưa cấu hình tìm kiếm web — Agent 00 sẽ viết từ kiến thức sẵn có.",
    );
  }

  const provider = (process.env.TTS_PROVIDER?.trim() || "local").toLowerCase();
  if (provider === "local" && process.env.MOCK_TTS !== "1") {
    const base = localTtsBase();
    const catalog = await fetchCatalog({ timeoutMs: 30_000 });
    if (catalog.online) {
      console.log(
        `[worker] TTS local: ${base} · ${catalog.engines
          .map((engine) => `${engine.id}(${engine.available ? "ok" : "off"})`)
          .join(" ")}`,
      );
    } else {
      console.warn(
        `[worker] TTS sidecar chưa sẵn sàng tại ${base} — bước giọng đọc sẽ lỗi cho tới khi service chạy.`,
      );
    }
  } else if (!process.env.ELEVENLABS_API_KEY?.trim() && process.env.MOCK_TTS !== "1") {
    console.warn("[worker] Chưa có ELEVENLABS_API_KEY — bước giọng đọc sẽ lỗi.");
  }

  let stopping = false;

  const shutdown = async () => {
    if (stopping) return;
    stopping = true;
    const waitMs = positiveInt(process.env.WORKER_SHUTDOWN_WAIT_MS, 15_000);
    console.log(`[worker] đang dừng (chờ tối đa ${Math.round(waitMs / 1000)}s)…`);
    await scheduler.stop(waitMs);
    await media.close().catch(() => undefined);
    process.exit(0);
  };
  process.on("SIGINT", shutdown);
  process.on("SIGTERM", shutdown);

  scheduler.start();
  console.log("[worker] đang chờ job…");
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

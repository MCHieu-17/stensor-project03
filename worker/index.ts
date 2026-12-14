import path from "node:path";
import dotenv from "dotenv";

dotenv.config({ path: path.join(process.cwd(), ".env.local"), quiet: true });
dotenv.config({ quiet: true });

import { ensureDirs, listProjects } from "../lib/store";
import { startMediaServer } from "../lib/media/server";
import { isSearchConfigured } from "../lib/search";
import { fetchCatalog, localTtsBase } from "../lib/tts/catalog";
import {
  nextJob,
  processPlanning,
  processPost,
  recoverStaleJobs,
} from "../lib/pipeline/producer";
import { sleep } from "../lib/util";

const PORT = Number(process.env.MEDIA_PORT ?? 3987);
const BASE = `http://127.0.0.1:${PORT}`;

async function main(): Promise<void> {
  await ensureDirs();

  let media: Awaited<ReturnType<typeof startMediaServer>>;
  try {
    media = await startMediaServer(PORT);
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

  console.log(`[worker] media server: ${media.base}`);
  console.log(
    `[worker] sẵn sàng · ${projects.length} project · MOCK_AGENTS=${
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

  let idleLogged = false;
  let stopping = false;

  const shutdown = async () => {
    if (stopping) return;
    stopping = true;
    console.log("[worker] đang dừng…");
    await media.close().catch(() => undefined);
    process.exit(0);
  };
  process.on("SIGINT", shutdown);
  process.on("SIGTERM", shutdown);

  while (!stopping) {
    let job;
    try {
      const fresh = await listProjects();
      job = await nextJob(fresh);
    } catch (error) {
      console.error("[worker] không đọc được hàng đợi:", error);
      await sleep(2000);
      continue;
    }

    if (!job) {
      if (!idleLogged) {
        console.log("[worker] đang chờ job…");
        idleLogged = true;
      }
      await sleep(1200);
      continue;
    }

    idleLogged = false;
    console.log(`[worker] job ${job.kind} · ${job.projectId}`);
    try {
      if (job.kind === "plan") {
        await processPlanning(job.projectId, job.attemptId);
      } else {
        await processPost(job.projectId, job.postId, BASE);
      }
    } catch (error) {
      console.error("[worker] job lỗi:", error);
      await sleep(1000);
    }
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

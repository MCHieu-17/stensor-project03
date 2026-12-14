import fs from "node:fs/promises";
import path from "node:path";
import { makeCancelSignal } from "@remotion/renderer";
import { PLANNER_BRIEFS, runPlanner } from "../agents/planner";
import { repairVariant, rewriteChapter } from "../agents/repair";
import { runSpecWriter } from "../agents/specWriter";
import { synthesizeChapter } from "../media/tts";
import { collectResearch } from "../research/collect";
import type { ResearchBundle, ResearchMeta, ResearchPolicy } from "../research/schema";
import { applySourcePolicy } from "../research/sources";
import { writeResearchRecord } from "../research/store";
import { buildSrt } from "../media/srt";
import { readSettings } from "../core/settings";
import { buildExplainerProps, totalSeconds } from "../video/build";
import { countWords, lintPlan, lintPlanFinal, normalizeHashtags } from "../video/lint";
import { normalizePlanVariant } from "../video/normalize";
import { PLATFORM_LABEL, type PlanVariant } from "../video/spec";
import { DEFAULT_PROFILE } from "../format/defaults";
import { resolveProfile } from "../format/store";
import type { FormatProfile } from "../format/schema";
import { limitsForProfile } from "../video/limits";
import { assertSpeakable, endsCompleteSentence, hasEllipsis } from "../video/text";
import { renderExplainerStill, renderExplainerVideo } from "../render/renderVideo";
import {
  CACHE_DIR,
  ROOT,
  addEvent,
  ensureProjectSubdirs,
  getProject,
  mutateProject,
  projectDir,
} from "../core/store";
import type { PlanAttempt, Post, Project } from "../core/types";
import { nowIso, sha256, truncate } from "../core/util";

const TRACKED_STATUSES = ["writing_spec", "synthesizing", "rendering"];

/* ------------------------------------------------------------------ */
/* Helpers                                                             */
/* ------------------------------------------------------------------ */

async function patchPost(
  projectId: string,
  postId: string,
  patch: Partial<Post>,
): Promise<void> {
  await mutateProject(projectId, (project) => {
    const post = project.posts.find((p) => p.id === postId);
    if (!post) return;
    Object.assign(post, patch, { updatedAt: nowIso() });
  });
}

function progressThrottle(ms: number, cb: (value: number) => void) {
  let last = 0;
  return (value: number) => {
    const now = Date.now();
    if (now - last >= ms) {
      last = now;
      cb(value);
    }
  };
}

async function pathExists(file: string): Promise<boolean> {
  try {
    await fs.access(file);
    return true;
  } catch {
    return false;
  }
}

let bgmCache: { key: string; url: string } | null = null;

async function prepareBgm(mediaBase: string): Promise<string | null> {
  const raw = process.env.BGM_PATH?.trim();
  if (!raw) return null;
  if (bgmCache) return bgmCache.url;

  const source = path.isAbsolute(raw) ? raw : path.join(ROOT, raw);
  try {
    const stat = await fs.stat(source);
    const ext = path.extname(source) || ".mp3";
    const key = sha256(`${source}:${stat.size}:${stat.mtimeMs}`);
    const destDir = path.join(CACHE_DIR, "bgm");
    await fs.mkdir(destDir, { recursive: true });
    const dest = path.join(destDir, `${key}${ext}`);
    if (!(await pathExists(dest))) await fs.copyFile(source, dest);
    bgmCache = { key, url: `${mediaBase}/bgm/${key}${ext}` };
    return bgmCache.url;
  } catch (error) {
    console.warn(`[producer] Không đọc được BGM_PATH (${raw}):`, error);
    return null;
  }
}

/* ------------------------------------------------------------------ */
/* Planning (Agent 01)                                                 */
/* ------------------------------------------------------------------ */

type PreparedPlan = {
  variant: PlanVariant | null;
  failures: string[];
  adjustments: string[];
};

function errorText(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

function labelFor(variant: PlanVariant): string {
  return PLATFORM_LABEL[variant.platform];
}

function chaptersNeedingRewrite(variant: PlanVariant, limits: ReturnType<typeof limitsForProfile>): number[] {
  const last = variant.outline.length - 1;
  const indexes: number[] = [];
  variant.outline.forEach((chapter, index) => {
    const min = index === last ? limits.lastChapterWordsMin : limits.narrationWordsMin;
    const words = countWords(chapter.narration);
    if (
      words < min ||
      words > limits.narrationWordsMax ||
      chapter.narration.length > limits.captionCharsMax ||
      hasEllipsis(chapter.narration) ||
      !endsCompleteSentence(chapter.narration)
    ) {
      indexes.push(index);
    }
  });
  return indexes;
}

/**
 * A variant is repaired chapter by chapter (only failing fields are sent).
 * Over-budget narration is always rewritten by the model; it is never cut
 * deterministically, because a truncated sentence produces broken audio.
 */
async function prepareVariant(
  variant: PlanVariant,
  profile: FormatProfile,
  research?: ResearchBundle | null,
): Promise<PreparedPlan> {
  const limits = limitsForProfile(profile);
  const label = labelFor(variant);
  const failures: string[] = [];
  const adjustments: string[] = [];
  let current: PlanVariant = {
    ...variant,
    hashtags: normalizeHashtags(variant.hashtags),
  };
  const maxRepairs = 7;
  let repairs = 0;

  while (repairs < maxRepairs) {
    const rewriteIndexes = chaptersNeedingRewrite(current, limits);
    if (rewriteIndexes.length) {
      let failed = false;
      for (const index of rewriteIndexes) {
        try {
          const narration = await rewriteChapter({
            chapter: current.outline[index],
            index,
            total: current.outline.length,
            label,
            profile,
            research,
          });
          if (!narration) {
            failed = true;
            break;
          }
          current = {
            ...current,
            outline: current.outline.map((chapter, chapterIndex) =>
              chapterIndex === index ? { ...chapter, narration } : chapter,
            ),
          };
        } catch (error) {
          adjustments.push(
            `${label}: không viết lại được chương ${index + 1} — ${truncate(errorText(error), 240)}.`,
          );
          failed = true;
          break;
        }
      }
      repairs += 1;
      if (failed) {
        adjustments.push(`${label}: dừng vì không viết lại được chương quá ngân sách.`);
        break;
      }
      adjustments.push(`${label}: viết lại ${rewriteIndexes.length} chương theo ngân sách từ.`);
      continue;
    }

    const problems = lintPlan(current, limits);
    if (!problems.length) break;
    if (repairs >= maxRepairs) break;

    const before = JSON.stringify(current);
    try {
      const repaired = await repairVariant({
        variant: current,
        problems,
        label,
        profile,
        research,
      });
      repairs += 1;
      adjustments.push(`${label}: sửa ${problems.length} lỗi (vòng ${repairs}).`);
      if (JSON.stringify(repaired) === before) {
        adjustments.push(`${label}: model trả lại nội dung cũ; dừng sửa để tránh video lỗi.`);
        current = repaired;
        break;
      }
      current = repaired;
    } catch (error) {
      adjustments.push(
        `${label}: LLM không sửa được — ${truncate(errorText(error), 300)}; dừng để tránh video lỗi.`,
      );
      break;
    }
  }

  const normalized = normalizePlanVariant(current, limits);
  adjustments.push(...normalized.notes.map((note) => `${label}: ${note}`));

  if (normalized.overflowChapters.length) {
    failures.push(
      `${label}: chương ${normalized.overflowChapters.join(", ")} vẫn vượt ngân sách sau khi viết lại; bỏ phương án này để không đưa câu bị cắt vào video.`,
    );
    return { variant: null, failures, adjustments };
  }

  const remaining = lintPlan(normalized.variant, limits);
  if (remaining.length) {
    failures.push(`${label}: còn lỗi sau khi sửa — ${remaining.join(" ")}`);
    return { variant: null, failures, adjustments };
  }

  const applied = applySourcePolicy(
    normalized.variant,
    research,
    profile.sourcePolicy.maxCreditedChapters,
  );
  if (applied.dropped > 0) {
    adjustments.push(`${label}: bỏ ${applied.dropped} nguồn không khớp dữ liệu đã tìm.`);
  }

  const finalProblems = lintPlanFinal(applied.variant, limits);
  if (finalProblems.length) {
    failures.push(`${label}: còn lỗi sau khi sửa — ${finalProblems.join(" ")}`);
    return { variant: null, failures, adjustments };
  }

  return { variant: applied.variant, failures, adjustments };
}

/**
 * Shared by the worker and the `check:plan` script:
 * generate A/B/C in parallel, repair each one, normalize, then lint.
 */
export async function generateAndPreparePlans(input: {
  idea: string;
  feedback?: string;
  previous?: PlanVariant[];
  research?: ResearchBundle | null;
  profile?: FormatProfile;
}): Promise<{ variants: PlanVariant[]; failures: string[]; adjustments: string[] }> {
  const profile = input.profile ?? DEFAULT_PROFILE;
  const { variants: generated, failures: generationFailures } = await runPlanner(
    input,
    profile,
  );
  const failures = generationFailures.map(
    (failure) => `${failure.label}: không tạo được — ${truncate(failure.error, 400)}`,
  );
  if (!generated.length) return { variants: [], failures, adjustments: [] };

  const prepared = await Promise.all(
    generated.map((variant) => prepareVariant(variant, profile, input.research)),
  );
  const variants: PlanVariant[] = [];
  const adjustments: string[] = [];

  for (const item of prepared) {
    failures.push(...item.failures);
    adjustments.push(...item.adjustments);
    if (item.variant) variants.push(item.variant);
  }

  return { variants, failures, adjustments };
}

function researchEvent(meta: ResearchMeta): string {
  if (meta.status === "done") {
    return `Đã tham khảo ${meta.sourceCount ?? 0} nguồn cho kịch bản.`;
  }
  if (meta.status === "failed") {
    return "Chưa tìm được thông tin mới; vẫn viết kịch bản từ kiến thức sẵn có.";
  }
  if (meta.reason?.includes("hạn mức")) {
    return "Đã chạm hạn mức tìm kiếm; vẫn viết kịch bản từ kiến thức sẵn có.";
  }
  if (meta.reason?.includes("Chưa cấu hình")) {
    return "Chưa cấu hình tìm kiếm web; viết từ kiến thức sẵn có.";
  }
  if (meta.policy === "off") {
    return "Đã tắt tìm thông tin web cho dự án này.";
  }
  if (meta.needsSearch === false) {
    return "Đã kiểm tra: chủ đề này không cần thêm nguồn.";
  }
  return "Đã bỏ qua bước tìm thông tin web.";
}

async function setResearchMeta(
  projectId: string,
  attemptId: string,
  meta: ResearchMeta,
  event?: string,
): Promise<void> {
  await mutateProject(projectId, (project) => {
    project.research = {
      policy: meta.policy,
      status: meta.status,
      needsSearch: meta.needsSearch,
      reason: meta.reason,
      sourceCount: meta.sourceCount,
      credits: meta.credits,
      cached: meta.cached,
      error: meta.error,
      attemptId,
      at: nowIso(),
    };
    if (event) addEvent(project, event);
  });
}

/**
 * Agent 00 decides whether this idea needs web research. The result is written
 * to the project folder for reproducibility; a failure never blocks planning.
 */
async function prepareResearchForAttempt(
  project: Project,
  attempt: PlanAttempt,
): Promise<ResearchBundle | null> {
  const policy: ResearchPolicy = project.research?.policy ?? "auto";
  const mode = (process.env.RESEARCH_MODE?.trim() || "auto").toLowerCase();

  if (policy === "off" || mode === "off" || process.env.MOCK_AGENTS === "1") {
    const reason =
      policy === "off"
        ? "Dự án đang tắt tìm thông tin web."
        : mode === "off"
          ? "Tính năng tìm thông tin web đang tắt."
          : "Chế độ thử nghiệm, không gọi tìm kiếm web.";
    await setResearchMeta(
      project.id,
      attempt.id,
      { policy, status: "skipped", needsSearch: false, reason },
      policy === "off" ? undefined : "Đã bỏ qua bước tìm thông tin web.",
    );
    return null;
  }

  await setResearchMeta(
    project.id,
    attempt.id,
    { policy, status: "running" },
    "Đang kiểm tra thông tin mới…",
  );

  let result: Awaited<ReturnType<typeof collectResearch>>;
  try {
    result = await collectResearch({
      idea: project.idea,
      feedback: attempt.feedback,
      policy,
    });
  } catch (error) {
    const message = truncate(errorText(error), 500);
    console.error("[research]", message);
    await setResearchMeta(
      project.id,
      attempt.id,
      {
        policy,
        status: "failed",
        needsSearch: true,
        reason: "Chưa tìm được thông tin mới; vẫn viết kịch bản từ kiến thức sẵn có.",
        error: message,
      },
      "Chưa tìm được thông tin mới; vẫn viết kịch bản từ kiến thức sẵn có.",
    );
    if (mode === "required") throw new Error(message);
    return null;
  }

  try {
    await writeResearchRecord(project.id, attempt.id, result.record);
  } catch (error) {
    console.warn("[research] không lưu được research record:", error);
  }

  const meta: ResearchMeta = { ...result.meta, attemptId: attempt.id };
  await setResearchMeta(project.id, attempt.id, meta, researchEvent(meta));

  if (mode === "required" && meta.status !== "done") {
    throw new Error(meta.reason || "Không tìm được thông tin web theo yêu cầu.");
  }

  return result.record.bundle ?? null;
}

export async function processPlanning(projectId: string, attemptId: string): Promise<void> {
  const project = await getProject(projectId);
  if (!project) return;
  const attempt = project.attempts.find((a) => a.id === attemptId);
  if (!attempt || attempt.status !== "pending") return;

  await mutateProject(projectId, (p) => {
    const a = p.attempts.find((x) => x.id === attemptId);
    if (!a) return;
    a.status = "running";
    a.updatedAt = nowIso();
    addEvent(p, `Đang viết kế hoạch (v${a.version})…`);
  });

  try {
    const previous = project.attempts
      .filter((a) => a.id !== attemptId)
      .flatMap((a) => a.variants)
      .slice(-6);

    const profile = await resolveProfile(attempt.formatVersion ?? project.formatVersion);
    const research = await prepareResearchForAttempt(project, attempt);

    const { variants, failures, adjustments } = await generateAndPreparePlans({
      idea: project.idea,
      feedback: attempt.feedback,
      previous,
      research,
      profile,
    });

    if (adjustments.length) {
      console.log(`[agent01] đã chuẩn hoá:\n${adjustments.join("\n")}`);
    }

    if (!variants.length) {
      throw new Error(
        `Không tạo được phương án nào đạt yêu cầu.\n${
          failures.join("\n") || "Model không trả về nội dung."
        }`,
      );
    }

    const warning = failures.length
      ? `Chỉ tạo được ${variants.length}/${PLANNER_BRIEFS.length} phương án:\n${failures.join("\n")}`
      : undefined;

    await mutateProject(projectId, (p) => {
      const a = p.attempts.find((x) => x.id === attemptId);
      if (!a) return;
      a.status = "done";
      a.updatedAt = nowIso();
      a.variants = variants;
      a.error = warning;
      p.activeAttemptId = attemptId;
      addEvent(
        p,
        `Đã xong ${variants.length}/${PLANNER_BRIEFS.length} phương án — chờ bạn chọn.`,
      );
    });
  } catch (error) {
    const message = truncate(errorText(error), 2000);
    console.error("[agent01]", message);
    await mutateProject(projectId, (p) => {
      const a = p.attempts.find((x) => x.id === attemptId);
      if (!a) return;
      a.status = "failed";
      a.updatedAt = nowIso();
      a.error = message;
      addEvent(p, "Không tạo được kế hoạch.");
    });
  }
}

/* ------------------------------------------------------------------ */
/* Production (Agent 02 → TTS → Remotion)                              */
/* ------------------------------------------------------------------ */

export async function processPost(
  projectId: string,
  postId: string,
  mediaBase: string,
  options: { renderConcurrency?: number } = {},
): Promise<void> {
  const project = await getProject(projectId);
  if (!project) return;
  let post = project.posts.find((p) => p.id === postId);
  if (!post || post.status !== "queued") return;
  const variantTitle = post.variant.title;
  const profile = await resolveProfile(post.formatVersion ?? project.formatVersion);

  await ensureProjectSubdirs(projectId);
  const dir = projectDir(projectId);
  const quickFix = post.queuedReason === "quick_fix";
  const feedback = quickFix ? post.review?.feedback : undefined;
  const settings = await readSettings();
  const voice = post.voice ?? settings.tts;
  if (!post.voice) await patchPost(projectId, postId, { voice });

  try {
    /* 1. visuals -------------------------------------------------- */
    let spec = post.spec;
    if (!spec || quickFix) {
      await patchPost(projectId, postId, {
        status: "writing_spec",
        progress: 0.03,
        note: "Đang thiết kế hình ảnh…",
        error: undefined,
        cancelRequested: false,
      });
      spec = await runSpecWriter({ variant: post.variant, feedback, profile });
      await patchPost(projectId, postId, {
        spec,
        status: "synthesizing",
        progress: 0.08,
        note: "Đang tạo giọng đọc…",
      });
    }

    /* 2. voice ---------------------------------------------------- */
    const chapters = spec.chapters;
    for (let i = 0; i < chapters.length; i += 1) {
      assertSpeakable(chapters[i].narration, `Chương ${i + 1}`);
    }
    const tts = [];
    for (let i = 0; i < chapters.length; i += 1) {
      const current = await getProject(projectId);
      if (current?.posts.find((p) => p.id === postId)?.cancelRequested) {
        throw new Error("Đã huỷ theo yêu cầu.");
      }
      await patchPost(projectId, postId, {
        status: "synthesizing",
        progress: 0.08 + (0.32 * i) / chapters.length,
        note: `Giọng đọc ${i + 1}/${chapters.length}`,
      });
      const result = await synthesizeChapter({
        text: chapters[i].narration,
        previousText: i > 0 ? chapters[i - 1].narration : undefined,
        nextText: i < chapters.length - 1 ? chapters[i + 1].narration : undefined,
        index: i,
        voice,
      });
      tts.push(result);
    }

    const audioMeta = tts.map((result, index) => ({
      index,
      cacheKey: result.cacheKey,
      file: result.file,
      durationSec: result.durationSec,
      alignment: result.alignment ?? null,
    }));

    await patchPost(projectId, postId, {
      audio: audioMeta,
      status: "rendering",
      progress: 0.44,
      note: "Đang dựng video…",
    });

    /* 3. render --------------------------------------------------- */
    const bgmSrc = await prepareBgm(mediaBase);
    const props = buildExplainerProps({
      spec,
      audio: tts.map((result) => ({
        url: `${mediaBase}/tts/${path.basename(result.file)}`,
        durationSec: result.durationSec,
        alignment: result.alignment,
      })),
      mediaBase,
      bgmSrc,
      brand: process.env.BRAND_NAME?.trim() || undefined,
      format: profile,
    });

    const plannedSec = totalSeconds(props);
    if (plannedSec >= profile.limits.durationSecMax) {
      throw new Error(
        `Video dự kiến ${Math.round(plannedSec)} giây, vượt giới hạn dưới ${
          profile.limits.durationSecMax
        } giây. Hãy lên kế hoạch lại với ít chữ hơn.`,
      );
    }

    const videoRel = `renders/${postId}.mp4`;
    const videoAbs = path.join(dir, videoRel);
    const { cancelSignal, cancel } = makeCancelSignal();

    let cancelled = false;
    const watcher = setInterval(async () => {
      if (cancelled) return;
      try {
        const fresh = await getProject(projectId);
        if (fresh?.posts.find((p) => p.id === postId)?.cancelRequested) {
          cancelled = true;
          cancel();
        }
      } catch {
        /* ignore */
      }
    }, 2000);

    const report = progressThrottle(1600, (value) => {
      void patchPost(projectId, postId, {
        progress: value,
        note: `Đang dựng video ${Math.round((value - 0.44) / 0.51 * 100)}%`,
      });
    });

    try {
      await renderExplainerVideo({
        props,
        outputFile: videoAbs,
        cancelSignal,
        concurrency: options.renderConcurrency,
        onProgress: (value) => report(0.44 + value * 0.51),
      });
    } finally {
      clearInterval(watcher);
    }

    if (cancelled) throw new Error("Đã huỷ theo yêu cầu.");

    /* 4. thumbnails + subtitles ----------------------------------- */
    await patchPost(projectId, postId, {
      progress: 0.96,
      note: "Đang tạo thumbnail…",
    });

    const total = props.chapters.reduce((sum, c) => sum + c.durationInFrames, 0);
    const thumbs: string[] = [];
    const stillFrames = [0.18, 0.55, 0.85].map((ratio) =>
      Math.max(1, Math.min(total - 2, Math.round(total * ratio))),
    );
    for (let i = 0; i < stillFrames.length; i += 1) {
      const rel = `renders/${postId}-${i + 1}.jpg`;
      try {
        await renderExplainerStill({
          props,
          outputFile: path.join(dir, rel),
          frame: stillFrames[i],
        });
        thumbs.push(rel);
      } catch (error) {
        console.warn("[producer] thumbnail lỗi:", error);
      }
    }

    const srtRel = `renders/${postId}.srt`;
    await fs.writeFile(path.join(dir, srtRel), buildSrt(props.chapters), "utf8");

    await patchPost(projectId, postId, {
      status: "ready",
      progress: 1,
      note: "Video đã sẵn sàng.",
      videoFile: videoRel,
      posterFile: thumbs[0],
      thumbFiles: thumbs,
      srtFile: srtRel,
      durationSec: totalSeconds(props),
      error: undefined,
      cancelRequested: false,
    });

    await mutateProject(projectId, (p) => {
      addEvent(p, `Đã dựng xong video "${variantTitle}".`);
    });
  } catch (error) {
    const message = truncate(error instanceof Error ? error.message : String(error), 900);
    console.error("[producer]", message);
    await patchPost(projectId, postId, {
      status: "failed",
      progress: 0,
      note: "Dựng video thất bại.",
      error: message,
      cancelRequested: false,
    });
    await mutateProject(projectId, (p) => {
      addEvent(p, "Một video bị lỗi khi sản xuất.");
    });
  }
}

/* ------------------------------------------------------------------ */
/* Worker loop helpers                                                 */
/* ------------------------------------------------------------------ */

export type Job =
  | { kind: "plan"; projectId: string; attemptId: string }
  | { kind: "post"; projectId: string; postId: string };

export type QueuedJob = Job & { id: string; createdAt: string };

/** All claimable jobs, oldest first. The scheduler groups them by kind. */
export function listJobs(projects: Project[]): QueuedJob[] {
  const jobs: QueuedJob[] = [];
  for (const project of projects) {
    for (const attempt of project.attempts) {
      if (attempt.status !== "pending") continue;
      jobs.push({
        kind: "plan",
        id: `plan:${project.id}:${attempt.id}`,
        createdAt: attempt.createdAt,
        projectId: project.id,
        attemptId: attempt.id,
      });
    }
    for (const post of project.posts) {
      if (post.status !== "queued") continue;
      jobs.push({
        kind: "post",
        id: `post:${project.id}:${post.id}`,
        createdAt: post.createdAt,
        projectId: project.id,
        postId: post.id,
      });
    }
  }
  return jobs.sort((a, b) => a.createdAt.localeCompare(b.createdAt));
}

/** Called on worker boot: jobs interrupted by a crash go back to the queue. */
export async function recoverStaleJobs(projects: Project[]): Promise<void> {
  for (const project of projects) {
    const staleAttempts = project.attempts.filter((a) => a.status === "running").length;
    const stalePosts = project.posts.filter((p) => TRACKED_STATUSES.includes(p.status)).length;
    if (!staleAttempts && !stalePosts) continue;

    await mutateProject(project.id, (p) => {
      for (const attempt of p.attempts) {
        if (attempt.status === "running") {
          attempt.status = "pending";
          attempt.updatedAt = nowIso();
        }
      }
      for (const post of p.posts) {
        if (TRACKED_STATUSES.includes(post.status)) {
          post.status = "queued";
          post.queuedReason = "retry";
          post.note = "Khôi phục sau khi worker khởi động lại.";
          post.updatedAt = nowIso();
        }
      }
      addEvent(p, "Worker khởi động lại, đã đưa các job dở vào lại hàng đợi.");
    });
  }
}

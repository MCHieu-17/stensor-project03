import { completeJson, isMockAgents } from "../llm/client";
import { DEFAULT_PROFILE } from "../format/defaults";
import type { FormatProfile } from "../format/schema";
import type { ResearchBundle } from "../research/schema";
import { planVariantSchema, type Platform, type PlanVariant } from "../video/spec";
import { buildPlannerSystem, buildPlannerUser, type PlannerBrief } from "./prompts";
import { mockPlans } from "./mock";

export const PLANNER_BRIEFS: PlannerBrief[] = [
  {
    key: "A",
    platform: "tiktok",
    platformLabel: "TikTok",
    hookStyle:
      'Mở bằng CÂU HỎI hoặc tình huống quen thuộc kiểu "bạn có bao giờ...". Giữ giọng gần gũi, đời thường.',
  },
  {
    key: "B",
    platform: "reels",
    platformLabel: "Instagram Reels",
    hookStyle:
      "Mở bằng MỘT CON SỐ hoặc một sự thật gây bất ngờ. Nêu con số ngay câu đầu, giải thích ở các chương sau.",
  },
  {
    key: "C",
    platform: "shorts",
    platformLabel: "YouTube Shorts",
    hookStyle:
      'Mở bằng SO SÁNH trước–sau hoặc cấu trúc "không phải X mà là Y". Tạo khoảng trống thông tin để người xem ở lại.',
  },
];

export type PlannerFailure = {
  platform: Platform;
  label: string;
  error: string;
};

export type PlannerResult = {
  variants: PlanVariant[];
  failures: PlannerFailure[];
};

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

type PlannerInput = {
  idea: string;
  feedback?: string;
  previous?: PlanVariant[];
  research?: ResearchBundle | null;
};

async function generateVariant(
  brief: PlannerBrief,
  input: PlannerInput,
  profile: FormatProfile,
  temperature = 0.7,
): Promise<PlanVariant> {
  const hasResearch = Boolean(input.research?.sources.length);
  return completeJson({
    label: `agent01-plan-${brief.key}`,
    system: buildPlannerSystem(brief, hasResearch, profile),
    user: buildPlannerUser({ ...input, brief }),
    schema: planVariantSchema,
    temperature,
  });
}

function isRetryablePlanError(error: unknown): boolean {
  const message = errorMessage(error);
  if (/(^|\s)(401|402|403|404|429)(\s|:)/.test(message)) return false;
  if (/ECONN|ENOTFOUND|timeout|fetch failed/i.test(message)) return false;
  return /json|schema|too big|too small|invalid|hợp lệ|truncat|cut/i.test(message);
}

/**
 * JSON/schema failures are worth one targeted retry for the same brief.
 * Auth, quota and model errors are not: they would fail again.
 */
async function generateVariantWithRetry(
  brief: PlannerBrief,
  input: PlannerInput,
  profile: FormatProfile,
): Promise<PlanVariant> {
  try {
    return await generateVariant(brief, input, profile);
  } catch (error) {
    if (!isRetryablePlanError(error)) throw error;

    const hint = [
      `Lần trước JSON không hợp lệ: ${errorMessage(error).slice(0, 400)}`,
      `Hãy trả về DUY NHẤT một JSON object đúng shape, đủ ${profile.limits.chapters} chương; angle ≤${profile.limits.angleCharsMax} ký tự, caption ≤${profile.limits.postCaptionWordsMax} từ.`,
    ].join("\n");

    console.warn(`[agent01] ${brief.key} JSON/schema lỗi, thử lại 1 lần.`);
    return generateVariant(
      brief,
      {
        ...input,
        feedback: [input.feedback?.trim(), hint].filter(Boolean).join("\n\n"),
      },
      profile,
      0.5,
    );
  }
}

/**
 * Three independent calls (A/B/C) instead of one giant 3-variant call:
 * smaller outputs follow the numeric budget much more reliably, and one
 * failure does not destroy the other two plans.
 */
export async function runPlanner(
  input: PlannerInput,
  profile: FormatProfile = DEFAULT_PROFILE,
): Promise<PlannerResult> {
  if (isMockAgents()) return { variants: mockPlans(input.idea, input.feedback), failures: [] };

  const settled = await Promise.allSettled(
    PLANNER_BRIEFS.map((brief) => generateVariantWithRetry(brief, input, profile)),
  );

  const variants: PlanVariant[] = [];
  const failures: PlannerFailure[] = [];

  settled.forEach((result, index) => {
    const brief = PLANNER_BRIEFS[index];
    if (result.status === "fulfilled") {
      variants.push(result.value);
    } else {
      failures.push({
        platform: brief.platform,
        label: brief.platformLabel,
        error: errorMessage(result.reason),
      });
    }
  });

  return { variants, failures };
}

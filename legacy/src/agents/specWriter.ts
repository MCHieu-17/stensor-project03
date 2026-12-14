import { completeJson, isMockAgents } from "../llm/client";
import { agent02OutputSchema, type PlanVariant, type VideoSpec } from "../video/spec";
import { cleanNarration, lintSpec } from "../video/lint";
import { buildSpecSystem, buildSpecUser } from "./prompts";
import { DEFAULT_PROFILE } from "../format/defaults";
import type { FormatProfile } from "../format/schema";
import { limitsForProfile } from "../video/limits";
import { mockSpec } from "./mock";

/**
 * Agent 02 — motion design.
 * The approved narration is copied verbatim; only visuals + highlights are new.
 * One semantic repair round is attempted when highlights don't match the text.
 */
export async function runSpecWriter(input: {
  variant: PlanVariant;
  feedback?: string;
  profile?: FormatProfile;
}): Promise<VideoSpec> {
  const profile = input.profile ?? DEFAULT_PROFILE;
  const { variant } = input;
  let feedback = input.feedback;
  let lastErrors: string[] = [];

  for (let attempt = 0; attempt < 2; attempt += 1) {
    const raw = isMockAgents()
      ? mockSpec(variant)
      : await renderSpec(variant, profile, feedback);

    const chapters = variant.outline.map((outline, index) => {
      const narration = cleanNarration(outline.narration);
      return {
        label: outline.label,
        narration,
        caption: narration,
        highlights: raw.chapters[index]?.highlights ?? [],
        source: outline.source,
        scene: raw.chapters[index]?.scene,
      };
    });

    if (chapters.some((c) => !c.scene)) {
      throw new Error("Agent 02 trả về thiếu scene cho một số chương.");
    }

    const spec: VideoSpec = {
      title: variant.title,
      chapters: chapters as VideoSpec["chapters"],
    };

    lastErrors = lintSpec(spec, variant.outline, limitsForProfile(profile));
    if (!lastErrors.length) return spec;

    console.warn("[agent02] spec lỗi, sửa lại:", lastErrors.join(" "));
    feedback = `${input.feedback ?? ""}\n\nBản trước mắc các lỗi sau, hãy sửa đúng:\n${lastErrors.join(
      "\n",
    )}\nLưu ý: mỗi highlight phải là chuỗi con chính xác (giữ nguyên dấu tiếng Việt) của lời thoại tương ứng.`;

    if (isMockAgents()) break;
  }

  throw new Error(`Spec không hợp lệ: ${lastErrors.join(" ")}`);
}

async function renderSpec(
  variant: PlanVariant,
  profile: FormatProfile,
  feedback?: string,
): Promise<VideoSpec> {
  const system = buildSpecSystem(profile);
  const user = buildSpecUser(variant);
  const result = await completeJson({
    label: "agent02-spec",
    system,
    user: feedback?.trim()
      ? `${user}\n\nFEEDBACK CHỈNH HÌNH ẢNH TỪ NGƯỜI DUYỆT (giữ nguyên lời thoại, chỉ đổi layout/props/highlights):\n${feedback.trim()}`
      : user,
    schema: agent02OutputSchema,
    temperature: 0.5,
  });

  if (result.chapters.length !== variant.outline.length) {
    throw new Error(
      `Agent 02 trả về ${result.chapters.length} chương, cần ${variant.outline.length}.`,
    );
  }

  return {
    title: variant.title,
    chapters: result.chapters.map((chapter, index) => ({
      label: variant.outline[index].label,
      narration: variant.outline[index].narration,
      caption: variant.outline[index].narration,
      highlights: chapter.highlights,
      source: variant.outline[index].source,
      scene: chapter.scene,
    })),
  };
}

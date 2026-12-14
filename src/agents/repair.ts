import { z } from "zod";
import { DEFAULT_PROFILE } from "../format/defaults";
import type { FormatProfile } from "../format/schema";
import { completeJson } from "../llm/client";
import { buildResearchBlock } from "../research/prompt";
import type { ResearchBundle } from "../research/schema";
import type { ChapterOutline, PlanVariant } from "../video/spec";
import { countWords } from "../video/lint";
import { endsCompleteSentence, hasEllipsis } from "../video/text";

const repairPatchSchema = z.object({
  caption: z.string().trim().min(10).max(1000).optional(),
  hashtags: z.array(z.string().trim().min(2).max(40)).min(1).max(10).optional(),
  whyItWorks: z.string().trim().min(10).max(600).optional(),
  chapters: z
    .array(
      z.object({
        index: z.number().int().min(1).max(12),
        narration: z.string().trim().min(10).max(900),
        visualIdea: z.string().trim().min(3).max(400).optional(),
        source: z.string().trim().max(200).optional(),
      }),
    )
    .max(12)
    .optional(),
});

export type RepairPatch = z.infer<typeof repairPatchSchema>;

function buildRepairSystem(profile: FormatProfile): string {
  const L = profile.limits;
  return `Bạn là biên tập viên sửa lỗi cho Agent 01 của kênh công nghệ "${profile.brand.wordmark}".
Bạn nhận một phương án đã viết và danh sách lỗi kỹ thuật. Nhiệm vụ: sửa ĐÚNG các lỗi đó.

NGUYÊN TẮC
- Không đổi góc tiếp cận, hook, title hay platform.
- Giữ nguyên thứ tự và ý chính của từng chương. Chỉ rút gọn hoặc mở rộng câu.
- Mỗi chương ${L.narrationWordsMin}–${L.narrationWordsMax} từ (chương cuối ≥${L.lastChapterWordsMin}), tối đa ${L.captionCharsMax} ký tự.
  Đích an toàn: 30 từ và 180 ký tự.
- Mỗi chương phải là câu hoàn chỉnh, kết thúc bằng dấu chấm, chấm hỏi hoặc chấm than.
  Tuyệt đối không dùng dấu ba chấm (...) hoặc (…), không bỏ lửng câu, không cắt giữa ý.
  Nếu chương quá dài, viết lại toàn bộ câu ngắn hơn nhưng giữ đủ ý.
- Caption đăng bài 25–40 từ (tối đa ${L.postCaptionWordsMax}), 1–2 câu, không hashtag.
- Không markdown, không emoji, không bullet.
- Chỉ trả về các trường cần sửa, không trả lại toàn bộ phương án.

ĐỊNH DẠNG ĐẦU RA (JSON patch)
{
  "caption": "chỉ khi caption đăng bài lỗi",
  "hashtags": ["chỉ khi hashtag lỗi"],
  "whyItWorks": "chỉ khi lỗi",
  "chapters": [
    {
      "index": 3,
      "narration": "lời thoại mới, ${L.narrationWordsMin}–${L.narrationWordsMax} từ, ≤${L.captionCharsMax} ký tự, câu hoàn chỉnh, không dấu ba chấm",
      "visualIdea": "giữ hoặc sửa ngắn (tuỳ chọn)",
      "source": "giữ hoặc sửa (tuỳ chọn)"
    }
  ]
}
"index" là số thứ tự chương (bắt đầu từ 1). Chỉ liệt kê các chương bị lỗi.`;
}

function buildRepairUser(
  variant: PlanVariant,
  problems: string[],
  label: string,
  research?: ResearchBundle | null,
): string {
  const chapters = variant.outline
    .map((chapter, index) => {
      return `${index + 1}. [${chapter.label}] ${countWords(chapter.narration)} từ / ${
        chapter.narration.length
      } ký tự\n"${chapter.narration}"`;
    })
    .join("\n\n");

  return `PHƯƠNG ÁN: ${label}
Title: ${variant.title}
Góc tiếp cận: ${variant.angle}
Hook: ${variant.hook}
Caption đăng bài hiện tại (${countWords(variant.caption)} từ / ${variant.caption.length} ký tự):
"${variant.caption}"
Hashtags: ${variant.hashtags.join(", ")}

LỖI CẦN SỬA
${problems.map((problem) => `- ${problem}`).join("\n")}

CÁC CHƯƠNG HIỆN TẠI
${chapters}
${
  research?.sources.length
    ? `\nTHÔNG TIN THAM KHẢO (chỉ dùng dữ kiện dưới đây khi cần sửa lời thoại):\n${buildResearchBlock(
        research,
      )}\n`
    : "\nKHÔNG CÓ THÔNG TIN THAM KHẢO: không thêm số liệu hoặc nguồn mới khi sửa.\n"
}
Hãy trả về JSON patch chỉ chứa các trường/chương cần sửa.`;
}

/** Applies a partial patch returned by the repair model. */
export function applyRepairPatch(variant: PlanVariant, patch: RepairPatch): PlanVariant {
  const next: PlanVariant = {
    ...variant,
    outline: variant.outline.map((chapter) => ({ ...chapter })),
  };

  if (patch.caption) next.caption = patch.caption;
  if (patch.hashtags?.length) next.hashtags = patch.hashtags;
  if (patch.whyItWorks) next.whyItWorks = patch.whyItWorks;

  for (const item of patch.chapters ?? []) {
    const chapter = next.outline[item.index - 1];
    if (!chapter) continue;
    chapter.narration = item.narration;
    if (item.visualIdea) chapter.visualIdea = item.visualIdea;
    if (item.source !== undefined) chapter.source = item.source || undefined;
  }

  return next;
}

/** Rewrites only the fields/chapters that failed the lint. */
export async function repairVariant(input: {
  variant: PlanVariant;
  problems: string[];
  label: string;
  research?: ResearchBundle | null;
  profile?: FormatProfile;
}): Promise<PlanVariant> {
  const patch = await completeJson({
    label: `agent01-repair-${input.label}`,
    system: buildRepairSystem(input.profile ?? DEFAULT_PROFILE),
    user: buildRepairUser(input.variant, input.problems, input.label, input.research),
    schema: repairPatchSchema,
    temperature: 0.3,
  });

  return applyRepairPatch(input.variant, patch);
}

const rewriteSchema = z.object({
  narration: z.string().trim().min(10).max(900),
});

function buildRewriteSystem(min: number, max: number, maxChars: number): string {
  return `Bạn là biên tập viên lời thoại cho video ngắn tiếng Việt.
Nhiệm vụ: viết lại ĐÚNG MỘT chương, chỉ trả về lời thoại mới.

YÊU CẦU BẮT BUỘC
- Độ dài phải nằm trong khoảng ${min}–${max} từ, tính bằng cách tách theo khoảng trắng.
  Không được ít hơn ${min} từ. Không được nhiều hơn ${max} từ. Đích an toàn: ${
    min + Math.min(2, Math.floor((max - min) / 2))
  } từ.
- Tối đa ${maxChars} ký tự.
- 1–3 câu hoàn chỉnh, kết thúc bằng dấu chấm, chấm hỏi hoặc chấm than.
- Tuyệt đối không dùng dấu ba chấm (...) hoặc (…), không bỏ lửng câu.
- Giữ nguyên ý chính và thông tin của chương gốc; không thêm số liệu, nguồn hoặc sự kiện mới.
- Giữ thuật ngữ tiếng Anh phổ biến; không markdown, không emoji, không bullet.
- Đếm số từ bằng cách đếm các cụm cách nhau bởi dấu cách. Đừng ước lượng.
- Nếu bản trước chỉ vượt 1–3 từ, hãy bỏ đúng 1–3 từ thay vì viết lại hoàn toàn.

ĐẦU RA
Chỉ trả về JSON: {"narration":"lời thoại mới"}`;
}

function buildRewriteUser(
  chapter: ChapterOutline,
  index: number,
  total: number,
  profile: FormatProfile,
  research?: ResearchBundle | null,
): string {
  const words = countWords(chapter.narration);
  return `CHƯƠNG ${index + 1}/${total} · nhãn: ${chapter.label}
Lời thoại hiện tại (${words} từ / ${chapter.narration.length} ký tự):
"${chapter.narration}"

${chapter.source ? `Nguồn được phép nhắc tới: ${chapter.source}\n` : ""}${
    research?.sources.length
      ? `\nTHÔNG TIN THAM KHẢO (chỉ dùng dữ kiện có trong đây, không thêm số mới):\n${buildResearchBlock(research)}\n`
      : "\nKHÔNG CÓ THÔNG TIN THAM KHẢO: không thêm số liệu hoặc tên nguồn mới.\n"
  }
Hãy viết lại chương này trong khoảng ${
    index === total - 1 ? profile.limits.lastChapterWordsMin : profile.limits.narrationWordsMin
  }–${profile.limits.narrationWordsMax} từ và tối đa ${
    profile.limits.captionCharsMax
  } ký tự. Trả về JSON đúng shape.`;
}

/**
 * Focused rewrite for a single chapter. General plan repair tends to echo the
 * original text when many chapters are over budget, so this call owns exactly
 * one chapter and validates the word count before accepting the answer.
 */
export async function rewriteChapter(input: {
  chapter: ChapterOutline;
  index: number;
  total: number;
  label: string;
  research?: ResearchBundle | null;
  profile?: FormatProfile;
}): Promise<string | null> {
  const profile = input.profile ?? DEFAULT_PROFILE;
  const isLast = input.index === input.total - 1;
  const min = isLast ? profile.limits.lastChapterWordsMin : profile.limits.narrationWordsMin;
  const max = profile.limits.narrationWordsMax;
  const maxChars = profile.limits.captionCharsMax;
  let previous: string | null = null;
  let feedback = "";

  for (let attempt = 0; attempt < 4; attempt += 1) {
    const suffix = feedback ? `\n\nLỖI LẦN TRƯỚC:\n${feedback}` : "";
    const previousBlock: string = previous
      ? `\n\nBẢN BẠN VỪA VIẾT (${countWords(previous)} từ / ${previous.length} ký tự):\n"${previous}"`
      : "";
    const result: { narration: string } = await completeJson({
      label: `agent01-rewrite-${input.label}-ch${input.index + 1}`,
      system: buildRewriteSystem(min, max, maxChars),
      user: `${buildRewriteUser(input.chapter, input.index, input.total, profile, input.research)}${previousBlock}${suffix}`,
      schema: rewriteSchema,
      temperature: 0.35,
    });

    const narration: string = result.narration.replace(/\s+/g, " ").trim();
    const words = countWords(narration);
    previous = narration;
    if (words < min) {
      feedback = `Bản vừa rồi có ${words} từ, còn thiếu ${min - words} từ. Hãy thêm một mệnh đề giải thích ngắn vào bản đó, không thêm ý mới.`;
      continue;
    }
    if (words > max) {
      feedback = `Bản vừa rồi có ${words} từ, vượt ${words - max} từ. Hãy bỏ đúng ${words - max}–${
        words - max + 1
      } từ khỏi bản đó (ưu tiên mệnh đề phụ) và giữ nguyên phần còn lại.`;
      continue;
    }
    if (narration.length > maxChars) {
      feedback = `Bản vừa rồi có ${narration.length} ký tự, vượt ${narration.length - maxChars} ký tự. Hãy rút ngắn bản đó.`;
      continue;
    }
    if (hasEllipsis(narration) || !endsCompleteSentence(narration)) {
      feedback = "Bản vừa rồi còn dấu ba chấm hoặc chưa kết thúc bằng dấu câu. Hãy viết lại thành câu hoàn chỉnh.";
      continue;
    }
    return narration;
  }

  console.warn(
    `[agent01] không viết lại được chương ${input.index + 1} của ${input.label} trong ngân sách ${min}–${max} từ.`,
  );
  return null;
}

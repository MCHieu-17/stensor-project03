import { z } from "zod";
import format from "../../docs/format.json";
import { completeJson } from "../llm/client";
import { buildResearchBlock } from "../research/prompt";
import type { ResearchBundle } from "../research/schema";
import type { PlanVariant } from "../video/spec";
import { countWords } from "../video/lint";

const L = format.limits;

const repairPatchSchema = z.object({
  caption: z.string().trim().min(10).max(1000).optional(),
  hashtags: z.array(z.string().trim().min(2).max(40)).min(1).max(10).optional(),
  whyItWorks: z.string().trim().min(10).max(600).optional(),
  chapters: z
    .array(
      z.object({
        index: z.number().int().min(1).max(L.chaptersMax),
        narration: z.string().trim().min(10).max(900),
        visualIdea: z.string().trim().min(3).max(400).optional(),
        source: z.string().trim().max(200).optional(),
      }),
    )
    .max(L.chaptersMax)
    .optional(),
});

export type RepairPatch = z.infer<typeof repairPatchSchema>;

function buildRepairSystem(): string {
  return `Bạn là biên tập viên sửa lỗi cho Agent 01 của kênh công nghệ "stensor".
Bạn nhận một phương án đã viết và danh sách lỗi kỹ thuật. Nhiệm vụ: sửa ĐÚNG các lỗi đó.

NGUYÊN TẮC
- Không đổi góc tiếp cận, hook, title hay platform.
- Giữ nguyên thứ tự và ý chính của từng chương. Chỉ rút gọn hoặc mở rộng câu.
- Mỗi chương ${L.narrationWordsMin}–${L.narrationWordsMax} từ (chương cuối ≥${L.lastChapterWordsMin}), tối đa ${L.captionCharsMax} ký tự.
  Đích an toàn: 30 từ và 180 ký tự.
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
      "narration": "lời thoại mới, 28–32 từ, ≤210 ký tự",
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
}): Promise<PlanVariant> {
  const patch = await completeJson({
    label: `agent01-repair-${input.label}`,
    system: buildRepairSystem(),
    user: buildRepairUser(input.variant, input.problems, input.label, input.research),
    schema: repairPatchSchema,
    temperature: 0.3,
  });

  return applyRepairPatch(input.variant, patch);
}

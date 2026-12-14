import type { PlanVariant, VideoSpec, ChapterOutline } from "./spec";
import render from "../../content/render/v1.json";
import { endsCompleteSentence, hasEllipsis } from "./text";
import { DEFAULT_PLAN_LIMITS, type PlanLimits } from "./limits";

const R = render.limits;

export function countWords(text: string): number {
  return text.trim().split(/\s+/).filter(Boolean).length;
}

function normalize(text: string): string {
  return text.replace(/\s+/g, " ").trim().toLowerCase();
}

export function normalizeHashtags(tags: string[]): string[] {
  return Array.from(
    new Set(
      tags
        .map((t) => t.trim().replace(/^#+/, "").replace(/\s+/g, ""))
        .filter(Boolean)
        .map((t) => `#${t}`),
    ),
  );
}

/** Hard rules: if any of these fail, the plan cannot be approved / rendered. */
export function lintPlan(
  variant: PlanVariant,
  limits: PlanLimits = DEFAULT_PLAN_LIMITS,
): string[] {
  const errors: string[] = [];
  const chapters = variant.outline;

  if (chapters.length !== limits.chapters) {
    errors.push(`Số chương phải là ${limits.chapters} (hiện ${chapters.length}).`);
  }

  let total = 0;
  chapters.forEach((c, i) => {
    const words = countWords(c.narration);
    total += words;
    const isLast = i === chapters.length - 1;
    const min = isLast ? limits.lastChapterWordsMin : limits.narrationWordsMin;
    if (words < min) errors.push(`Chương ${i + 1}: quá ngắn (${words} từ, tối thiểu ${min}).`);
    if (words > limits.narrationWordsMax) {
      errors.push(`Chương ${i + 1}: quá dài (${words} từ, tối đa ${limits.narrationWordsMax}).`);
    }
    if (c.narration.length > limits.captionCharsMax) {
      errors.push(
        `Chương ${i + 1}: narration ${c.narration.length} ký tự, caption tối đa ${limits.captionCharsMax}.`,
      );
    }
    if (hasEllipsis(c.narration)) {
      errors.push(`Chương ${i + 1}: không dùng dấu ba chấm trong lời thoại.`);
    }
    if (!endsCompleteSentence(c.narration)) {
      errors.push(`Chương ${i + 1}: lời thoại phải kết thúc bằng dấu câu (., ?, !).`);
    }
    if (c.label.length > limits.chapterLabelMax) {
      errors.push(`Chương ${i + 1}: nhãn dài quá ${limits.chapterLabelMax} ký tự.`);
    }
  });

  if (total < limits.narrationWordsTotalMin || total > limits.narrationWordsTotalMax) {
    errors.push(
      `Tổng narration ${total} từ, cần ${limits.narrationWordsTotalMin}–${limits.narrationWordsTotalMax}.`,
    );
  }

  const captionWords = countWords(variant.caption);
  if (captionWords > limits.postCaptionWordsMax) {
    errors.push(`Caption đăng bài ${captionWords} từ, tối đa ${limits.postCaptionWordsMax}.`);
  }
  if (variant.caption.length > limits.postCaptionCharsMax) {
    errors.push(
      `Caption đăng bài ${variant.caption.length} ký tự, tối đa ${limits.postCaptionCharsMax}.`,
    );
  }

  if (variant.hashtags.length < 3) errors.push("Cần ít nhất 3 hashtag.");
  if (!variant.whyItWorks) errors.push("Thiếu lý do vì sao phương án hiệu quả.");

  return errors;
}

/**
 * Final gate, run after the deterministic normalizer has recomputed
 * `estDurationSec` from the word budget.
 */
export function lintPlanFinal(
  variant: PlanVariant,
  limits: PlanLimits = DEFAULT_PLAN_LIMITS,
): string[] {
  const errors = lintPlan(variant, limits);
  if (variant.estDurationSec < limits.durationSecMin || variant.estDurationSec > limits.durationSecMax) {
    errors.push(`Thời lượng ước tính phải ${limits.durationSecMin}–${limits.durationSecMax} giây.`);
  }
  return errors;
}

/**
 * Spec rules. The narration is owned by the approved plan; Agent 02 only
 * chooses visuals + highlight phrases.
 */
export function lintSpec(
  spec: VideoSpec,
  outline: ChapterOutline[],
  limits: PlanLimits = DEFAULT_PLAN_LIMITS,
): string[] {
  const errors: string[] = [];
  if (spec.chapters.length !== outline.length) {
    errors.push(
      `Spec có ${spec.chapters.length} chương nhưng plan có ${outline.length} chương.`,
    );
    return errors;
  }

  spec.chapters.forEach((chapter, i) => {
    const source = outline[i];
    const caption = normalize(chapter.caption);
    if (!caption) errors.push(`Chương ${i + 1}: caption rỗng.`);
    if (chapter.caption.length > limits.captionCharsMax) {
      errors.push(`Chương ${i + 1}: caption vượt ${limits.captionCharsMax} ký tự.`);
    }
    if (normalize(chapter.narration) !== normalize(source.narration)) {
      errors.push(`Chương ${i + 1}: narration khác với plan đã duyệt.`);
    }
    if (chapter.highlights.length < R.highlightsMin || chapter.highlights.length > R.highlightsMax) {
      errors.push(`Chương ${i + 1}: cần ${R.highlightsMin}–${R.highlightsMax} highlight.`);
    }
    chapter.highlights.forEach((h, hi) => {
      if (h.length > R.highlightCharsMax) {
        errors.push(`Chương ${i + 1} highlight ${hi + 1}: dài quá ${R.highlightCharsMax} ký tự.`);
      }
      if (!caption.includes(normalize(h))) {
        errors.push(
          `Chương ${i + 1} highlight "${h}" không phải chuỗi con của caption (phải giống hệt từng chữ).`,
        );
      }
    });
  });

  return errors;
}

/** Strips markdown-ish noise that sometimes sneaks into narration. */
export function cleanNarration(text: string): string {
  return text
    .replace(/[*_`#>]+/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

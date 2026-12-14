import type { PlanVariant, VideoSpec, ChapterOutline } from "./spec";
import format from "../../docs/format.json";

const L = format.limits;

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
export function lintPlan(variant: PlanVariant): string[] {
  const errors: string[] = [];
  const chapters = variant.outline;

  if (chapters.length < L.chaptersMin || chapters.length > L.chaptersMax) {
    errors.push(
      `Số chương phải là ${L.chaptersMin}${
        L.chaptersMax === L.chaptersMin ? "" : `–${L.chaptersMax}`
      } (hiện ${chapters.length}).`,
    );
  }

  let total = 0;
  chapters.forEach((c, i) => {
    const words = countWords(c.narration);
    total += words;
    const isLast = i === chapters.length - 1;
    const min = isLast ? L.lastChapterWordsMin : L.narrationWordsMin;
    if (words < min) errors.push(`Chương ${i + 1}: quá ngắn (${words} từ, tối thiểu ${min}).`);
    if (words > L.narrationWordsMax) {
      errors.push(`Chương ${i + 1}: quá dài (${words} từ, tối đa ${L.narrationWordsMax}).`);
    }
    if (c.narration.length > L.captionCharsMax) {
      errors.push(
        `Chương ${i + 1}: narration ${c.narration.length} ký tự, caption tối đa ${L.captionCharsMax}.`,
      );
    }
    if (c.label.length > L.chapterLabelMax) {
      errors.push(`Chương ${i + 1}: nhãn dài quá ${L.chapterLabelMax} ký tự.`);
    }
    if (c.source && c.source.length > L.sourceCharsMax) {
      errors.push(`Chương ${i + 1}: credit nguồn dài quá ${L.sourceCharsMax} ký tự.`);
    }
  });

  if (total < L.narrationWordsTotalMin || total > L.narrationWordsTotalMax) {
    errors.push(
      `Tổng narration ${total} từ, cần ${L.narrationWordsTotalMin}–${L.narrationWordsTotalMax}.`,
    );
  }

  const captionWords = countWords(variant.caption);
  if (captionWords > L.postCaptionWordsMax) {
    errors.push(`Caption đăng bài ${captionWords} từ, tối đa ${L.postCaptionWordsMax}.`);
  }
  if (variant.caption.length > L.postCaptionCharsMax) {
    errors.push(
      `Caption đăng bài ${variant.caption.length} ký tự, tối đa ${L.postCaptionCharsMax}.`,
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
export function lintPlanFinal(variant: PlanVariant): string[] {
  const errors = lintPlan(variant);
  if (variant.estDurationSec < L.durationSecMin || variant.estDurationSec > L.durationSecMax) {
    errors.push(`Thời lượng ước tính phải ${L.durationSecMin}–${L.durationSecMax} giây.`);
  }
  return errors;
}

/**
 * Spec rules. The narration is owned by the approved plan; Agent 02 only
 * chooses visuals + highlight phrases.
 */
export function lintSpec(spec: VideoSpec, outline: ChapterOutline[]): string[] {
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
    if (chapter.caption.length > L.captionCharsMax) {
      errors.push(`Chương ${i + 1}: caption vượt ${L.captionCharsMax} ký tự.`);
    }
    if (normalize(chapter.narration) !== normalize(source.narration)) {
      errors.push(`Chương ${i + 1}: narration khác với plan đã duyệt.`);
    }
    if (chapter.highlights.length < L.highlightsMin || chapter.highlights.length > L.highlightsMax) {
      errors.push(`Chương ${i + 1}: cần ${L.highlightsMin}–${L.highlightsMax} highlight.`);
    }
    chapter.highlights.forEach((h, hi) => {
      if (h.length > L.highlightCharsMax) {
        errors.push(`Chương ${i + 1} highlight ${hi + 1}: dài quá ${L.highlightCharsMax} ký tự.`);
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

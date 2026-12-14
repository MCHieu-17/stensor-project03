import type { ChapterOutline, PlanVariant } from "./spec";
import { countWords, normalizeHashtags } from "./lint";
import { DEFAULT_PLAN_LIMITS, type PlanLimits } from "./limits";
import {
  endsCompleteSentence,
  hasEllipsis,
  truncateAtWordBoundary,
  truncateForDisplay,
} from "./text";


/** 147 words/minute, measured from the reference video. */
export function estimateDurationSec(
  totalWords: number,
  limits: PlanLimits = DEFAULT_PLAN_LIMITS,
): number {
  const raw = Math.round(totalWords / limits.wordsPerSecond);
  return Math.max(limits.durationSecMin, Math.min(limits.durationSecMax, raw));
}

const FALLBACK_TAGS = ["stensor", "congnghe", "ai", "giaithich"];

/**
 * Cuts a display-only text at a word boundary. Used for fields that do not
 * change the video content (angle, title, hook, visual idea…).
 */
export function truncateText(text: string, max: number): string {
  return truncateForDisplay(text, max);
}

/** Ensures at least 3 hashtags without dropping an otherwise valid plan. */
export function ensureHashtags(tags: string[]): string[] {
  const out = normalizeHashtags(tags);
  for (const tag of FALLBACK_TAGS) {
    if (out.length >= 3) break;
    const normalized = `#${tag}`;
    if (!out.includes(normalized)) out.push(normalized);
  }
  return out.slice(0, 6);
}

function fits(text: string, minWords: number, limits: PlanLimits): boolean {
  const words = countWords(text);
  return words >= minWords && words <= limits.narrationWordsMax && text.length <= limits.captionCharsMax;
}

/** Splits on sentence-ending punctuation, keeping the punctuation. */
function sentences(text: string): string[] {
  return text
    .replace(/\s+/g, " ")
    .trim()
    .split(/(?<=[.!?…])\s+/)
    .map((part) => part.trim())
    .filter(Boolean);
}

/**
 * Cuts display-only text to a word/char budget. Only captions use this; spoken
 * narration is never cut mid-sentence.
 */
function cutDisplayToBudget(
  text: string,
  maxWords: number,
  maxChars: number,
  minWords: number,
): string | null {
  const words = text.trim().split(/\s+/).filter(Boolean);
  let end = Math.min(words.length, maxWords);
  let out = words.slice(0, end).join(" ");
  while (out.length + 1 > maxChars && end > minWords) {
    end -= 1;
    out = words.slice(0, end).join(" ");
  }
  if (end < minWords) return null;
  if (end < words.length) {
    const clean = out.replace(/[\s,;:.!?…-]+$/u, "").trimEnd();
    out = clean.length + 1 <= maxChars ? `${clean}…` : truncateForDisplay(clean, maxChars);
  }
  return out;
}

export type TrimOutcome = {
  chapter: ChapterOutline;
  /** True when the chapter is complete but still over budget, or incomplete. */
  overflow: boolean;
};

/**
 * Removes trailing sentences until the chapter fits. It never cuts inside a
 * sentence: an over-budget chapter is returned with `overflow: true` so the
 * caller can ask the model to rewrite it.
 */
export function trimChapter(
  chapter: ChapterOutline,
  isLast: boolean,
  limits: PlanLimits = DEFAULT_PLAN_LIMITS,
): TrimOutcome | null {
  const min = isLast ? limits.lastChapterWordsMin : limits.narrationWordsMin;
  let text = chapter.narration.replace(/\s+/g, " ").trim();
  const complete = !hasEllipsis(text) && endsCompleteSentence(text);

  if (fits(text, min, limits) && complete) return { chapter, overflow: false };
  if (fits(text, min, limits) && !complete) return { chapter: { ...chapter, narration: text }, overflow: true };

  let parts = sentences(text);
  while (
    (countWords(text) > limits.narrationWordsMax || text.length > limits.captionCharsMax) &&
    parts.length > 1
  ) {
    const candidate = parts.slice(0, -1).join(" ");
    if (countWords(candidate) < min) break;
    parts = parts.slice(0, -1);
    text = candidate;
  }

  const stillOver = countWords(text) > limits.narrationWordsMax || text.length > limits.captionCharsMax;
  if (stillOver) {
    return { chapter: { ...chapter, narration: text }, overflow: true };
  }

  if (countWords(text) < min) return null;
  return {
    chapter: { ...chapter, narration: text },
    overflow: hasEllipsis(text) || !endsCompleteSentence(text),
  };
}

/** Keeps the post caption under 45 words / 320 characters. */
export function trimCaption(caption: string, limits: PlanLimits = DEFAULT_PLAN_LIMITS): string {
  const text = caption.replace(/\s+/g, " ").trim();
  if (countWords(text) <= limits.postCaptionWordsMax && text.length <= limits.postCaptionCharsMax) {
    return text;
  }

  let parts = sentences(text);
  let out = text;
  while (
    (countWords(out) > limits.postCaptionWordsMax || out.length > limits.postCaptionCharsMax) &&
    parts.length > 1
  ) {
    parts = parts.slice(0, -1);
    out = parts.join(" ");
  }

  if (countWords(out) > limits.postCaptionWordsMax || out.length > limits.postCaptionCharsMax) {
    const cut = cutDisplayToBudget(out, limits.postCaptionWordsMax, limits.postCaptionCharsMax, 10);
    if (cut) out = cut;
  }
  return out;
}

function mergeChapters(
  a: ChapterOutline,
  b: ChapterOutline,
  limits: PlanLimits,
): ChapterOutline | null {
  const narration = `${a.narration} ${b.narration}`.replace(/\s+/g, " ").trim();
  const trimmed = trimChapter(
    {
      ...a,
      label: a.label,
      narration,
      visualIdea: `${a.visualIdea}; ${b.visualIdea}`.slice(0, 180),
      source: a.source ?? b.source,
    },
    false,
    limits,
  );
  return trimmed && !trimmed.overflow ? trimmed.chapter : null;
}

/**
 * Deterministic safety net. It never calls the model:
 * - merges excess chapters (defensive; the schema already enforces 8)
 * - trims chapters/post caption that exceed the hard display limits
 * - recomputes the duration from the word budget instead of trusting the model
 */
export function normalizePlanVariant(
  variant: PlanVariant,
  limits: PlanLimits = DEFAULT_PLAN_LIMITS,
): {
  variant: PlanVariant;
  notes: string[];
  /** 1-based chapter indexes that must be rewritten by the model. */
  overflowChapters: number[];
} {
  const notes: string[] = [];
  const overflowChapters: number[] = [];
  const angle = truncateText(variant.angle, limits.angleCharsMax);
  const title = truncateText(variant.title, limits.titleCharsMax);
  const hook = truncateText(variant.hook, limits.hookCharsMax);
  const whyItWorks = truncateText(variant.whyItWorks, limits.whyItWorksCharsMax);

  if (angle !== variant.angle.trim()) {
    notes.push(`Rút angle: ${variant.angle.length} → ${angle.length} ký tự.`);
  }
  if (title !== variant.title.trim()) {
    notes.push(`Rút title: ${variant.title.length} → ${title.length} ký tự.`);
  }
  if (hook !== variant.hook.trim()) {
    notes.push(`Rút hook: ${variant.hook.length} → ${hook.length} ký tự.`);
  }
  if (whyItWorks !== variant.whyItWorks.trim()) {
    notes.push(`Rút whyItWorks: ${variant.whyItWorks.length} → ${whyItWorks.length} ký tự.`);
  }

  let chapters = variant.outline.map((chapter) => ({ ...chapter }));

  while (chapters.length > limits.chapters) {
    let best = -1;
    let bestWords = Number.POSITIVE_INFINITY;
    for (let i = 0; i < chapters.length - 1; i += 1) {
      const words = countWords(chapters[i].narration) + countWords(chapters[i + 1].narration);
      if (words < bestWords) {
        best = i;
        bestWords = words;
      }
    }
    if (best < 0) break;
    const merged = mergeChapters(chapters[best], chapters[best + 1], limits);
    if (!merged) break;
    chapters.splice(best, 2, merged);
    notes.push(`Gộp chương ${best + 1}–${best + 2} để còn ${limits.chapters} chương.`);
  }

  if (chapters.length < limits.chapters) {
    notes.push(
      `Chỉ có ${chapters.length} chương (cần ${limits.chapters}); không thể tách tất định mà vẫn đủ ${limits.narrationWordsMin} từ mỗi chương.`,
    );
  }

  chapters = chapters.map((chapter, index) => {
    const label = truncateAtWordBoundary(chapter.label, limits.chapterLabelMax);
    const visualIdea = truncateText(chapter.visualIdea, limits.visualIdeaCharsMax);
    // Sources are canonicalised against the fetched bundle before display, so
    // truncating them here would make a valid publisher stop matching.
    const source = chapter.source;
    const clean = { ...chapter, label, visualIdea, source };

    const trimmed = trimChapter(clean, index === chapters.length - 1, limits);
    if (!trimmed) {
      overflowChapters.push(index + 1);
      notes.push(
        `Chương ${index + 1}: không thể bỏ câu cuối mà vẫn đủ ${limits.lastChapterWordsMin} từ — cần viết lại.`,
      );
      return clean;
    }
    if (trimmed.overflow) {
      overflowChapters.push(index + 1);
      notes.push(
        `Chương ${index + 1}: vẫn vượt ngân sách (${countWords(trimmed.chapter.narration)} từ / ${trimmed.chapter.narration.length} ký tự) — cần viết lại, không cắt câu.`,
      );
      return trimmed.chapter;
    }
    if (trimmed.chapter.narration !== chapter.narration) {
      notes.push(
        `Rút chương ${index + 1}: ${countWords(chapter.narration)} từ / ${chapter.narration.length} ký tự → ${countWords(trimmed.chapter.narration)} từ / ${trimmed.chapter.narration.length} ký tự.`,
      );
    }
    if (label !== chapter.label) {
      notes.push(`Rút nhãn chương ${index + 1}: ${chapter.label.length} → ${label.length} ký tự.`);
    }
    return trimmed.chapter;
  });

  const caption = trimCaption(variant.caption, limits);
  if (caption !== variant.caption.trim()) {
    notes.push(`Rút caption đăng bài còn ${countWords(caption)} từ / ${caption.length} ký tự.`);
  }

  const hashtags = ensureHashtags(variant.hashtags);
  if (hashtags.join(" ") !== normalizeHashtags(variant.hashtags).join(" ")) {
    notes.push(`Chuẩn hoá hashtag: ${hashtags.join(" ")}.`);
  }

  const total = chapters.reduce((sum, chapter) => sum + countWords(chapter.narration), 0);

  return {
    variant: {
      ...variant,
      angle,
      title,
      hook,
      whyItWorks,
      caption,
      hashtags,
      outline: chapters,
      estDurationSec: estimateDurationSec(total, limits),
    },
    notes,
    overflowChapters,
  };
}

/** Text rules shared by lint, normalizer and the TTS guard. */

const ELLIPSIS = /(?:\.\s*){3,}|…/u;
const COMPLETE_END = /[.!?]["'”’)\]]?$/u;

export function hasEllipsis(text: string): boolean {
  return ELLIPSIS.test(text);
}

/**
 * Cuts a display-only string at a word boundary. It never splits a word and
 * never leaves dangling punctuation. Narration must not use this helper.
 */
export function truncateAtWordBoundary(text: string, max: number): string {
  const clean = text.replace(/\s+/g, " ").trim();
  if (clean.length <= max) return clean;

  const cut = clean.slice(0, max);
  const space = cut.lastIndexOf(" ");
  const base = (space > 0 ? cut.slice(0, space) : cut)
    .replace(/[\s,;:.!?…-]+$/u, "")
    .trimEnd();
  return base.slice(0, max).trimEnd();
}

/** Shortens a display-only field, keeping the ellipsis inside the budget. */
export function truncateForDisplay(text: string, max: number): string {
  const clean = text.replace(/\s+/g, " ").trim();
  if (clean.length <= max) return clean;
  const base = truncateAtWordBoundary(clean, Math.max(1, max - 1));
  return `${base}…`.slice(0, max);
}

export function endsCompleteSentence(text: string): boolean {
  const clean = text.trim();
  if (hasEllipsis(clean)) return false;
  return COMPLETE_END.test(clean);
}

/**
 * Narration is read aloud by TTS, so an ellipsis always means the sentence was
 * cut. This is a hard failure rather than something to silently sanitize.
 */
export function assertSpeakable(text: string, label: string): void {
  if (hasEllipsis(text)) {
    throw new Error(`${label}: lời thoại còn dấu ba chấm — câu đã bị cắt, cần viết lại.`);
  }
  if (!endsCompleteSentence(text)) {
    throw new Error(`${label}: lời thoại chưa kết thúc bằng dấu câu — cần viết lại.`);
  }
}

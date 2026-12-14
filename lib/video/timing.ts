import type { WordTiming } from "./spec";

export type Alignment = {
  characters: string[];
  starts: number[];
  ends: number[];
} | null | undefined;

function ranges(caption: string, highlights: string[]): Array<[number, number]> {
  const lower = caption.toLowerCase();
  return highlights
    .map((h) => h.toLowerCase().trim())
    .filter(Boolean)
    .map((h) => {
      const start = lower.indexOf(h);
      return start < 0 ? null : ([start, start + h.length] as [number, number]);
    })
    .filter((r): r is [number, number] => Boolean(r));
}

/**
 * Converts character alignment into word timings (seconds relative to the
 * chapter audio). Falls back to a length-proportional estimate when the
 * alignment is missing or refers to rewritten TTS text.
 */
export function buildWordTimings(
  caption: string,
  highlights: string[],
  alignment: Alignment,
  durationSec: number,
): WordTiming[] {
  const tokens: Array<{ text: string; start: number; end: number }> = [];
  const re = /\S+/g;
  let match: RegExpExecArray | null;
  while ((match = re.exec(caption))) {
    tokens.push({ text: match[0], start: match.index, end: match.index + match[0].length });
  }
  if (!tokens.length) return [];

  const usableChars =
    alignment &&
    alignment.characters.length === caption.length &&
    alignment.starts.length === caption.length;

  const totalChars = Math.max(1, caption.length);
  const highlightRanges = ranges(caption, highlights);

  return tokens.map((token) => {
    let start: number;
    let end: number;
    if (usableChars && alignment) {
      start = alignment.starts[token.start] ?? 0;
      end = alignment.ends[token.end - 1] ?? start + 0.12;
    } else {
      start = (token.start / totalChars) * durationSec;
      end = (token.end / totalChars) * durationSec;
    }
    const safeEnd = Math.max(end, start + 0.08);
    const highlight = highlightRanges.some(([a, b]) => token.start < b && token.end > a);
    return {
      text: token.text,
      start: Math.max(0, Math.min(start, durationSec)),
      end: Math.max(0, Math.min(safeEnd, durationSec + 0.2)),
      charStart: token.start,
      highlight,
    };
  });
}

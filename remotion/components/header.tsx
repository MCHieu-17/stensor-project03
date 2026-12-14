import React from "react";
import { useCurrentFrame } from "remotion";
import { C, FONT_MONO, FONT_BODY, LAYOUT, TYPE } from "../theme";

export const ChapterHeader: React.FC<{
  index: number;
  total: number;
  label: string;
  progress: number;
}> = ({ index, total, label, progress }) => {
  const segments = Array.from({ length: total });
  const gap = 10;
  const width = (LAYOUT.captionWidth - gap * (total - 1)) / total;
  const current = Math.max(0, Math.min(1, progress));

  return (
    <>
      <div
        style={{
          position: "absolute",
          left: LAYOUT.safe,
          top: LAYOUT.headerTop,
          height: LAYOUT.headerHeight,
          display: "flex",
          alignItems: "center",
          gap: 22,
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 10,
            background: C.navy,
            borderRadius: 14,
            padding: "0 18px",
            height: LAYOUT.headerHeight,
            boxShadow: `0 0 0 3px ${C.cream} inset`,
          }}
        >
          <span
            style={{
              fontFamily: `${FONT_MONO}, monospace`,
              fontWeight: 500,
              fontSize: TYPE.chapterLabel.size,
              color: C.paper,
              letterSpacing: "0.04em",
            }}
          >
            {String(index + 1).padStart(2, "0")}
          </span>
          <span
            style={{
              fontFamily: `${FONT_MONO}, monospace`,
              fontWeight: 400,
              fontSize: TYPE.chapterLabel.size,
              color: `color-mix(in srgb, ${C.paper} 55%, transparent)`,
              letterSpacing: "0.02em",
            }}
          >
            / {String(total).padStart(2, "0")}
          </span>
        </div>

        <span
          style={{
            fontFamily: `${FONT_MONO}, monospace`,
            fontWeight: 500,
            fontSize: TYPE.chapterLabel.size,
            color: C.navy,
            letterSpacing: TYPE.chapterLabel.letterSpacing,
            textTransform: "uppercase",
            whiteSpace: "nowrap",
          }}
        >
          {label}
        </span>
      </div>

      <div
        style={{
          position: "absolute",
          left: LAYOUT.safe,
          top: LAYOUT.progressTop,
          width: LAYOUT.captionWidth,
          height: LAYOUT.progressHeight,
          display: "flex",
          gap,
        }}
      >
        {segments.map((_, i) => {
          const fill = i < index ? 1 : i === index ? current : 0;
          return (
            <div
              key={i}
              style={{
                width,
                height: LAYOUT.progressHeight,
                borderRadius: LAYOUT.progressHeight,
                border: `2px solid ${C.navy}`,
                background: "transparent",
                overflow: "hidden",
              }}
            >
              <div
                style={{
                  width: `${fill * 100}%`,
                  height: "100%",
                  background: C.coral,
                }}
              />
            </div>
          );
        })}
      </div>
    </>
  );
};

export const CaptionBlock: React.FC<{
  caption: string;
  highlights: string[];
  highlightStarts: number[];
  size: number;
  /** frame offset inside the scene where the audio starts */
  leadFrames: number;
  fps: number;
}> = ({ caption, highlights, highlightStarts, size, leadFrames, fps }) => {
  const frame = useCurrentFrame();
  const ranges = findRanges(caption, highlights);
  const runs = buildRuns(caption, ranges);

  return (
    <div
      style={{
        position: "absolute",
        left: LAYOUT.safe,
        top: LAYOUT.captionTop,
        width: LAYOUT.captionWidth,
        display: "flex",
        alignItems: "stretch",
      }}
    >
      <div
        style={{
          width: LAYOUT.captionRuleWidth,
          background: C.coral,
          borderRadius: LAYOUT.captionRuleWidth,
          marginRight: LAYOUT.captionRuleGap,
          flexShrink: 0,
        }}
      />
      <div
        style={{
          flex: 1,
          maxWidth: LAYOUT.captionWidth - LAYOUT.captionRuleWidth - LAYOUT.captionRuleGap,
          fontFamily: `${FONT_BODY}, sans-serif`,
          fontWeight: 800,
          fontSize: size,
          lineHeight: TYPE.caption.lineHeight,
          letterSpacing: TYPE.caption.letterSpacing,
          color: C.navy,
          whiteSpace: "pre-wrap",
        }}
      >
        {runs.map((run, i) => {
          if (!run.highlight) return <span key={i}>{run.text}</span>;
          const highlightIndex = run.rangeIndex;
          const startFrame = leadFrames + (highlightStarts[highlightIndex] ?? 0) * fps;
          const p = Math.max(0, Math.min(1, (frame - startFrame) / 9));
          return (
            <span
              key={i}
              style={{
                backgroundImage: `linear-gradient(${C.yellow}, ${C.yellow})`,
                backgroundRepeat: "no-repeat",
                backgroundSize: `${p * 100}% 100%`,
                borderRadius: 7,
                padding: "1px 5px",
                margin: "0 1px",
                boxDecorationBreak: "clone",
                WebkitBoxDecorationBreak: "clone",
              }}
            >
              {run.text}
            </span>
          );
        })}
      </div>
    </div>
  );
};

/* React hooks must be imported lazily to keep this file importable by tests. */
export function pickCaptionSize(caption: string, maxHeight: number, width = 900): number {
  const sizes = [60, 54, 48, 44, 40, 36];
  for (const size of sizes) {
    const charsPerLine = Math.max(1, Math.floor(width / (size * 0.52)));
    const lines = Math.ceil(caption.length / charsPerLine);
    const height = lines * size * 1.24;
    if (height <= maxHeight) return size;
  }
  return 36;
}

type Range = { start: number; end: number; index: number };

function findRanges(caption: string, highlights: string[]): Range[] {
  const ranges: Range[] = [];
  const lower = caption.toLowerCase();
  highlights.forEach((highlight, index) => {
    const needle = highlight.toLowerCase().trim();
    if (!needle) return;
    const start = lower.indexOf(needle);
    if (start < 0) return;
    ranges.push({ start, end: start + needle.length, index });
  });
  return ranges.sort((a, b) => a.start - b.start);
}

/** Splits the caption into plain / highlighted runs at word boundaries. */
function buildRuns(caption: string, ranges: Range[]): Array<{
  text: string;
  highlight: boolean;
  rangeIndex: number;
}> {
  const runs: Array<{ text: string; highlight: boolean; rangeIndex: number }> = [];
  let cursor = 0;

  for (const range of ranges) {
    const start = Math.max(range.start, cursor);
    if (range.end <= start) continue;
    if (start > cursor) {
      runs.push({ text: caption.slice(cursor, start), highlight: false, rangeIndex: -1 });
    }
    runs.push({
      text: caption.slice(start, range.end),
      highlight: true,
      rangeIndex: range.index,
    });
    cursor = range.end;
  }
  if (cursor < caption.length) {
    runs.push({ text: caption.slice(cursor), highlight: false, rangeIndex: -1 });
  }
  return runs;
}

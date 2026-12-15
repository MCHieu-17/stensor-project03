import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import type { RenderChapter } from "../types";
import { C, LAYOUT } from "../theme";
import { ChapterHeader, CaptionBlock, pickCaptionSize } from "./header";
import { CornerBrackets, GridBackground, SourceLine, Wordmark } from "./parts";
import { SceneRenderer } from "../blocks/layouts";
import { activeSegment } from "../duck";

export const SceneView: React.FC<{
  chapter: RenderChapter;
  index: number;
  total: number;
  brand: string;
  sourcePrefix: string;
}> = ({ chapter, index, total, brand, sourcePrefix }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const progress = chapter.durationInFrames > 0 ? frame / chapter.durationInFrames : 0;

  // Subtitles flip sentence by sentence; older renders (no segments) show the whole caption.
  const segments = chapter.segments ?? [];
  const active = segments.length ? activeSegment(chapter, frame, fps) : -1;
  const shown = active >= 0 ? segments[active].text : chapter.caption;
  const size = pickCaptionSize(shown, LAYOUT.captionMaxHeight);
  const sinceFlip = active > 0 ? frame - (chapter.leadFrames + Math.round(segments[active].startSec * fps)) : 99;
  const captionOpacity = Math.max(0, Math.min(1, (sinceFlip + 1) / 5));

  const highlightStarts = chapter.highlights.map((highlight) => {
    const needle = highlight.toLowerCase().trim();
    const at = needle ? chapter.caption.toLowerCase().indexOf(needle) : -1;
    if (at < 0) return 0;
    const word = chapter.words.find((w) => w.charStart >= at);
    return word?.start ?? 0;
  });

  return (
    <AbsoluteFill style={{ backgroundColor: C.cream }} data-st-scene="">
      <GridBackground />
      <CornerBrackets />

      <ChapterHeader index={index} total={total} label={chapter.label} progress={progress} />

      <div
        style={{
          position: "absolute",
          top: LAYOUT.contentTop,
          left: LAYOUT.safe,
          width: LAYOUT.captionWidth,
          height: LAYOUT.contentBottom - LAYOUT.contentTop,
        }}
      >
        <SceneRenderer scene={chapter.scene} />
      </div>

      <div style={{ opacity: captionOpacity }}>
        <CaptionBlock
          caption={shown}
          highlights={chapter.highlights}
          highlightStarts={highlightStarts}
          size={size}
          leadFrames={chapter.leadFrames}
          fps={fps}
        />
      </div>

      <SourceLine text={chapter.source ?? undefined} prefix={sourcePrefix} />
      <Wordmark brand={brand} />
    </AbsoluteFill>
  );
};

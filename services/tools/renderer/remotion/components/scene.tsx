import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import type { RenderChapter } from "../types";
import { C, LAYOUT } from "../theme";
import { ChapterHeader, CaptionBlock, pickCaptionSize } from "./header";
import { CornerBrackets, GridBackground, SourceLine, Wordmark } from "./parts";
import { SceneRenderer } from "../blocks/layouts";

export const SceneView: React.FC<{
  chapter: RenderChapter;
  index: number;
  total: number;
  brand: string;
  sourcePrefix: string;
}> = ({ chapter, index, total, brand, sourcePrefix }) => {
  const frame = useCurrentFrame();
  const progress = chapter.durationInFrames > 0 ? frame / chapter.durationInFrames : 0;
  const size = pickCaptionSize(chapter.caption, LAYOUT.captionMaxHeight);

  const highlightStarts = chapter.highlights.map((highlight) => {
    const needle = highlight.toLowerCase().trim();
    const at = needle ? chapter.caption.toLowerCase().indexOf(needle) : -1;
    if (at < 0) return 0;
    const word = chapter.words.find((w) => w.charStart >= at);
    return word?.start ?? 0;
  });

  return (
    <AbsoluteFill style={{ backgroundColor: C.cream }}>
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

      <CaptionBlock
        caption={chapter.caption}
        highlights={chapter.highlights}
        highlightStarts={highlightStarts}
        size={size}
        leadFrames={chapter.leadFrames}
        fps={30}
      />

      <SourceLine text={chapter.source ?? undefined} prefix={sourcePrefix} />
      <Wordmark brand={brand} />
    </AbsoluteFill>
  );
};

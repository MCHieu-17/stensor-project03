import React from "react";
import { AbsoluteFill, Audio, Sequence, useVideoConfig } from "remotion";
import type { ExplainerProps } from "./types";
import { useBrandFonts } from "./fonts";
import { SceneView } from "./components/scene";
import { C } from "./theme";
import { bgmVolume as bgmGain, speechRanges } from "./duck";
import { OverflowProbe } from "./probe";

const SFX_MAX_FRAMES = 120;

export const Explainer: React.FC<ExplainerProps> = ({
  chapters,
  brand,
  bgmSrc,
  bgmVolume,
  bgmDuck = 1,
  bgmFadeSec = 1,
  sfx = [],
  measure = false,
  mediaBase,
  format,
}) => {
  useBrandFonts(mediaBase);
  const { durationInFrames, fps } = useVideoConfig();
  const ranges = React.useMemo(() => speechRanges(chapters, fps), [chapters, fps]);
  const cssVars = Object.fromEntries(
    Object.entries(format?.palette ?? {}).map(([key, value]) => [`--st-${key}`, value]),
  ) as React.CSSProperties;

  return (
    <AbsoluteFill style={{ ...cssVars, backgroundColor: C.cream }}>
      <OverflowProbe enabled={measure} />
      {chapters.map((chapter, index) => (
        <Sequence
          key={index}
          from={chapter.startFrame}
          durationInFrames={chapter.durationInFrames}
          name={`${String(index + 1).padStart(2, "0")} ${chapter.label}`}
        >
          <SceneView
            chapter={chapter}
            index={index}
            total={chapters.length}
            brand={brand}
            sourcePrefix={format?.brand.sourcePrefix ?? "NGUỒN:"}
          />
          {chapter.segments?.length ? (
            // one clip per sentence: the pauses between them are exact
            chapter.segments.map((segment, i) => (
              <Sequence
                key={i}
                from={chapter.leadFrames + Math.round(segment.startSec * fps)}
                durationInFrames={Math.ceil(segment.durationSec * fps) + 2}
                name={`voice ${i + 1}`}
              >
                <Audio src={segment.audioSrc} />
              </Sequence>
            ))
          ) : (
            <Sequence from={chapter.leadFrames} name="voice">
              <Audio src={chapter.audioSrc} />
            </Sequence>
          )}
        </Sequence>
      ))}

      {sfx.map((cue, i) => (
        <Sequence key={i} from={cue.startFrame} durationInFrames={SFX_MAX_FRAMES} name={`sfx ${i + 1}`}>
          <Audio src={cue.src} volume={cue.volume} />
        </Sequence>
      ))}

      {bgmSrc ? (
        <Audio
          src={bgmSrc}
          loop
          volume={(frame) =>
            bgmGain(frame, durationInFrames, bgmVolume, bgmDuck, ranges, Math.round(bgmFadeSec * fps))
          }
        />
      ) : null}
    </AbsoluteFill>
  );
};

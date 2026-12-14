import React from "react";
import { AbsoluteFill, Audio, Sequence, interpolate, useVideoConfig } from "remotion";
import type { ExplainerProps } from "../lib/video/spec";
import { useBrandFonts } from "./fonts";
import { SceneView } from "./components/scene";
import { C } from "./theme";

export const Explainer: React.FC<ExplainerProps> = ({
  chapters,
  brand,
  bgmSrc,
  bgmVolume,
  mediaBase,
}) => {
  useBrandFonts(mediaBase);
  const { durationInFrames } = useVideoConfig();

  return (
    <AbsoluteFill style={{ backgroundColor: C.cream }}>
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
          />
          <Sequence from={chapter.leadFrames} name="voice">
            <Audio src={chapter.audioSrc} />
          </Sequence>
        </Sequence>
      ))}

      {bgmSrc ? (
        <Audio
          src={bgmSrc}
          loop
          volume={(frame) =>
            interpolate(
              frame,
              [0, 24, Math.max(25, durationInFrames - 48), durationInFrames],
              [0, bgmVolume, bgmVolume, 0],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
            )
          }
        />
      ) : null}
    </AbsoluteFill>
  );
};

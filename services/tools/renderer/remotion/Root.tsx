import React from "react";
import { Composition, type CalculateMetadataFunction } from "remotion";
import { F } from "./theme";
import type { ExplainerProps } from "./types";
import { Explainer } from "./Explainer";

const defaultExplainerProps: ExplainerProps = {
  title: "Demo",
  brand: F.brand.wordmark,
  chapters: [],
  bgmSrc: null,
  bgmVolume: 0.09,
  mediaBase: "",
  format: { palette: F.palette, brand: F.brand },
};

const calculateMetadata: CalculateMetadataFunction<ExplainerProps> = ({ props }) => {
  const frames = props.chapters.reduce((sum, chapter) => sum + chapter.durationInFrames, 0);
  return {
    durationInFrames: Math.max(30, frames),
    props,
  };
};

export const RemotionRoot: React.FC = () => (
  <Composition
    id="Explainer"
    component={Explainer}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={300}
    defaultProps={defaultExplainerProps}
    calculateMetadata={calculateMetadata}
  />
);

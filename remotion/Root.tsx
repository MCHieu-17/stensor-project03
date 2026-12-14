import React from "react";
import { Composition, type CalculateMetadataFunction } from "remotion";
import { defaultExplainerProps, type ExplainerProps } from "../lib/video/spec";
import { Explainer } from "./Explainer";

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

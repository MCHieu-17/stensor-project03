/** Render-time types, generated from the pydantic contracts (`make contracts`). */
import type { ExplainerProps as WireProps, RenderChapter } from "../../../../packages/contracts/generated/types";

export type { RenderChapter, RenderCue, RenderSegment, RenderShot, WordTiming } from "../../../../packages/contracts/generated/types";
export type Scene = RenderChapter["scene"];

/** What the composition receives: the wire props with the renderer's defaults applied. */
export type ExplainerProps = Omit<WireProps, "bgmVolume" | "bgmDuck" | "bgmFadeSec" | "sfx" | "measure" | "mediaBase" | "format"> & {
  measure?: boolean;
  bgmVolume: number;
  bgmDuck?: number;
  bgmFadeSec?: number;
  sfx?: NonNullable<WireProps["sfx"]>;
  /** Base URL of the renderer's local file server (audio + fonts); set by the renderer. */
  mediaBase: string;
  format?: NonNullable<WireProps["format"]>;
};

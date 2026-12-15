import React from "react";
import type { EnterName } from "../motion";

/** What a layout needs to know about the shot it is in: how long it lasts and when phrases are spoken. */
export type ShotInfo = {
  shotFrames: number;
  /** shot-relative frame at which ``phrase`` is spoken (0 when it is not part of the caption) */
  phraseFrame: (phrase: string) => number;
  defaultEnter: EnterName | null;
};

export const ShotContext = React.createContext<ShotInfo>({ shotFrames: 120, phraseFrame: () => 0, defaultEnter: null });
export const useShot = (): ShotInfo => React.useContext(ShotContext);

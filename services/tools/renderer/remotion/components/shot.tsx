import React from "react";
import { Sequence, useCurrentFrame, useVideoConfig } from "remotion";
import type { RenderChapter } from "../types";
import { SceneRenderer } from "../blocks/layouts";
import { MOTION } from "../theme";
import { CAMERA, EMPHASIS, EMPHASIS_FRAMES, ENTER, TRANSITION, clamp01, mergeLooks, type EnterName, type Look } from "../motion";
import { phraseStartFrame, shotWindows, type ShotWindow } from "../shots";
import { ShotContext, type ShotInfo } from "./shot-context";

/** One shot on stage: its scene with the enter effect, the camera move, the cues and the transitions in and out. */
const ShotStage: React.FC<{
  chapter: RenderChapter;
  window: ShotWindow;
  incoming: string | null;
  outgoing: string | null;
}> = ({ chapter, window, incoming, outgoing }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { shot, start, end, overlap } = window;
  const shotFrames = Math.max(1, end - start);
  const T = Math.max(1, MOTION.transitionFrames);

  const info = React.useMemo<ShotInfo>(
    () => ({
      shotFrames,
      defaultEnter: shot.enter ?? null,
      phraseFrame: (phrase) => Math.max(0, (phraseStartFrame(chapter, phrase, fps) ?? start) - start),
    }),
    [chapter, fps, shot.enter, shotFrames, start],
  );

  const looks: Look[] = [];
  if (shot.enter) looks.push(ENTER[shot.enter](clamp01(frame / MOTION.enterFrames)));
  if (shot.camera) looks.push(CAMERA[shot.camera](frame / shotFrames));
  for (const cue of shot.cues ?? []) {
    const t = (frame - (cue.frame - start)) / EMPHASIS_FRAMES;
    if (t >= 0 && t <= 1) looks.push(EMPHASIS[cue.effect](t, "var(--st-coral, #ff5b3a)"));
  }
  if (incoming && frame < T) looks.push(TRANSITION[incoming as keyof typeof TRANSITION](frame / T).in);
  if (outgoing && overlap > 0 && frame >= shotFrames) {
    looks.push(TRANSITION[outgoing as keyof typeof TRANSITION](clamp01((frame - shotFrames) / overlap)).out);
  }

  return (
    <ShotContext.Provider value={info}>
      <div style={{ position: "absolute", inset: 0, ...mergeLooks(...looks) }}>
        <SceneRenderer scene={shot.scene} />
      </div>
    </ShotContext.Provider>
  );
};

/** All the shots of a chapter. A shot starts a Sequence, so every layout animates from its own first frame. */
export const ShotStack: React.FC<{ chapter: RenderChapter }> = ({ chapter }) => {
  const windows = shotWindows(chapter, MOTION.transitionFrames);
  return (
    <>
      {windows.map((window, i) => {
        const next = windows[i + 1];
        return (
          <Sequence
            key={i}
            from={window.start}
            durationInFrames={Math.max(1, window.end - window.start + window.overlap)}
            layout="none"
            name={`shot ${i + 1}`}
          >
            <ShotStage
              chapter={chapter}
              window={window}
              incoming={window.shot.transition ?? null}
              outgoing={next?.shot.transition ?? null}
            />
          </Sequence>
        );
      })}
    </>
  );
};

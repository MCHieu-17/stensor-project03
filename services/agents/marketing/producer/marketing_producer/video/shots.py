"""Shots of a chapter → render shots: sentence numbers and phrases become frames of the real voice."""

from __future__ import annotations

from stensor_contracts.marketing.motion import FPS
from stensor_contracts.marketing.video import (
    ChapterSpec,
    RenderCue,
    RenderSegment,
    RenderShot,
    ShotMotion,
    WordTiming,
)


def phrase_frame(caption: str, words: list[WordTiming], phrase: str, lead_frames: int) -> int | None:
    """Chapter-relative frame at which ``phrase`` starts to be spoken; None when the caption lacks it."""
    needle = phrase.lower().strip()
    at = caption.lower().find(needle) if needle else -1
    if at < 0 or not words:
        return None
    word = next((w for w in words if w.char_start >= at), words[-1])
    return lead_frames + round(word.start * FPS)


def _cues(motion: ShotMotion | None, caption: str, words: list[WordTiming], lead_frames: int) -> list[RenderCue]:
    cues = []
    for cue in (motion.cues if motion else []):
        frame = phrase_frame(caption, words, cue.phrase, lead_frames)
        if frame is not None:
            cues.append(RenderCue(frame=frame, effect=cue.effect))
    return sorted(cues, key=lambda c: c.frame)


def build_shots(
    chapter: ChapterSpec, segments: list[RenderSegment], words: list[WordTiming], lead_frames: int
) -> list[RenderShot]:
    """Empty when the chapter is a single, unstaged picture: the renderer then shows ``scene`` all along.

    A later shot starts when its sentence starts or its phrase is spoken. One that cannot be placed (no such
    sentence or phrase) or that starts no later than the previous shot is dropped, never the video.
    """
    staged = chapter.motion is not None or chapter.shots
    if not staged:
        return []
    motion = chapter.motion or ShotMotion()
    shots = [
        RenderShot(
            start_frame=0, scene=chapter.scene, enter=motion.enter, camera=motion.camera,
            transition=motion.transition, cues=_cues(motion, chapter.caption, words, lead_frames),
        )
    ]  # fmt: skip
    for shot in chapter.shots:
        if shot.from_phrase is not None:
            start = phrase_frame(chapter.caption, words, shot.from_phrase, lead_frames)
        elif shot.from_sentence is not None and shot.from_sentence < len(segments):
            start = lead_frames + round(segments[shot.from_sentence].start_sec * FPS)
        else:
            start = None
        if start is None or start <= shots[-1].start_frame:
            continue
        shots.append(
            RenderShot(
                start_frame=start, scene=shot.scene, enter=shot.enter, camera=shot.camera,
                transition=shot.transition, cues=_cues(shot, chapter.caption, words, lead_frames),
            )
        )  # fmt: skip
    return shots

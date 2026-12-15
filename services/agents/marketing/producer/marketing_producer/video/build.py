"""VideoSpec + chapter audio → render props (frame budget, word timings)."""

from __future__ import annotations

from stensor_contracts.marketing import SceneAudio
from stensor_contracts.marketing.format import FormatProfile
from stensor_contracts.marketing.motion import FPS
from stensor_contracts.marketing.video import (
    ExplainerProps,
    RenderBrand,
    RenderChapter,
    RenderFormat,
    RenderSegment,
    RenderSfx,
    VideoSpec,
)

from ..voice.script import ChapterScript
from .shots import build_shots
from .timing import build_segment_words, build_word_timings


def build_explainer_props(
    spec: VideoSpec,
    audio: list[SceneAudio],
    profile: FormatProfile,
    *,
    bgm_src: str | None = None,
    bgm_volume: float = 0.09,
    bgm_duck: float = 1.0,
    bgm_fade_sec: float = 1.0,
    sfx: list[RenderSfx] | None = None,
    brand: str | None = None,
    script: list[ChapterScript] | None = None,
    credit: str | None = None,
) -> ExplainerProps:
    """``audioSrc``/``bgmSrc`` stay storage-relative; the renderer turns them into URLs.

    With a ``script`` the audio holds one clip per sentence and every chapter gets ``segments``;
    without it ``audio`` is one clip per chapter (older posts and callers).
    """
    lead_sec, tail_sec = profile.timing.lead_sec, profile.timing.tail_sec
    cursor = 0
    chapters: list[RenderChapter] = []
    for index, chapter in enumerate(spec.chapters):
        lead_frames = round(lead_sec * FPS)
        segments: list[RenderSegment] = []
        if script is not None:
            clips = sorted((c for c in audio if c.index == index), key=lambda c: c.sentence or 0)
            sentences = script[index].sentences
            t, pieces = 0.0, []
            for sentence, clip in zip(sentences, clips, strict=False):
                dur = max(0.3, clip.duration_sec)
                at = chapter.caption.find(sentence.display)
                char_start = sentence.char_start if at < 0 else at
                segments.append(
                    RenderSegment(text=sentence.display, audio_src=clip.file, start_sec=t,
                                  duration_sec=dur, char_start=char_start)
                )  # fmt: skip
                pieces.append((sentence.display, char_start, t, clip.alignment, dur))
                t += dur + sentence.pause_after_sec
            duration = max(1.0, segments[-1].start_sec + segments[-1].duration_sec if segments else 3.0)
            words = build_segment_words(pieces, chapter.highlights, chapter.caption)
            audio_src = ""
        else:
            clip = audio[index] if index < len(audio) else None
            duration = max(1.0, clip.duration_sec if clip else 3.0)
            words = build_word_timings(
                chapter.caption, chapter.highlights, clip.alignment if clip else None, duration
            )
            audio_src = clip.file if clip else ""
        frames = max(24, round((lead_sec + duration + tail_sec) * FPS))
        chapters.append(
            RenderChapter(
                label=chapter.label,
                narration=chapter.narration,
                caption=chapter.caption,
                highlights=chapter.highlights,
                source=chapter.source or credit or profile.source_policy.default_text,
                scene=chapter.scene,
                audio_src=audio_src,
                audio_duration_sec=duration,
                start_frame=cursor,
                duration_in_frames=frames,
                lead_frames=lead_frames,
                words=words,
                segments=segments,
                shots=build_shots(chapter, segments, words, lead_frames),
            )
        )
        cursor += frames
    return ExplainerProps(
        title=spec.title,
        brand=brand or profile.brand.wordmark,
        chapters=chapters,
        bgm_src=bgm_src,
        bgm_volume=bgm_volume,
        bgm_duck=bgm_duck,
        bgm_fade_sec=bgm_fade_sec,
        sfx=sfx or [],
        media_base="",
        format=RenderFormat(
            palette=profile.palette.model_dump(by_alias=True),
            brand=RenderBrand(wordmark=profile.brand.wordmark, source_prefix=profile.brand.source_prefix),
        ),
    )


def total_seconds(props: ExplainerProps) -> float:
    return sum(c.duration_in_frames for c in props.chapters) / FPS

"""VideoSpec + chapter audio → render props (frame budget, word timings)."""

from __future__ import annotations

from stensor_contracts.marketing import SceneAudio
from stensor_contracts.marketing.format import FormatProfile
from stensor_contracts.marketing.video import (
    ExplainerProps,
    RenderBrand,
    RenderChapter,
    RenderFormat,
    VideoSpec,
)

from .timing import build_word_timings

FPS = 30


def build_explainer_props(
    spec: VideoSpec,
    audio: list[SceneAudio],
    profile: FormatProfile,
    *,
    bgm_src: str | None = None,
    bgm_volume: float = 0.09,
    brand: str | None = None,
) -> ExplainerProps:
    """``audioSrc``/``bgmSrc`` stay storage-relative; the renderer turns them into URLs."""
    lead_sec, tail_sec = profile.timing.lead_sec, profile.timing.tail_sec
    cursor = 0
    chapters: list[RenderChapter] = []
    for index, chapter in enumerate(spec.chapters):
        clip = audio[index] if index < len(audio) else None
        duration = max(1.0, clip.duration_sec if clip else 3.0)
        lead_frames = round(lead_sec * FPS)
        frames = max(24, round((lead_sec + duration + tail_sec) * FPS))
        chapters.append(
            RenderChapter(
                label=chapter.label,
                narration=chapter.narration,
                caption=chapter.caption,
                highlights=chapter.highlights,
                source=chapter.source,
                scene=chapter.scene,
                audio_src=clip.file if clip else "",
                audio_duration_sec=duration,
                start_frame=cursor,
                duration_in_frames=frames,
                lead_frames=lead_frames,
                words=build_word_timings(
                    chapter.caption, chapter.highlights, clip.alignment if clip else None, duration
                ),
            )
        )
        cursor += frames
    return ExplainerProps(
        title=spec.title,
        brand=brand or profile.brand.wordmark,
        chapters=chapters,
        bgm_src=bgm_src,
        bgm_volume=bgm_volume,
        media_base="",
        format=RenderFormat(
            palette=profile.palette.model_dump(by_alias=True),
            brand=RenderBrand(wordmark=profile.brand.wordmark, source_prefix=profile.brand.source_prefix),
        ),
    )


def total_seconds(props: ExplainerProps) -> float:
    return sum(c.duration_in_frames for c in props.chapters) / FPS

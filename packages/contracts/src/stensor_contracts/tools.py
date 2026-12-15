"""Payloads of the shared tool services (renderer, tts), called by agents rather than by Django."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import ConfigDict, Field

from .base import Model
from .marketing.video import ExplainerProps

# Every path below is relative to the storage root. Audio/bgm paths inside ``props`` are too:
# the renderer maps them to URLs of its own file server before handing them to the browser.


class RenderVideoInput(Model):
    props: ExplainerProps
    output_file: str
    concurrency: int | None = Field(default=None, ge=1, le=32)


class RenderVideoOutput(Model):
    file: str
    duration_sec: float
    frames: int


class RenderStillInput(Model):
    props: ExplainerProps
    output_file: str
    frame: int = Field(default=0, ge=0)
    # Also report text that does not fit its box (measured in the real browser, with the real fonts).
    measure: bool = False


class OverflowItem(Model):
    text: str  # the start of the text that overflows
    kind: Literal["clipped-x", "clipped-y", "off-canvas"]
    detail: str = ""


class RenderStillOutput(Model):
    file: str
    overflow: list[OverflowItem] = Field(default_factory=list)


class InspectMediaInput(Model):
    """Probe a video, sample frames and optionally extract mono 16 kHz audio for transcription."""

    file: str
    frames_dir: str
    audio_file: str | None = None
    frame_count: int = Field(default=8, ge=1, le=12)
    motion_strips: int = Field(default=6, ge=0, le=10)  # filmstrips of the liveliest moments, for vision


class MediaTech(Model):
    duration_sec: float
    width: int
    height: int
    fps: float
    video_codec: str
    audio_codec: str | None = None
    bitrate: float
    size_bytes: int


class ExtractedFrame(Model):
    at_sec: float
    file: str


class MotionStats(Model):
    moving_share: float
    static_share: float
    longest_static_sec: float
    static_long_sec: float
    shot_changes: int
    events_rate: float
    energy: list[float] = Field(default_factory=list)
    peaks: list[float] = Field(default_factory=list)


class MotionStrip(Model):
    """Four stills across ``span_sec`` tiled 2×2 into one image: what changes between them is the motion."""

    at_sec: float
    span_sec: float
    file: str


class InspectMediaOutput(Model):
    tech: MediaTech
    frames: list[ExtractedFrame]
    palette: list[str] = Field(default_factory=list)
    scene_cuts: list[float] = Field(default_factory=list)  # seconds of hard cuts / big changes
    motion: MotionStats | None = None
    motion_strips: list[MotionStrip] = Field(default_factory=list)
    audio_file: str | None = None
    warnings: list[str] = Field(default_factory=list)


# ---- tts -----------------------------------------------------------------------------------------


class TtsSynthesizeInput(Model):
    """Speak ``text`` and write a WAV to ``output_file``; optionally align it to ``align_text``."""

    engine: str = Field(min_length=1, max_length=40)
    voice: str | None = Field(default=None, max_length=120)
    text: str = Field(min_length=1, max_length=4000)
    align_text: str | None = Field(default=None, max_length=4000)  # defaults to ``text``
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    align: bool = True
    output_file: str = Field(min_length=1, max_length=300)


class TtsSynthesizeOutput(Model):
    file: str
    engine: str
    voice: str | None = None
    sample_rate: int
    duration_sec: float
    # ElevenLabs-shaped: characters + character_{start,end}_times_seconds (None when not aligned)
    alignment: dict[str, Any] | None = None
    aligner: dict[str, Any] | None = None


class TranscribeInput(Model):
    """Transcribe a WAV already in storage (e.g. the ``audio_file`` of ``tools.media.inspect``)."""

    audio_file: str = Field(min_length=1, max_length=300)
    language: str = Field(default="vi", max_length=12)


class TranscribeOutput(Model):
    model_config = ConfigDict(extra="allow")  # engine-specific extras (segments, timings...)

    text: str = ""
    words: list[dict[str, Any]] = Field(default_factory=list)
    aligner: dict[str, Any] | None = None

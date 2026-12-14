"""Payloads of the shared tool services (renderer, ...), called by agents rather than by Django."""

from __future__ import annotations

from pydantic import Field

from .base import Model
from .video import ExplainerProps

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


class RenderStillOutput(Model):
    file: str


class InspectMediaInput(Model):
    """Probe a video, sample frames and optionally extract mono 16 kHz audio for transcription."""

    file: str
    frames_dir: str
    audio_file: str | None = None
    frame_count: int = Field(default=6, ge=1, le=12)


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


class InspectMediaOutput(Model):
    tech: MediaTech
    frames: list[ExtractedFrame]
    palette: list[str] = Field(default_factory=list)
    audio_file: str | None = None
    warnings: list[str] = Field(default_factory=list)

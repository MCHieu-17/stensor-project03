"""Marketing department contracts.

This module holds the task payloads (input/output of each ``marketing.*`` capability); the domain
models live next to it: ``.format`` (video rules), ``.research`` and ``.video`` (plans, specs and
the explainer props the renderer draws). A new department gets its own subpackage like this one;
the protocol shared by every service stays at the package root (``tasks``, ``agent``, ``tools``).
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from ..base import CamelModel
from .format import FormatProfile, SampleAnalysis
from .research import ResearchBundle, ResearchMeta, ResearchPolicy, ResearchRecord
from .video import PlanVariant, PlatformCaption, VideoSpec

# --------------------------------------------------------------------------- shared


class VoiceSnapshot(CamelModel):
    """Stored on a post so retries/quick-fixes keep the same voice."""

    provider: Literal["local", "elevenlabs"] = "local"
    engine: str
    voice: str
    speed: float = Field(default=1.0, ge=0.5, le=2.0)


class Alignment(CamelModel):
    characters: list[str]
    starts: list[float]
    ends: list[float]


class SceneAudio(CamelModel):
    index: int  # chapter index
    sentence: int | None = None  # sentence inside the chapter; None for a whole-chapter clip
    cache_key: str
    file: str  # path relative to the storage root
    duration_sec: float
    alignment: Alignment | None = None


# --------------------------------------------------------------------------- planner agent


class ResearchInput(CamelModel):
    idea: str
    feedback: str = ""
    policy: ResearchPolicy = "auto"


class ResearchOutput(CamelModel):
    meta: ResearchMeta
    record: ResearchRecord | None = None


class PlanInput(CamelModel):
    idea: str
    feedback: str = ""
    previous: list[PlanVariant] = Field(default_factory=list)
    research: ResearchBundle | None = None
    format_profile: FormatProfile


class PlanOutput(CamelModel):
    variants: list[PlanVariant]
    failures: list[str] = Field(default_factory=list)
    adjustments: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- producer agent

ProduceStep = Literal["writing_spec", "synthesizing", "rendering"]


class ProduceInput(CamelModel):
    project_id: str
    post_id: str
    variant: PlanVariant
    format_profile: FormatProfile
    voice: VoiceSnapshot
    spec: VideoSpec | None = None  # reused on retry; ignored when ``feedback`` is set
    feedback: str | None = None  # quick-fix instructions


class ProduceOutput(CamelModel):
    spec: VideoSpec
    audio: list[SceneAudio]
    video_file: str  # all files relative to the storage root
    poster_file: str | None = None
    thumb_files: list[str] = Field(default_factory=list)
    srt_file: str | None = None
    duration_sec: float
    captions: list[PlatformCaption] = Field(default_factory=list)  # written when the plan had none


class SampleAnalyzeInput(CamelModel):
    sample_id: str
    file: str  # relative to the storage root
    frames_dir: str  # relative output folder for extracted frames
    vision: bool = True


class SampleAnalyzeOutput(CamelModel):
    analysis: SampleAnalysis
    frame_files: list[str] = Field(default_factory=list)


class FormatDraftInput(CamelModel):
    instruction: str
    base_profile: FormatProfile
    next_version: str  # e.g. "v2"
    samples: list[SampleAnalysis] = Field(default_factory=list)
    sample_hashes: list[str] = Field(default_factory=list)


class FormatDraftOutput(CamelModel):
    proposed: FormatProfile
    rationale: str = ""
    warnings: list[str] = Field(default_factory=list)
    change_notes: list[str] = Field(default_factory=list)

"""Format profile models (versioned video rules), ported from ``the old TypeScript code (tag legacy-nextjs-monolith)``."""

from __future__ import annotations

import re
from typing import Annotated, Any, Literal

from pydantic import Field, StringConstraints, model_validator

from ..base import StrictCamelModel, bounded
from .video import SCENE_LAYOUTS, SceneLayoutName

VersionId = Annotated[str, StringConstraints(pattern=r"^v\d+$")]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
Color = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, pattern=r"(?i)^(#[0-9a-f]{3}|#[0-9a-f]{6}|rgba?\([\d\s.,%]+\))$"
    ),
]


class Palette(StrictCamelModel):
    cream: Color
    paper: Color
    navy: Color
    coral: Color
    yellow: Color
    blue: Color
    sky: Color
    periwinkle: Color
    periwinkle_soft: Color
    teal: Color
    red: Color
    muted: Color
    grid_line: Color
    grid_line_major: Color


class LayoutPolicy(StrictCamelModel):
    allowed: list[SceneLayoutName] = Field(min_length=5, max_length=len(SCENE_LAYOUTS))
    first: list[SceneLayoutName] = Field(min_length=1)
    last: list[SceneLayoutName] = Field(min_length=1)
    max_repeat: int = Field(ge=1, le=4)
    min_distinct: int = Field(ge=3, le=len(SCENE_LAYOUTS))
    no_adjacent_repeat: bool


class FormatLimits(StrictCamelModel):
    # Soft: how far a chapter may run past ``narrationWordsMax`` before it must be rewritten. Models
    # cannot count words exactly; the TOTAL and the caption characters stay hard limits.
    words_tolerance_pct: int = Field(default=15, ge=0, le=40)
    chapters: int = Field(ge=4, le=12)
    narration_words_min: int = Field(ge=12, le=60)
    narration_words_max: int = Field(ge=16, le=70)
    narration_words_total_min: int = Field(ge=40, le=840)
    narration_words_total_max: int = Field(ge=40, le=840)
    last_chapter_words_min: int = Field(ge=5, le=40)
    caption_chars_max: int = Field(ge=120, le=300)
    post_caption_words_max: int = Field(ge=15, le=80)
    post_caption_chars_max: int = Field(ge=180, le=500)
    angle_chars_max: int = Field(ge=40, le=200)
    title_chars_max: int = Field(ge=40, le=200)
    hook_chars_max: int = Field(ge=40, le=220)
    why_it_works_chars_max: int = Field(ge=80, le=600)
    visual_idea_chars_max: int = Field(ge=60, le=400)
    chapter_label_max: int = Field(ge=8, le=40)
    source_chars_max: int = Field(ge=20, le=120)
    duration_sec_min: int = Field(ge=30, le=240)
    duration_sec_max: int = Field(ge=45, le=300)
    # Subtitles flip sentence by sentence (two lines at most), so a single sentence has its own cap.
    sentence_words_max: int = Field(default=24, ge=8, le=40)


class FormatStructureBeat(StrictCamelModel):
    key: bounded(24, 1)
    label: bounded(24, 2)
    goal: bounded(240, 8)
    preferred_layouts: list[SceneLayoutName] = Field(min_length=1)


class Brand(StrictCamelModel):
    wordmark: bounded(24, 1)
    source_prefix: bounded(24)


class Timing(StrictCamelModel):
    words_per_second: float = Field(ge=1, le=5)
    target_wpm: int = Field(ge=60, le=260)
    lead_sec: float = Field(ge=0, le=2)
    tail_sec: float = Field(ge=0, le=3)


class Language(StrictCamelModel):
    tone: bounded(600, 10)
    rules: list[bounded(240, 3)] = Field(max_length=20)
    banned: list[bounded(120, 1)] = Field(max_length=20)
    numbers_as_words: bool


class Visual(StrictCamelModel):
    brief: bounded(1200, 10)
    layout_policy: LayoutPolicy


class SourcePolicy(StrictCamelModel):
    """The credit line (small text, bottom-left) is on screen in EVERY chapter: the chapter's own source
    when it cites facts, else the video-wide credit (the publishers the plan used), else ``default_text``."""

    default_text: bounded(64, 1) = "stensor tổng hợp"
    general_sources_max: int = Field(default=2, ge=1, le=4)  # publishers named in the video-wide credit


class VoiceStyle(StrictCamelModel):
    pace: bounded(80)
    delivery: bounded(300)
    english_terms: bounded(200)


class ProfileMetadata(StrictCamelModel):
    change_notes: list[bounded(240)] = Field(max_length=12)
    warnings: list[bounded(240)] = Field(max_length=12)


# Read by the producer's voice step (lexicon, pauses) and by the renderer (bgm, sfx).
DEFAULT_LEXICON: dict[str, str] = {
    "AI": "ây ai", "GPU": "gi pi iu", "CPU": "xi pi iu", "TPU": "ti pi iu", "LLM": "eo eo em",
    "API": "ây pi ai", "GPT": "gi pi ti", "AGI": "ây gi ai", "NLP": "en eo pi", "CEO": "xi i âu",
    "IT": "ai ti", "UI": "diu ai", "UX": "diu ếch", "IoT": "ai âu ti", "USB": "diu ét bi",
    "OpenAI": "âu pần ây ai", "ChatGPT": "chát gi pi ti", "NVIDIA": "en vi đi a",
    "GitHub": "gít hấp", "Google": "gu gồ", "YouTube": "diu túp", "TikTok": "tích tóc",
}  # fmt: skip


class BgmRules(StrictCamelModel):
    enabled: bool = True
    moods: list[bounded(24, 2)] = Field(default_factory=lambda: ["calm", "tech"], max_length=6)
    volume: float = Field(default=0.12, ge=0.02, le=0.4)  # level while nobody speaks
    duck_to: float = Field(default=0.45, ge=0.1, le=1.0)  # share of that level kept under the voice
    fade_sec: float = Field(default=1.0, ge=0, le=3)


class SfxRules(StrictCamelModel):
    enabled: bool = True
    kinds: list[bounded(24, 2)] = Field(default_factory=lambda: ["whoosh"], max_length=6)
    max_per_video: int = Field(default=6, ge=0, le=20)
    volume: float = Field(default=0.5, ge=0.05, le=1.0)


class AudioRules(StrictCamelModel):
    """How the video sounds. Every field has a reader (see tests): nothing here is decoration."""

    # Spelled-out readings for words the TTS gets wrong, e.g. {"GPU": "gi pi iu"} (case-insensitive).
    lexicon: dict[bounded(40, 1), bounded(80, 1)] = Field(default_factory=lambda: dict(DEFAULT_LEXICON), max_length=200)
    sentence_pause_ms: int = Field(default=200, ge=0, le=1500)
    question_pause_ms: int = Field(default=350, ge=0, le=1500)
    bgm: BgmRules = Field(default_factory=BgmRules)
    sfx: SfxRules = Field(default_factory=SfxRules)


# Editable sections shared by a stored profile and an agent proposal.
class _EditableSections(StrictCamelModel):
    label: bounded(80, 1)
    brand: Brand
    palette: Palette
    timing: Timing
    limits: FormatLimits
    structure: list[FormatStructureBeat] = Field(min_length=4, max_length=12)
    language: Language
    visual: Visual
    source_policy: SourcePolicy
    voice_style: VoiceStyle
    audio: AudioRules = Field(default_factory=AudioRules)


PROFILE_SCHEMA_VERSION = 2


def upgrade_profile(data: Any) -> Any:
    """Profiles stored as v1 keep loading: new sections are filled with their defaults."""
    if not isinstance(data, dict):
        return data
    out = dict(data)
    if out.get("schemaVersion", out.get("schema_version", 1)) < 2:
        out["schemaVersion"] = 2
        out.pop("schema_version", None)
    policy = out.get("sourcePolicy")
    if isinstance(policy, dict):  # v1/v2 policy: a per-chapter cap that no longer exists
        out["sourcePolicy"] = {k: v for k, v in policy.items() if k not in ("maxCreditedChapters", "creditFormat")}
    return out


class FormatProfile(_EditableSections):
    schema_version: Literal[1, 2] = PROFILE_SCHEMA_VERSION
    id: VersionId
    status: Literal["draft", "active", "archived"]
    created_at: str = Field(min_length=10, max_length=40)
    published_at: str | None = Field(default=None, min_length=10, max_length=40)
    based_on: VersionId | None
    render_spec_version: Literal[1] = 1
    instruction: str = Field(max_length=4000)
    summary: bounded(800, 3)
    sample_hashes: list[Sha256] = Field(max_length=50)
    metadata: ProfileMetadata

    @model_validator(mode="before")
    @classmethod
    def _upgrade(cls, data: Any) -> Any:
        return upgrade_profile(data)

    @model_validator(mode="after")
    def _cross_checks(self) -> FormatProfile:
        errors = format_profile_issues(self)
        if errors:
            raise ValueError(" | ".join(errors))
        return self


class FormatProposal(StrictCamelModel):
    """The format editor returns editable sections; ids/metadata are server-owned."""

    summary: bounded(800, 3)
    rationale: bounded(3000, 10)
    change_notes: list[bounded(240)] = Field(max_length=12)
    warnings: list[bounded(240)] = Field(max_length=12)
    profile: _EditableSections


class FormatIndexEntry(StrictCamelModel):
    id: VersionId
    status: Literal["active", "archived"]
    created_at: str
    published_at: str | None = None
    checksum: str = Field(min_length=64, max_length=64)
    sample_hashes: list[Sha256]
    summary: str = Field(max_length=800)


class FormatIndex(StrictCamelModel):
    schema_version: Literal[1] = 1
    active: VersionId
    versions: list[FormatIndexEntry] = Field(min_length=1)


class FormatDraft(StrictCamelModel):
    schema_version: Literal[1] = 1
    id: str = Field(min_length=4, max_length=40)
    status: Literal["queued", "running", "ready", "failed"]
    instruction: bounded(2000, 10)
    base_version: VersionId
    sample_hashes: list[Sha256]
    created_at: str
    updated_at: str
    error: str | None = Field(default=None, max_length=2000)
    proposed: FormatProfile | None = None
    rationale: str | None = Field(default=None, max_length=3000)
    warnings: list[str] = Field(default_factory=list, max_length=12)
    change_notes: list[str] = Field(default_factory=list, max_length=20)


class SampleVisual(StrictCamelModel):
    """What the vision pass SAW, as fields (not prose), so several samples can be compared by code."""

    caption_position: Literal["top", "middle", "bottom", "none", "unknown"] = "unknown"
    caption_lines: int | None = Field(default=None, ge=0, le=8)
    caption_style: bounded(240) | None = None
    hook_kind: bounded(160) | None = None  # e.g. "câu hỏi", "con số", "so sánh trước-sau"
    beats: list[bounded(100)] = Field(default_factory=list, max_length=12)  # in order of appearance
    motifs: list[bounded(100)] = Field(default_factory=list, max_length=8)
    brand_note: bounded(200) | None = None


class SampleAnalysis(StrictCamelModel):
    duration_sec: float = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: float = Field(gt=0)
    video_codec: str = Field(max_length=40)
    audio_codec: str | None = Field(default=None, max_length=40)
    bitrate: float = Field(ge=0)
    word_count: int | None = Field(default=None, ge=0)
    speech_rate_wpm: float | None = Field(default=None, ge=0)
    pause_count: int | None = Field(default=None, ge=0)
    estimated_chapters: int | None = Field(default=None, gt=0)
    scene_cuts: list[float] = Field(default_factory=list, max_length=200)  # measured, in seconds
    visual: SampleVisual | None = None
    palette: list[str] = Field(default_factory=list, max_length=8)
    visual_notes: str | None = Field(default=None, max_length=3000)
    transcript_excerpt: str | None = Field(default=None, max_length=4000)
    warnings: list[str] = Field(default_factory=list, max_length=12)


class SampleRecord(StrictCamelModel):
    schema_version: Literal[1] = 1
    id: Annotated[str, StringConstraints(pattern=r"^sample-[a-f0-9]{8}$")]
    file_name: str = Field(min_length=1, max_length=200)
    relative_path: str = Field(min_length=1, max_length=300)
    hash: Sha256
    size: int = Field(gt=0)
    uploaded_at: str
    status: Literal["queued", "processing", "ready", "failed"]
    error: str | None = Field(default=None, max_length=2000)
    analysis: SampleAnalysis | None = None


# --------------------------------------------------------------------------- cross-field rules


def _luminance(color: str) -> float | None:
    match = re.fullmatch(r"#([0-9a-fA-F]{6})", color.strip())
    if not match:
        return None
    value = match.group(1)
    channels = [int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(a: str, b: str) -> float | None:
    la, lb = _luminance(a), _luminance(b)
    if la is None or lb is None:
        return None
    light, dark = (la, lb) if la > lb else (lb, la)
    return (light + 0.05) / (dark + 0.05)


def soft_words_max(limits: FormatLimits) -> int:
    """Per-chapter acceptance ceiling: the target maximum plus the format's tolerance."""
    return limits.narration_words_max + max(
        3, round(limits.narration_words_max * limits.words_tolerance_pct / 100)
    )


def format_profile_issues(profile: FormatProfile) -> list[str]:
    """All cross-field problems of a profile (empty list = valid)."""
    import math

    lim, timing, policy = profile.limits, profile.timing, profile.visual.layout_policy
    issues: list[str] = []
    if lim.narration_words_min > lim.narration_words_max:
        issues.append("Số từ tối thiểu không được lớn hơn tối đa.")
    if lim.duration_sec_min >= lim.duration_sec_max:
        issues.append("Thời lượng tối thiểu phải nhỏ hơn tối đa.")
    if lim.narration_words_total_min > lim.narration_words_total_max:
        issues.append("Tổng từ tối thiểu không được lớn hơn tối đa.")

    floor = (lim.chapters - 1) * lim.narration_words_min + lim.last_chapter_words_min
    ceil = lim.chapters * lim.narration_words_max
    if lim.narration_words_total_min < floor:
        issues.append(f"Tổng từ tối thiểu phải ≥ {floor} với {lim.chapters} chương hiện tại.")
    if lim.narration_words_total_max > ceil:
        issues.append(f"Tổng từ tối đa phải ≤ {ceil} với {lim.chapters} chương hiện tại.")
    min_chars = math.ceil(lim.narration_words_max * 4.2)
    if lim.caption_chars_max < min_chars:
        issues.append(
            f"Giới hạn ký tự quá thấp cho {lim.narration_words_max} từ; cần ít nhất {min_chars} ký tự."
        )

    speech = lim.narration_words_total_max / timing.words_per_second
    overhead = lim.chapters * (timing.lead_sec + timing.tail_sec)
    if lim.duration_sec_max < speech + overhead:
        issues.append(
            f"Thời lượng tối đa không đủ cho {lim.narration_words_total_max} từ "
            f"(cần ít nhất {math.ceil(speech + overhead)} giây)."
        )
    if len(profile.structure) != lim.chapters:
        issues.append(f"Cấu trúc phải có đúng {lim.chapters} nhịp (hiện {len(profile.structure)}).")
    if policy.min_distinct > lim.chapters:
        issues.append("Số layout tối thiểu vượt số chương.")
    if any(n not in policy.allowed for n in policy.first):
        issues.append("Layout mở bài không nằm trong danh sách cho phép.")
    if any(n not in policy.allowed for n in policy.last):
        issues.append("Layout kết bài không nằm trong danh sách cho phép.")
    for beat in profile.structure:
        if any(n not in policy.allowed for n in beat.preferred_layouts):
            issues.append(f'Nhịp "{beat.label}" dùng layout không nằm trong danh sách cho phép.')

    for fg, bg in (("navy", "cream"), ("navy", "paper")):
        ratio = contrast_ratio(getattr(profile.palette, fg), getattr(profile.palette, bg))
        if ratio is not None and ratio < 4.5:
            issues.append(f"Tương phản {fg}/{bg} chỉ {ratio:.1f}:1, cần ít nhất 4.5:1.")
    return issues


def default_format_profile() -> FormatProfile:
    """The built-in v1 profile (used by CLIs, tests and as the seed of a fresh database)."""
    import json
    from importlib.resources import files

    raw = files("stensor_contracts.marketing").joinpath("defaults/format_v1.json").read_text("utf-8")
    return FormatProfile.model_validate(json.loads(raw))

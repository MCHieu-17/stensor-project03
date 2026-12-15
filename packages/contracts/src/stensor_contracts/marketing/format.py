"""Format profile models (versioned video rules), ported from ``the old TypeScript code (tag legacy-nextjs-monolith)``."""

from __future__ import annotations

import re
from typing import Annotated, Any, Literal

from pydantic import Field, StringConstraints, model_validator

from ..base import StrictCamelModel, bounded
from .motion import (
    CAMERA_NAMES,
    EMPHASIS_NAMES,
    ENTER_NAMES,
    TRANSITION_NAMES,
    CameraName,
    EmphasisName,
    EnterName,
    TransitionName,
)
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
    # The planner picks how many chapters the idea needs, inside this range.
    chapters_min: int = Field(default=4, ge=4, le=12)
    chapters_max: int = Field(default=10, ge=4, le=12)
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
    # Subtitles flip sentence by sentence (two lines at most), so a single sentence has its own HARD cap.
    # The per-chapter word counts above are TARGETS (warnings); what breaks a video is a long sentence,
    # a chapter that runs past ``chapter_sec_max`` seconds, or a total outside the duration range.
    sentence_words_max: int = Field(default=24, ge=8, le=40)
    sentence_chars_max: int = Field(default=170, ge=60, le=400)
    chapter_sec_max: int = Field(default=26, ge=10, le=40)


class FormatStructureBeat(StrictCamelModel):
    """One beat of the LIBRARY the planner draws from. It may reorder, skip or add beats; only a beat
    marked ``required`` must appear, and ``position`` says where it tends to go."""

    key: bounded(24, 1)
    label: bounded(24, 2)
    goal: bounded(240, 8)
    preferred_layouts: list[SceneLayoutName] = Field(min_length=1)
    position: Literal["open", "middle", "close", "any"] = "any"
    required: bool = False


class Brand(StrictCamelModel):
    wordmark: bounded(24, 1)
    source_prefix: bounded(24)
    # The closing call to action; ``{wordmark}`` is replaced by the wordmark.
    cta_title: bounded(30, 1) = "Bình luận cho mình biết"
    cta_action: bounded(30, 1) = "Theo dõi {wordmark}"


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



# ---------------------------------------------------------------------------- content and motion rules
# Both sections are DATA the format editor can patch; the agents' prompts are compiled from them.

DEFAULT_HOOK_KINDS: list[dict[str, str]] = [
    {"key": "question", "instruction": 'Mở bằng CÂU HỎI hoặc tình huống quen thuộc kiểu "bạn có bao giờ...". Giọng gần gũi, đời thường.'},
    {"key": "number", "instruction": "Mở bằng MỘT CON SỐ gây bất ngờ lấy từ dữ liệu tham khảo; nêu con số ngay câu đầu, giải thích ở các chương sau.", "needsFigure": True},
    {"key": "contrast", "instruction": 'Mở bằng SO SÁNH trước–sau hoặc cấu trúc "không phải X mà là Y"; tạo khoảng trống thông tin để người xem ở lại.'},
    {"key": "story", "instruction": "Mở bằng MỘT TÌNH HUỐNG hoặc câu chuyện ngắn có nhân vật/sự kiện cụ thể, rồi mới nói ra bài học."},
    {"key": "myth", "instruction": "Mở bằng MỘT HIỂU LẦM phổ biến rồi lật lại nó bằng điều thực sự đúng."},
    {"key": "stakes", "instruction": "Mở bằng ĐIỀU CÓ THỂ XẢY RA hoặc cái giá của việc không hiểu chủ đề này, kể từ góc người xem."},
]  # fmt: skip

DEFAULT_STORY_SHAPES: list[dict[str, str]] = [
    {"key": "explain", "label": "Giải thích từ gốc", "outline": "tình huống quen → nó là gì → nó vận hành thế nào → ví dụ → giới hạn → kết", "when": "chủ đề là một khái niệm mới, cần giải thích"},
    {"key": "myth", "label": "Hiểu lầm → sự thật", "outline": "hiểu lầm phổ biến → vì sao nhiều người tin → sự thật → bằng chứng → điều nên làm", "when": "có niềm tin sai phổ biến để lật lại"},
    {"key": "news", "label": "Tin nóng", "outline": "điều vừa xảy ra → vì sao quan trọng → ai liên quan → điều tiếp theo", "when": "chủ đề là tin mới, cần ngắn gọn"},
    {"key": "list", "label": "Vài điều cần biết", "outline": "mở bằng vấn đề → 3–4 điều cần biết, mỗi điều một chương → chốt lại", "when": "chủ đề có nhiều ý ngang hàng"},
]  # fmt: skip


class HookKind(StrictCamelModel):
    key: bounded(24, 2)
    instruction: bounded(300, 10)
    needs_figure: bool = False  # only offered when the research holds a reliable figure


class StoryShape(StrictCamelModel):
    """A way to shape the whole video. The angle step picks one per variant, so the three variants differ
    in structure, not only in their first line."""

    key: bounded(24, 2)
    label: bounded(40, 2)
    outline: bounded(240, 5)
    when: bounded(160, 3)


class ContentRules(StrictCamelModel):
    """What the video is ABOUT and who it is for: guidance for the planner, never a rigid template."""

    channel_topic: bounded(120, 2) = "công nghệ và AI"
    audience: bounded(300, 10) = "người Việt quan tâm công nghệ nhưng không nhất thiết là dân kỹ thuật"
    hook_kinds: list[HookKind] = Field(
        default_factory=lambda: [HookKind(**h) for h in DEFAULT_HOOK_KINDS], min_length=1, max_length=10
    )
    story_shapes: list[StoryShape] = Field(
        default_factory=lambda: [StoryShape(**h) for h in DEFAULT_STORY_SHAPES], min_length=1, max_length=8
    )
    # Figures a whole video may state (every one must come from the research); None = no cap.
    max_figures: int | None = Field(default=3, ge=0, le=12)
    # Optional sample of a well-sized chapter, shown to the writer as a length reference.
    example_narration: bounded(400) | None = None


class MotionRules(StrictCamelModel):
    """How alive the picture must be. Measured on the sample videos; checked on every spec by the director."""

    # No stretch longer than this may pass without something happening (a new shot, an element entering,
    # an emphasis cue). Camera drift is ambient and does not count.
    max_static_sec: float = Field(default=4.0, ge=1.5, le=15)
    shot_every_sec: float = Field(default=3.5, ge=1.5, le=12)  # a visual change at least this often
    on_screen_words_max: int = Field(default=16, ge=4, le=60)  # words in one shot, subtitles excluded
    kinetic_text: bool = True  # big words that pop in with the voice
    canvas: bool = True  # the director may compose a free canvas (elements on a grid)
    enter: list[EnterName] = Field(default_factory=lambda: list(ENTER_NAMES), min_length=1)
    emphasis: list[EmphasisName] = Field(default_factory=lambda: list(EMPHASIS_NAMES), min_length=1)
    camera: list[CameraName] = Field(default_factory=lambda: list(CAMERA_NAMES), min_length=1)
    transitions: list[TransitionName] = Field(default_factory=lambda: list(TRANSITION_NAMES), min_length=1)


# Editable sections shared by a stored profile and an agent proposal.
class _EditableSections(StrictCamelModel):
    label: bounded(80, 1)
    brand: Brand
    palette: Palette
    timing: Timing
    limits: FormatLimits
    structure: list[FormatStructureBeat] = Field(min_length=2, max_length=16)
    language: Language
    visual: Visual
    source_policy: SourcePolicy
    voice_style: VoiceStyle
    audio: AudioRules = Field(default_factory=AudioRules)
    content: ContentRules = Field(default_factory=ContentRules)
    motion: MotionRules = Field(default_factory=MotionRules)


PROFILE_SCHEMA_VERSION = 3


def upgrade_profile(data: Any) -> Any:
    """Profiles stored by an older version keep loading: removed fields are mapped, new sections get
    their defaults. Each step runs once (it checks the stored version), so later edits are never undone."""
    if not isinstance(data, dict):
        return data
    out = dict(data)
    version = out.get("schemaVersion", out.get("schema_version", 1))
    out.pop("schema_version", None)
    policy = out.get("sourcePolicy")
    if isinstance(policy, dict):  # v1/v2 policy: a per-chapter cap that no longer exists
        out["sourcePolicy"] = {k: v for k, v in policy.items() if k not in ("maxCreditedChapters", "creditFormat")}
    if version < 3:
        out["schemaVersion"] = 3
        limits = out.get("limits")
        if isinstance(limits, dict) and "chapters" in limits:  # exactly N chapters → a range around it
            n = int(limits["chapters"])
            limits = {k: v for k, v in limits.items() if k != "chapters"}
            limits["chaptersMin"] = min(4, n)
            limits["chaptersMax"] = max(10, n)
            out["limits"] = limits
        structure = out.get("structure")
        if isinstance(structure, list) and structure and all(isinstance(b, dict) for b in structure):
            beats = [dict(b) for b in structure]
            beats[0].setdefault("position", "open")
            beats[-1].setdefault("position", "close")
            out["structure"] = beats
        visual = out.get("visual")
        if isinstance(visual, dict):
            layout = visual.get("layoutPolicy")
            if isinstance(layout, dict) and isinstance(layout.get("allowed"), list):
                missing = [n for n in SCENE_LAYOUTS if n not in layout["allowed"]]  # layouts added since
                visual = {**visual, "layoutPolicy": {**layout, "allowed": [*layout["allowed"], *missing]}}
            brief = visual.get("brief")
            if isinstance(brief, str):  # the old brief forbade the very motion the video now needs
                visual = {**visual, "brief": re.sub(r",?\s*không hiệu ứng hào nhoáng", "", brief)}
            out["visual"] = visual
    return out


class FormatProfile(_EditableSections):
    schema_version: Literal[1, 2, 3] = PROFILE_SCHEMA_VERSION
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
    # Motion the vision pass SAW between the tiles of a motion strip, named in the renderer's vocabulary
    # ("enter:pop", "camera:push"...). Names outside the vocabulary are dropped by ``VisionNotes.visual``.
    effects: list[bounded(40)] = Field(default_factory=list, max_length=24)
    unknown_effects: list[bounded(120)] = Field(default_factory=list, max_length=8)  # seen, but no name fits
    on_screen_words: int | None = Field(default=None, ge=0, le=200)  # typical number of words visible at once


class SampleMotion(StrictCamelModel):
    """How alive the picture is, measured from frame differences (no model involved)."""

    moving_share: float = Field(ge=0, le=1)  # share of the time something moves on screen
    longest_static_sec: float = Field(ge=0)
    static_long_sec: float = Field(ge=0)  # time spent in still stretches of 3 s or more
    shot_changes: int = Field(ge=0)  # the picture was replaced (cut or fast transition)
    events_rate: float = Field(ge=0)  # starts of a movement burst after a still moment
    energy: list[float] = Field(default_factory=list, max_length=600)  # change per second, 0..1
    peaks: list[float] = Field(default_factory=list, max_length=12)  # seconds of the liveliest moments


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
    motion: SampleMotion | None = None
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


def chapter_words_cap(words_max: int, sec_max: int, words_per_second: float) -> int:
    """Hard ceiling for one chapter's words: what the voice can say in ``sec_max`` seconds."""
    return max(words_max, round(sec_max * words_per_second))


def chapter_chars_cap(words_cap: int) -> int:
    return round(words_cap * 6)


def profile_chapter_chars_cap(profile: FormatProfile) -> int:
    lim = profile.limits
    return chapter_chars_cap(chapter_words_cap(lim.narration_words_max, lim.chapter_sec_max, profile.timing.words_per_second))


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

    if lim.chapters_min > lim.chapters_max:
        issues.append("Số chương tối thiểu không được lớn hơn tối đa.")
    min_chars = math.ceil(lim.narration_words_max * 4.2)
    if lim.caption_chars_max < min_chars:
        issues.append(
            f"Giới hạn ký tự quá thấp cho {lim.narration_words_max} từ; cần ít nhất {min_chars} ký tự."
        )
    if lim.sentence_chars_max < math.ceil(lim.sentence_words_max * 4.2):
        issues.append(f"Giới hạn ký tự mỗi câu quá thấp cho {lim.sentence_words_max} từ.")

    speech = lim.narration_words_total_max / timing.words_per_second
    overhead = lim.chapters_max * (timing.lead_sec + timing.tail_sec)
    if lim.duration_sec_max < speech + overhead:
        issues.append(
            f"Thời lượng tối đa không đủ cho {lim.narration_words_total_max} từ "
            f"(cần ít nhất {math.ceil(speech + overhead)} giây)."
        )
    if policy.min_distinct > lim.chapters_max:
        issues.append("Số layout tối thiểu vượt số chương tối đa.")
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

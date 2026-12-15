"""Plan, scene and render-time models (ported from ``the old TypeScript code (tag legacy-nextjs-monolith)``)."""

from __future__ import annotations

from typing import Annotated, Literal, get_args

from pydantic import Field, field_validator

from ..base import CamelModel, bounded

IllustrationName = Literal[
    "person", "person-thinking", "robot-arm", "car", "gamepad", "phone", "globe", "chip", "lock",
    "chat", "comment", "cloud", "clock", "mountain", "sun", "tree", "ball-fall", "database",
    "document", "play", "spark", "world-grid", "cube", "graph", "check", "cross",
]  # fmt: skip
ILLUSTRATION_NAMES: tuple[str, ...] = get_args(IllustrationName)
# UI-only glyphs are not selectable by the planner.
PROMPT_ILLUSTRATIONS = tuple(n for n in ILLUSTRATION_NAMES if n not in {"check", "cross"})

# Platforms only decide which caption is written; the video itself is shared by all of them.
Platform = Literal["tiktok", "reels", "shorts"]
PLATFORMS: tuple[str, ...] = get_args(Platform)
PLATFORM_LABEL: dict[str, str] = {
    "tiktok": "TikTok",
    "reels": "Instagram Reels",
    "shorts": "YouTube Shorts",
}

# --------------------------------------------------------------------------- plans


# What a chapter's picture should be, in words the renderer can actually draw. The planner picks a
# kind per chapter; the director turns it into a concrete layout (KIND_LAYOUTS lists the candidates).
VisualKind = Literal[
    "analogy", "define", "flow", "demo", "stat", "timeline", "compare", "list", "quiz", "cta", "hero",
    "quote", "entities", "code", "change",
]  # fmt: skip
VISUAL_KINDS: tuple[str, ...] = get_args(VisualKind)
VISUAL_KIND_HELP: dict[str, str] = {
    "analogy": "ví dụ đời thường để mở bài",
    "define": "định nghĩa một khái niệm",
    "flow": "cơ chế hai bước (vào → ra, trước → sau)",
    "demo": "câu lệnh / sản phẩm AI biến thành kết quả",
    "stat": "một con số hoặc tỉ lệ",
    "timeline": "mốc thời gian 2–4 điểm",
    "compare": "đối chiếu có/không, đúng/sai",
    "list": "2–3 ý cần nhớ",
    "quiz": "câu hỏi cho người xem",
    "cta": "kêu gọi bình luận / theo dõi",
    "hero": "một ý lớn cần nhấn mạnh",
    "quote": "trích một câu nói của một người / tổ chức",
    "entities": "điểm danh 2–6 tên (công ty, sản phẩm, nhân vật)",
    "code": "đoạn lệnh / mã ngắn 2–6 dòng",
    "change": "trước → sau của một thay đổi",
}
KIND_LAYOUTS: dict[str, tuple[str, ...]] = {
    "analogy": ("hookAnalogy", "heroCard"),
    "define": ("definitionCard", "heroCard"),
    "flow": ("flowDiagram",),
    "demo": ("promptWorld", "heroCard"),
    "stat": ("statHero", "countGrid", "capabilityMeter"),
    "timeline": ("timeline",),
    "compare": ("comparisonSplit",),
    "list": ("bulletIcons",),
    "quiz": ("quizCards",),
    "cta": ("ctaCard",),
    "hero": ("heroCard", "definitionCard"),
    "quote": ("quoteCard",),
    "entities": ("entityGrid",),
    "code": ("codeSnippet",),
    "change": ("beforeAfter",),
}


class ChapterOutline(CamelModel):
    """Structural schema only; display limits are applied by the planner's normalizer."""

    label: bounded(40, 2)
    narration: bounded(900, 40)
    visual_idea: bounded(400, 3)
    source: bounded(200) | None = None
    # Ids of the research facts (F1…) and numbers (N1…) this chapter relies on. ``source`` is derived
    # from them, and every figure in the narration must come from the research.
    facts: list[bounded(8, 1)] = Field(default_factory=list, max_length=4)
    visual_kind: VisualKind | None = None
    # Key of the format's beat this chapter plays (or a short key of the planner's own beat).
    beat: bounded(24, 1) | None = None


class PlatformCaption(CamelModel):
    platform: Platform
    caption: bounded(1000, 10)
    hashtags: list[bounded(40, 2)] = Field(min_length=1, max_length=10)


class PlanVariant(CamelModel):
    angle: bounded(160, 4)
    title: bounded(160, 3)
    hook: bounded(180, 3)
    # One caption per platform (TikTok / Reels / Shorts). Written AFTER the editor picks a plan (by the
    # producer), so a fresh plan carries none; plans saved earlier hold up to three.
    captions: list[PlatformCaption] = Field(default_factory=list, max_length=3)
    why_it_works: bounded(600, 10)
    est_duration_sec: int = Field(ge=1, le=600)
    outline: list[ChapterOutline] = Field(min_length=4, max_length=12)
    # Publishers of every fact the plan cites (derived by code): the video-wide credit line.
    sources: list[bounded(64, 1)] = Field(default_factory=list, max_length=8)
    # Key of the format's story shape this plan follows (the three plans of a request differ in it).
    shape: bounded(24, 1) | None = None


class PlanBundle(CamelModel):
    variants: list[PlanVariant] = Field(min_length=1, max_length=3)


# --------------------------------------------------------------------------- scenes


class HookAnalogy(CamelModel):
    layout: Literal["hookAnalogy"]
    badge: bounded(24, 1) | None = None
    payoff: bounded(24, 1)
    illustration: IllustrationName
    side_note: bounded(46, 1) | None = None
    supporting_text: bounded(60, 1) | None = None


class DefinitionCard(CamelModel):
    layout: Literal["definitionCard"]
    icon: IllustrationName
    term: bounded(30, 1)
    subtitle: bounded(76, 1)
    chips: list[bounded(18, 1)] | None = Field(default=None, max_length=3)


class FlowDiagram(CamelModel):
    layout: Literal["flowDiagram"]
    badge: bounded(24, 1) | None = None
    left_label: bounded(26, 1)
    right_label: bounded(26, 1)
    left_illustration: IllustrationName
    right_illustration: IllustrationName
    arrow_label: bounded(18, 1) | None = None


class PromptWorld(CamelModel):
    layout: Literal["promptWorld"]
    badge: bounded(24, 1) | None = None
    prompt: bounded(64, 1)
    illustration: IllustrationName
    note: bounded(48, 1) | None = None


class StatHero(CamelModel):
    layout: Literal["statHero"]
    value: bounded(10, 1)
    unit: bounded(20, 1)
    label: bounded(64, 1)
    note: bounded(64, 1) | None = None


class CountGrid(CamelModel):
    layout: Literal["countGrid"]
    value: bounded(10, 1)
    label: bounded(52, 1)
    total: int = Field(ge=20, le=200)
    filled: int = Field(ge=1, le=200)


class CapabilityMeter(CamelModel):
    layout: Literal["capabilityMeter"]
    value: bounded(10, 1)
    unit: bounded(18, 1)
    label: bounded(52, 1)
    percent: float = Field(ge=0, le=100)
    note: bounded(64, 1) | None = None


class TimelineItem(CamelModel):
    year: bounded(10, 1)
    label: bounded(44, 1)


class Timeline(CamelModel):
    layout: Literal["timeline"]
    items: list[TimelineItem] = Field(min_length=2, max_length=4)


class ComparisonSplit(CamelModel):
    layout: Literal["comparisonSplit"]
    left_title: bounded(26, 1)
    right_title: bounded(26, 1)
    left_items: list[bounded(34, 2)] = Field(min_length=1, max_length=2)
    right_items: list[bounded(34, 2)] = Field(min_length=1, max_length=2)
    left_tone: Literal["good", "bad"]


class QuizOption(CamelModel):
    label: bounded(18, 1)
    illustration: IllustrationName
    highlight: bool


class QuizCards(CamelModel):
    layout: Literal["quizCards"]
    question: bounded(54, 1)
    options: list[QuizOption] = Field(min_length=2, max_length=3)


class CtaCard(CamelModel):
    layout: Literal["ctaCard"]
    title: bounded(30, 1)
    action: bounded(30, 1)
    subtitle: bounded(48, 1)
    illustration: IllustrationName


class BulletItem(CamelModel):
    icon: IllustrationName
    title: bounded(28, 1)
    text: bounded(44, 1) | None = None


class BulletIcons(CamelModel):
    layout: Literal["bulletIcons"]
    title: bounded(44, 1) | None = None
    items: list[BulletItem] = Field(min_length=2, max_length=3)


class HeroCard(CamelModel):
    layout: Literal["heroCard"]
    badge: bounded(24, 1) | None = None
    title: bounded(44, 1)
    subtitle: bounded(78, 1)
    illustration: IllustrationName
    footnote: bounded(50, 1) | None = None


class QuoteCard(CamelModel):
    layout: Literal["quoteCard"]
    quote: bounded(120, 1)
    author: bounded(40, 1)
    role: bounded(40, 1) | None = None


class EntityItem(CamelModel):
    name: bounded(16, 1)
    note: bounded(24, 1) | None = None
    icon: IllustrationName | None = None


class EntityGrid(CamelModel):
    layout: Literal["entityGrid"]
    title: bounded(44, 1) | None = None
    items: list[EntityItem] = Field(min_length=2, max_length=6)


class CodeSnippet(CamelModel):
    layout: Literal["codeSnippet"]
    title: bounded(36, 1) | None = None
    lines: list[bounded(44, 1)] = Field(min_length=2, max_length=6)
    caption: bounded(60, 1) | None = None


class BeforeAfter(CamelModel):
    layout: Literal["beforeAfter"]
    before_label: bounded(22, 1)
    after_label: bounded(22, 1)
    before_text: bounded(56, 1)
    after_text: bounded(56, 1)
    arrow_label: bounded(18, 1) | None = None


Scene = Annotated[
    HookAnalogy | DefinitionCard | FlowDiagram | PromptWorld | StatHero | CountGrid
    | CapabilityMeter | Timeline | ComparisonSplit | QuizCards | CtaCard | BulletIcons | HeroCard
    | QuoteCard | EntityGrid | CodeSnippet | BeforeAfter,
    Field(discriminator="layout"),
]  # fmt: skip
SceneLayoutName = Literal[
    "hookAnalogy", "definitionCard", "flowDiagram", "promptWorld", "statHero", "countGrid",
    "capabilityMeter", "timeline", "comparisonSplit", "quizCards", "ctaCard", "bulletIcons",
    "heroCard", "quoteCard", "entityGrid", "codeSnippet", "beforeAfter",
]  # fmt: skip
SCENE_LAYOUTS: tuple[str, ...] = get_args(SceneLayoutName)

# --------------------------------------------------------------------------- video spec

Highlights = Annotated[list[bounded(60, 2)], Field(min_length=1, max_length=3)]


class ChapterSpec(CamelModel):
    label: bounded(40, 2)
    narration: bounded(900, 40)
    caption: bounded(900, 10)
    highlights: Highlights
    source: bounded(120) | None = None
    scene: Scene


class AudioPlan(CamelModel):
    """The director's choices for the sound bed; whatever it leaves empty follows the format's rules."""

    bgm_mood: bounded(24, 2) | None = None  # must be one of the format's allowed moods
    sfx_chapters: list[int] | None = Field(default=None, max_length=12)  # a cue on the way INTO these chapters


class VideoSpec(CamelModel):
    title: bounded(120, 3)
    chapters: list[ChapterSpec] = Field(min_length=4, max_length=12)
    audio: AudioPlan | None = None


class SceneChoice(CamelModel):
    highlights: Highlights
    source: bounded(120) | None = None
    scene: Scene

    @field_validator("highlights", mode="before")
    @classmethod
    def _keep_first_three(cls, value):
        """Models often return a 4th highlight: dropping the extras is safe, retrying is not cheap."""
        return value[:3] if isinstance(value, list) else value


class Agent02Output(CamelModel):
    """What the spec-writing LLM returns: one visual choice per chapter."""

    chapters: list[SceneChoice] = Field(min_length=4, max_length=12)


# --------------------------------------------------------------------------- render props


class WordTiming(CamelModel):
    text: str
    start: float  # seconds, relative to chapter audio start
    end: float
    char_start: int  # index of the first character inside the caption
    highlight: bool


class RenderSegment(CamelModel):
    """One spoken sentence: it has its own audio clip, so pauses are exact and subtitles flip per sentence."""

    text: str  # what is shown on screen
    audio_src: str
    start_sec: float  # seconds after the chapter's audio start
    duration_sec: float
    char_start: int  # index of this sentence inside the chapter caption


class RenderSfx(CamelModel):
    src: str
    start_frame: int
    volume: float = Field(default=0.5, ge=0, le=1)


class RenderChapter(CamelModel):
    label: str
    narration: str
    caption: str
    highlights: list[str]
    source: str | None = None
    scene: Scene
    audio_src: str
    audio_duration_sec: float
    start_frame: int
    duration_in_frames: int
    lead_frames: int
    words: list[WordTiming]
    # Per-sentence audio; empty for older renders, which play ``audio_src`` as one clip.
    segments: list[RenderSegment] = Field(default_factory=list)


class RenderBrand(CamelModel):
    wordmark: str
    source_prefix: str


class RenderFormat(CamelModel):
    palette: dict[str, str]
    brand: RenderBrand


class ExplainerProps(CamelModel):
    title: str
    brand: str
    chapters: list[RenderChapter]
    bgm_src: str | None = None
    bgm_volume: float = 0.09
    bgm_duck: float = Field(default=1.0, ge=0.1, le=1.0)  # share of bgm volume kept while someone speaks
    bgm_fade_sec: float = Field(default=1.0, ge=0, le=3)
    measure: bool = False  # renderer-internal: report text that overflows its box
    sfx: list[RenderSfx] = Field(default_factory=list)
    media_base: str = ""  # absolute base URL serving audio + fonts
    format: RenderFormat | None = None

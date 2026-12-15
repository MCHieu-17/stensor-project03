"""Plan, scene and render-time models (ported from ``the old TypeScript code (tag legacy-nextjs-monolith)``)."""

from __future__ import annotations

from typing import Annotated, Literal, get_args

from pydantic import Field, field_validator, model_validator

from ..base import CamelModel, bounded
from .motion import CameraName, EmphasisName, EnterName, LoopName, SceneCue, TransitionName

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
    "quote", "entities", "code", "change", "chart", "steps", "chat",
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
    "chart": "so sánh 2–6 số đo bằng cột",
    "steps": "quy trình 3–5 bước nối nhau",
    "chat": "một đoạn hỏi–đáp giữa người và AI",
}
KIND_LAYOUTS: dict[str, tuple[str, ...]] = {
    "analogy": ("hookAnalogy", "heroCard"),
    "define": ("definitionCard", "heroCard"),
    "flow": ("flowDiagram", "processFlow"),
    "demo": ("promptWorld", "chatBubbles", "heroCard"),
    "stat": ("statHero", "countGrid", "capabilityMeter", "barChart"),
    "timeline": ("timeline",),
    "compare": ("comparisonSplit",),
    "list": ("bulletIcons", "checklist"),
    "quiz": ("quizCards",),
    "cta": ("ctaCard",),
    "hero": ("heroCard", "kineticText", "definitionCard"),
    "quote": ("quoteCard",),
    "entities": ("entityGrid",),
    "code": ("codeSnippet",),
    "change": ("beforeAfter",),
    "chart": ("barChart",),
    "steps": ("processFlow",),
    "chat": ("chatBubbles",),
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


class KineticText(CamelModel):
    """1–4 big words or short phrases that land one after another, in step with the voice."""

    layout: Literal["kineticText"]
    lines: list[bounded(26, 1)] = Field(min_length=1, max_length=4)
    accent: int | None = Field(default=None, ge=0, le=3)  # index of the line drawn in the accent colour
    enter: EnterName | None = None  # how each line lands; the shot's default when empty
    note: bounded(60, 1) | None = None


class Bar(CamelModel):
    label: bounded(18, 1)
    value: float = Field(ge=0)
    display: bounded(12, 1) | None = None  # what is printed on the bar (defaults to the value)


class BarChart(CamelModel):
    layout: Literal["barChart"]
    title: bounded(40, 1) | None = None
    unit: bounded(14, 1) | None = None
    bars: list[Bar] = Field(min_length=2, max_length=6)
    note: bounded(60, 1) | None = None


class CheckItem(CamelModel):
    text: bounded(40, 1)
    done: bool = True


class Checklist(CamelModel):
    layout: Literal["checklist"]
    title: bounded(36, 1) | None = None
    items: list[CheckItem] = Field(min_length=2, max_length=5)


class ChatMessage(CamelModel):
    who: Literal["user", "ai"]
    text: bounded(72, 1)


class ChatBubbles(CamelModel):
    layout: Literal["chatBubbles"]
    messages: list[ChatMessage] = Field(min_length=2, max_length=5)


class ProcessStep(CamelModel):
    label: bounded(18, 1)
    icon: IllustrationName | None = None


class ProcessFlow(CamelModel):
    layout: Literal["processFlow"]
    title: bounded(36, 1) | None = None
    steps: list[ProcessStep] = Field(min_length=3, max_length=5)


CANVAS_COLS = 12  # the free canvas is a CANVAS_COLS × CANVAS_ROWS grid over the content area
CANVAS_ROWS = 12
CanvasKind = Literal["text", "number", "icon", "shape", "arrow", "line"]
CanvasTone = Literal["navy", "coral", "sky", "paper", "yellow", "teal", "red"]


class CanvasElement(CamelModel):
    kind: CanvasKind
    x: int = Field(ge=0, le=CANVAS_COLS - 1)
    y: int = Field(ge=0, le=CANVAS_ROWS - 1)
    w: int = Field(ge=1, le=CANVAS_COLS)
    h: int = Field(ge=1, le=CANVAS_ROWS)
    text: bounded(40, 1) | None = None  # text content, or the digits of a ``number``
    unit: bounded(14, 1) | None = None  # printed after a ``number``
    icon: IllustrationName | None = None
    shape: Literal["rect", "circle", "pill"] | None = None
    direction: Literal["right", "left", "up", "down"] | None = None  # arrow / line
    tone: CanvasTone = "navy"
    enter: EnterName | None = None
    at_phrase: bounded(60, 2) | None = None  # appears when this phrase of the caption is spoken
    emphasis: EmphasisName | None = None  # played when it appears
    loop: LoopName | None = None  # keeps moving afterwards


class Canvas(CamelModel):
    """Free layout: the director places up to 8 elements on a 12×12 grid, each with its own timing."""

    layout: Literal["canvas"]
    elements: list[CanvasElement] = Field(min_length=1, max_length=8)


Scene = Annotated[
    HookAnalogy | DefinitionCard | FlowDiagram | PromptWorld | StatHero | CountGrid
    | CapabilityMeter | Timeline | ComparisonSplit | QuizCards | CtaCard | BulletIcons | HeroCard
    | QuoteCard | EntityGrid | CodeSnippet | BeforeAfter | KineticText | BarChart | Checklist
    | ChatBubbles | ProcessFlow | Canvas,
    Field(discriminator="layout"),
]  # fmt: skip
SceneLayoutName = Literal[
    "hookAnalogy", "definitionCard", "flowDiagram", "promptWorld", "statHero", "countGrid",
    "capabilityMeter", "timeline", "comparisonSplit", "quizCards", "ctaCard", "bulletIcons",
    "heroCard", "quoteCard", "entityGrid", "codeSnippet", "beforeAfter", "kineticText", "barChart",
    "checklist", "chatBubbles", "processFlow", "canvas",
]  # fmt: skip
SCENE_LAYOUTS: tuple[str, ...] = get_args(SceneLayoutName)

# --------------------------------------------------------------------------- video spec

Highlights = Annotated[list[bounded(60, 2)], Field(min_length=1, max_length=3)]


class Cue(CamelModel):
    """A beat of emphasis on the whole shot, fired when ``phrase`` is spoken."""

    phrase: bounded(60, 2)  # a piece of the chapter's caption
    effect: SceneCue


class ShotMotion(CamelModel):
    """How one shot is staged. Every field is optional: what is empty follows the format's motion rules."""

    enter: EnterName | None = None  # how the scene arrives
    camera: CameraName | None = None  # slow move across the shot
    transition: TransitionName | None = None  # how this shot replaces the previous one
    cues: list[Cue] = Field(default_factory=list, max_length=4)


class Shot(ShotMotion):
    """A later picture inside a chapter. It replaces the previous one when sentence ``from_sentence`` begins
    (1 = the chapter's second sentence; the first shot starts at 0) or when ``from_phrase`` is spoken —
    exactly one of the two, so a long sentence can still change picture half-way."""

    from_sentence: int | None = Field(default=None, ge=1, le=40)
    from_phrase: bounded(60, 2) | None = None  # a piece of the caption
    scene: Scene

    @model_validator(mode="after")
    def _one_start(self):
        if (self.from_sentence is None) == (self.from_phrase is None):
            raise ValueError("a shot starts at fromSentence or at fromPhrase: give exactly one")
        return self


class ChapterSpec(CamelModel):
    label: bounded(40, 2)
    narration: bounded(900, 40)
    caption: bounded(900, 10)
    highlights: Highlights
    source: bounded(120) | None = None
    scene: Scene  # the opening shot
    motion: ShotMotion | None = None  # staging of the opening shot
    shots: list[Shot] = Field(default_factory=list, max_length=5)  # shots after the opening one, in order

    @model_validator(mode="after")
    def _shots_in_order(self):
        starts = [s.from_sentence for s in self.shots if s.from_sentence is not None]
        if starts != sorted(set(starts)):
            raise ValueError("shots that start at a sentence must start at strictly increasing sentences")
        return self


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


class RenderCue(CamelModel):
    frame: int  # chapter-relative
    effect: SceneCue


class RenderShot(CamelModel):
    """A shot with its start resolved to a frame (chapter-relative) and its cues resolved to spoken moments."""

    start_frame: int
    scene: Scene
    enter: EnterName | None = None
    camera: CameraName | None = None
    transition: TransitionName | None = None
    cues: list[RenderCue] = Field(default_factory=list)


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
    # Shots in order; empty for older renders, which show ``scene`` for the whole chapter.
    shots: list[RenderShot] = Field(default_factory=list)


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

"""The motion vocabulary: every named effect the renderer can play, with a one-line description.

This is the single source for (1) the spec models (a name outside these lists is rejected), (2) the
format's ``motion`` rules (which names a video may use), (3) the prompts and tool docs of the agents,
and (4) the sample analysis (the vision pass names what it sees in THESE words). The renderer implements
every name (a test fails when one is missing), so adding an effect = one line here + one function there.
"""

from __future__ import annotations

from typing import Literal, get_args

EnterName = Literal[
    "fade", "pop", "slideUp", "slideDown", "slideLeft", "slideRight", "scale", "wipe", "blur",
    "typewriter", "countUp", "draw",
]  # fmt: skip
ENTER_HELP: dict[str, str] = {
    "fade": "hiện dần",
    "pop": "bật to từ nhỏ, hơi nảy",
    "slideUp": "trượt từ dưới lên",
    "slideDown": "trượt từ trên xuống",
    "slideLeft": "trượt vào từ bên phải",
    "slideRight": "trượt vào từ bên trái",
    "scale": "phóng nhẹ từ 85% lên 100%",
    "wipe": "quét mở từ trái sang phải",
    "blur": "từ mờ sang nét",
    "typewriter": "gõ từng chữ (chỉ cho chữ)",
    "countUp": "số đếm lên tới giá trị (chỉ cho số)",
    "draw": "vẽ nét viền hoặc đường (hình khối, mũi tên, đường)",
}

EmphasisName = Literal["pulse", "shake", "glow", "underline", "circle", "punch", "flash"]
EMPHASIS_HELP: dict[str, str] = {
    "pulse": "phập phồng to nhỏ hai nhịp",
    "shake": "rung ngang nhanh",
    "glow": "sáng viền rồi tắt",
    "underline": "gạch chân chạy ngang",
    "circle": "khoanh tròn vẽ nét",
    "punch": "zoom cú đấm vào rồi trả lại",
    "flash": "nháy sáng nhẹ cả cảnh",
}

CameraName = Literal["none", "push", "pull", "panLeft", "panRight", "drift"]
CAMERA_HELP: dict[str, str] = {
    "none": "đứng yên",
    "push": "zoom vào chậm",
    "pull": "zoom ra chậm",
    "panLeft": "trôi chậm sang trái",
    "panRight": "trôi chậm sang phải",
    "drift": "trôi nhẹ nhiều hướng",
}

TransitionName = Literal["cut", "fade", "slide", "wipe", "flip", "clock", "zoom"]
TRANSITION_HELP: dict[str, str] = {
    "cut": "cắt thẳng",
    "fade": "mờ dần sang cảnh mới",
    "slide": "cảnh mới trượt vào từ phải",
    "wipe": "quét sang cảnh mới",
    "flip": "lật như thẻ bài",
    "clock": "quét tròn như kim đồng hồ",
    "zoom": "phóng từ nhỏ ra toàn khung",
}

LoopName = Literal["float", "spin", "pulse", "wiggle", "blink"]
LOOP_HELP: dict[str, str] = {
    "float": "lơ lửng lên xuống",
    "spin": "xoay tròn chậm",
    "pulse": "phập phồng đều",
    "wiggle": "lắc nhẹ",
    "blink": "nháy sáng đều",
}

ENTER_NAMES: tuple[str, ...] = get_args(EnterName)
EMPHASIS_NAMES: tuple[str, ...] = get_args(EmphasisName)
CAMERA_NAMES: tuple[str, ...] = get_args(CameraName)
TRANSITION_NAMES: tuple[str, ...] = get_args(TransitionName)
LOOP_NAMES: tuple[str, ...] = get_args(LoopName)

# Emphasis that hits a whole shot at a spoken phrase (underline/circle need a target, so they belong to
# canvas elements and kinetic text instead).
SceneCue = Literal["pulse", "shake", "glow", "punch", "flash"]
SCENE_CUES: tuple[str, ...] = get_args(SceneCue)

# Enter effects that work on a whole scene; the rest reveal one element (text, a number, a stroke).
ELEMENT_ENTERS: tuple[str, ...] = ("typewriter", "countUp", "draw")
SCENE_ENTERS: tuple[str, ...] = tuple(n for n in get_args(EnterName) if n not in ELEMENT_ENTERS)

# what the vision pass and the editor may call each family, in the order they are shown to a model
FAMILIES: dict[str, tuple[str, dict[str, str]]] = {
    "enter": ("hiệu ứng XUẤT HIỆN của một phần tử", ENTER_HELP),
    "emphasis": ("hiệu ứng NHẤN MẠNH khi nói tới", EMPHASIS_HELP),
    "camera": ("chuyển động CAMERA trong một cảnh", CAMERA_HELP),
    "transition": ("CHUYỂN CẢNH giữa hai cảnh", TRANSITION_HELP),
    "loop": ("chuyển động LẶP của một phần tử", LOOP_HELP),
}


def vocabulary_text(families: tuple[str, ...] = tuple(FAMILIES)) -> str:
    """The whole vocabulary as prompt text (generated, never typed by hand)."""
    lines = []
    for key in families:
        title, names = FAMILIES[key]
        lines.append(f"{key} — {title}: " + "; ".join(f"{n} = {d}" for n, d in names.items()))
    return "\n".join(lines)


def effect_ids() -> tuple[str, ...]:
    """Every effect as ``family:name`` — the form the vision pass reports what it saw in."""
    return tuple(f"{family}:{name}" for family, (_, names) in FAMILIES.items() for name in names)


# Timing the renderer uses to stage motion and the director's static-time check reads to predict it.
# One source: written to ``generated/motion.json`` for the renderer, so the two never drift apart.
TIMING: dict[str, int] = {
    "transitionFrames": 10,  # a shot stays under the next one this long while it transitions in
    "enterFrames": 14,  # how long an element takes to settle after it appears
    "beatMinFrames": 9,  # items of a layout land at least this far apart ...
    "beatMaxFrames": 26,  # ... and at most this far
}
FPS = 30

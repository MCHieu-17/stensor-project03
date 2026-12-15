"""What the picture does over time, predicted from the spec (no render needed) and checked against the format's
motion rules. The same numbers feed the director's ``timeline`` tool, its ``check`` and the fallback."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from stensor_contracts.marketing import SceneAudio
from stensor_contracts.marketing.format import FormatProfile, MotionRules
from stensor_contracts.marketing.motion import FPS, TIMING
from stensor_contracts.marketing.video import (
    CANVAS_COLS,
    CANVAS_ROWS,
    Canvas,
    ChapterSpec,
    Scene,
    Shot,
    ShotMotion,
)

from ..voice.script import ChapterScript

SETTLE_SEC = 0.8  # something that just started to move still counts as moving for this long
MIN_SHOT_SEC = 1.5
SHOT_SLACK = 1.5  # a chapter may last this many ``shot_every_sec`` per shot before it needs another one
# fields that hold a name, a colour or a layout key rather than words the viewer reads
NOT_WORDS = {"layout", "illustration", "icon", "leftIllustration", "rightIllustration", "tone", "direction",
              "shape", "kind", "who", "enter", "emphasis", "loop", "leftTone", "highlight", "accent", "done"}  # fmt: skip


@dataclass(frozen=True)
class SentenceTime:
    start: float  # seconds after the chapter's audio start
    duration: float
    text: str
    char_start: int


def sentence_times(script: ChapterScript, clips: list[SceneAudio] | None, words_per_second: float) -> list[SentenceTime]:
    """When each sentence is spoken: from the real clips when they exist, else estimated from the word count."""
    ordered = sorted(clips or [], key=lambda c: c.sentence or 0)
    out: list[SentenceTime] = []
    t = 0.0
    for i, sentence in enumerate(script.sentences):
        real = ordered[i].duration_sec if i < len(ordered) else None
        duration = max(0.3, real if real is not None else len(sentence.display.split()) / words_per_second)
        out.append(SentenceTime(t, duration, sentence.display, sentence.char_start))
        t += duration + sentence.pause_after_sec
    return out


def phrase_sec(caption: str, sentences: list[SentenceTime], phrase: str) -> float | None:
    """When ``phrase`` starts to be spoken (linear inside its sentence); None when the caption lacks it."""
    at = caption.lower().find(phrase.lower().strip()) if phrase.strip() else -1
    if at < 0 or not sentences:
        return None
    sentence = next((s for s in reversed(sentences) if s.char_start <= at), sentences[0])
    share = (at - sentence.char_start) / max(1, len(sentence.text))
    return sentence.start + max(0.0, min(1.0, share)) * sentence.duration


def scene_words(scene: Scene) -> int:
    """Words the viewer has to read in a scene (subtitles excluded)."""

    def walk(node: Any, key: str = "") -> int:
        if isinstance(node, str):
            return 0 if key in NOT_WORDS else len(node.split())
        if isinstance(node, dict):
            return sum(walk(v, k) for k, v in node.items())
        if isinstance(node, list):
            return sum(walk(v, key) for v in node)
        return 0

    return walk(scene.wire())


# ---- the free canvas ------------------------------------------------------------------------------


def canvas_issues(scene: Canvas) -> list[str]:
    """Placement problems of a free canvas, worded as instructions for the model."""
    out: list[str] = []
    boxes = []
    for i, e in enumerate(scene.elements, 1):
        name = f"canvas phần tử {i} ({e.kind})"
        if e.x + e.w > CANVAS_COLS or e.y + e.h > CANVAS_ROWS:
            out.append(f"{name}: x+w={e.x + e.w}, y+h={e.y + e.h} vượt lưới {CANVAS_COLS}×{CANVAS_ROWS}.")
        needs = {"text": e.text, "number": e.text, "icon": e.icon, "shape": e.shape}
        if e.kind in needs and not needs[e.kind]:
            field_name = {"text": "text", "number": "text", "icon": "icon", "shape": "shape"}[e.kind]
            out.append(f"{name}: thiếu {field_name}.")
        if e.kind == "number" and e.text and not any(ch.isdigit() for ch in e.text):
            out.append(f"{name}: number phải chứa chữ số (hiện '{e.text}'); dùng kind text cho chữ.")
        if e.kind in ("arrow", "line") and e.direction is None:
            out.append(f"{name}: thiếu direction.")
        if e.enter in ("typewriter",) and e.kind not in ("text", "number"):
            out.append(f"{name}: typewriter chỉ dùng cho chữ.")
        if e.enter == "countUp" and e.kind != "number":
            out.append(f"{name}: countUp chỉ dùng cho kind number.")
        if e.enter == "draw" and e.kind not in ("shape", "arrow", "line"):
            out.append(f"{name}: draw chỉ dùng cho shape, arrow, line.")
        if e.emphasis in ("underline", "circle") and e.kind not in ("text", "number", "shape"):
            out.append(f"{name}: {e.emphasis} chỉ dùng cho chữ hoặc hình khối.")
        if e.kind not in ("arrow", "line"):
            boxes.append((i, e))
    for a in range(len(boxes)):
        for b in range(a + 1, len(boxes)):
            (i, p), (j, q) = boxes[a], boxes[b]
            if p.x < q.x + q.w and q.x < p.x + p.w and p.y < q.y + q.h and q.y < p.y + p.h:
                out.append(f"canvas: phần tử {i} và {j} chồng lên nhau; dời hoặc thu nhỏ một trong hai.")
    return out


# ---- timeline -----------------------------------------------------------------------------------


@dataclass
class ShotTime:
    index: int
    start: float
    end: float
    scene: Scene
    motion: ShotMotion
    words: int = 0
    events: list[float] = field(default_factory=list)  # seconds (chapter-relative) at which something moves
    loops_from: float | None = None  # a looping element keeps the picture moving from here to the end


def _item_count(scene: Scene) -> int:
    """How many pieces land one after another in a layout that staggers its content."""
    d = scene.wire()
    for key in ("lines", "bars", "items", "messages", "steps", "elements"):
        if isinstance(d.get(key), list):
            return len(d[key])
    return 0


def beat_offsets(count: int, shot_sec: float) -> list[float]:
    """Offsets inside a shot at which the pieces of a staggered layout land (mirrors the renderer's ``beatFrame``)."""
    lead = 6 / FPS
    lo, hi = TIMING["beatMinFrames"] / FPS, TIMING["beatMaxFrames"] / FPS
    gap = min(hi, max(lo, (shot_sec * 0.7 - lead) / max(1, count)))
    return [lead + i * gap for i in range(count)]


def shot_start_sec(chapter: ChapterSpec, shot: Shot, sentences: list[SentenceTime]) -> float | None:
    if shot.from_phrase is not None:
        return phrase_sec(chapter.caption, sentences, shot.from_phrase)
    if shot.from_sentence is not None and shot.from_sentence < len(sentences):
        return sentences[shot.from_sentence].start
    return None


def shot_times(
    chapter: ChapterSpec, sentences: list[SentenceTime], duration: float
) -> list[ShotTime]:
    """The chapter's shots with the moments at which each of them moves."""
    entries: list[tuple[float, Scene, ShotMotion]] = [(0.0, chapter.scene, chapter.motion or ShotMotion())]
    for shot in chapter.shots:
        start = shot_start_sec(chapter, shot, sentences)
        if start is not None and start > entries[-1][0]:
            entries.append((start, shot.scene, shot))
    shots: list[ShotTime] = []
    for i, (start, scene, motion) in enumerate(entries):
        end = entries[i + 1][0] if i + 1 < len(entries) else duration
        t = ShotTime(i + 1, start, end, scene, motion, words=scene_words(scene))
        t.events.append(start)
        if scene.layout == "canvas":
            for k, e in enumerate(scene.elements):
                at = phrase_sec(chapter.caption, sentences, e.at_phrase) if e.at_phrase else None
                when = max(start, at if at is not None else start + (6 + k * 8) / FPS)
                t.events.append(when)
                if e.loop and t.loops_from is None:
                    t.loops_from = when
        else:
            count = _item_count(scene)
            if count:
                t.events += [start + o for o in beat_offsets(count, end - start)]
            else:
                t.events.append(start + 0.4)
            if scene.layout == "processFlow":
                t.loops_from = start + 8 / FPS  # the dot runs along the line
        for cue in motion.cues:
            at = phrase_sec(chapter.caption, sentences, cue.phrase)
            if at is not None and start <= at < end:
                t.events.append(at)
        t.events = sorted(e for e in t.events if e < end + 1e-6)
        shots.append(t)
    return shots


def longest_static(shots: list[ShotTime], duration: float) -> tuple[float, float]:
    """(seconds, start) of the longest stretch in which nothing moves; moving things stay 'moving' for SETTLE_SEC."""
    covered: list[tuple[float, float]] = []
    for s in shots:
        covered += [(e, min(duration, e + SETTLE_SEC)) for e in s.events]
        if s.loops_from is not None:
            covered.append((s.loops_from, s.end))
    covered.sort()
    best, best_at, cursor = 0.0, 0.0, 0.0
    for a, b in covered:
        if a - cursor > best:
            best, best_at = a - cursor, cursor
        cursor = max(cursor, b)
    if duration - cursor > best:
        best, best_at = duration - cursor, cursor
    return round(best, 2), round(best_at, 2)


# ---- the rules ----------------------------------------------------------------------------------


def lint_motion(
    chapter: ChapterSpec,
    index: int,
    rules: MotionRules,
    sentences: list[SentenceTime],
    duration: float,
) -> list[str]:
    """Hard problems of one chapter's staging, as instructions for the model."""
    out: list[str] = []
    head = f"Chương {index}"
    layouts = [chapter.scene.layout, *[s.scene.layout for s in chapter.shots]]
    scenes = [chapter.scene, *[s.scene for s in chapter.shots]]
    motions = [chapter.motion or ShotMotion(), *chapter.shots]

    if "canvas" in layouts and not rules.canvas:
        out.append(f"{head}: luật format không cho dùng layout canvas.")
    if "kineticText" in layouts and not rules.kinetic_text:
        out.append(f"{head}: luật format không cho dùng chữ động (kineticText).")
    for k, (scene, motion) in enumerate(zip(scenes, motions, strict=True), 1):
        tag = f"{head} shot {k}"
        if motion.enter and motion.enter not in rules.enter:
            out.append(f"{tag}: hiệu ứng vào {motion.enter} không được phép (cho phép: {', '.join(rules.enter)}).")
        if motion.camera and motion.camera not in rules.camera:
            out.append(f"{tag}: camera {motion.camera} không được phép (cho phép: {', '.join(rules.camera)}).")
        if motion.transition and motion.transition not in rules.transitions:
            out.append(f"{tag}: chuyển cảnh {motion.transition} không được phép (cho phép: {', '.join(rules.transitions)}).")
        for cue in motion.cues:
            if cue.effect not in rules.emphasis:
                out.append(f"{tag}: nhấn {cue.effect} không được phép (cho phép: {', '.join(rules.emphasis)}).")
            if phrase_sec(chapter.caption, sentences, cue.phrase) is None:
                out.append(f'{tag}: cue "{cue.phrase}" không nằm trong caption (phải giống hệt từng chữ).')
        if scene.layout == "canvas":
            out += [f"{head}: {m}" for m in canvas_issues(scene)]
            for e in scene.elements:
                if e.enter and e.enter not in rules.enter:
                    out.append(f"{tag}: canvas enter {e.enter} không được phép.")
                if e.emphasis and e.emphasis not in rules.emphasis:
                    out.append(f"{tag}: canvas emphasis {e.emphasis} không được phép.")
                if e.at_phrase and phrase_sec(chapter.caption, sentences, e.at_phrase) is None:
                    out.append(f'{tag}: canvas atPhrase "{e.at_phrase}" không nằm trong caption.')
        if scene.layout == "kineticText" and scene.enter and scene.enter not in rules.enter:
            out.append(f"{tag}: kineticText enter {scene.enter} không được phép.")
        words = scene_words(scene)
        if words > rules.on_screen_words_max:
            out.append(f"{tag}: {words} chữ trên màn hình, tối đa {rules.on_screen_words_max}; bỏ bớt hoặc chia thêm shot.")

    last = 0.0
    for k, shot in enumerate(chapter.shots, 2):
        start = shot_start_sec(chapter, shot, sentences)
        if start is None and shot.from_phrase is not None:
            out.append(f'{head} shot {k}: fromPhrase "{shot.from_phrase}" không nằm trong caption (phải giống hệt từng chữ).')
        elif start is None:
            out.append(f"{head} shot {k}: bắt đầu ở câu {shot.from_sentence} nhưng chương chỉ có {len(sentences)} câu (đếm từ 0; shot sau shot đầu bắt đầu từ câu 1).")
        elif start <= last:
            out.append(f"{head} shot {k}: bắt đầu ({start:.1f}s) không sau shot trước; sắp xếp lại theo thứ tự đọc.")
        else:
            last = start
    times = shot_times(chapter, sentences, duration)
    for t in times:
        if t.end - t.start < MIN_SHOT_SEC and len(times) > 1:
            out.append(f"{head} shot {t.index}: chỉ dài {t.end - t.start:.1f} giây, tối thiểu {MIN_SHOT_SEC:g}; gộp với shot kề.")
    need = max(1, math.ceil(duration / (rules.shot_every_sec * SHOT_SLACK)))
    if len(times) < need:
        out.append(f"{head}: dài {duration:.0f} giây mà chỉ có {len(times)} shot; cần ít nhất {need} (đổi hình mỗi ~{rules.shot_every_sec:g} giây). Dùng set_shots.")
    gap, at = longest_static(times, duration)
    if gap > rules.max_static_sec:
        out.append(
            f"{head}: có đoạn đứng yên {gap:g} giây (từ giây {at:g}), tối đa {rules.max_static_sec:g}. "
            "Thêm shot, thêm cue nhấn ở cụm từ nói tới, hoặc dùng layout có phần tử hiện lần lượt."
        )
    return out


def lint_all_motion(
    chapters: list[ChapterSpec],
    profile: FormatProfile,
    timelines: list[tuple[list[SentenceTime], float]],
) -> list[str]:
    out: list[str] = []
    for i, (chapter, (sentences, duration)) in enumerate(zip(chapters, timelines, strict=True), 1):
        out += lint_motion(chapter, i, profile.motion, sentences, duration)
    return out

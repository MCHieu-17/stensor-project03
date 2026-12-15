"""A spec built without any model: used as the director's starting draft and as the safety net.

It only reads the plan (label, narration, visual kind, figures) and the format's layout rules, so a video
is always produced even when the model is down or keeps failing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from pydantic import TypeAdapter
from stensor_contracts.marketing import SceneAudio
from stensor_contracts.marketing.format import FormatProfile, LayoutPolicy, MotionRules
from stensor_contracts.marketing.motion import SCENE_CUES, SCENE_ENTERS
from stensor_contracts.marketing.video import (
    KIND_LAYOUTS,
    ChapterOutline,
    ChapterSpec,
    Cue,
    PlanVariant,
    Shot,
    ShotMotion,
    VideoSpec,
)

from ..spec.motion import (
    MIN_SHOT_SEC,
    NOT_WORDS,
    SentenceTime,
    lint_motion,
    scene_words,
    sentence_times,
)
from ..text import clean_narration
from ..voice.script import ChapterScript, build_chapter_script, split_sentences

_SCENE = TypeAdapter(ChapterSpec.model_fields["scene"].annotation)

# which illustration fits which words (first match wins); everything else gets a neutral one
_ICONS: tuple[tuple[str, str], ...] = (
    ("robot", "robot-arm"), ("xe", "car"), ("game", "gamepad"), ("điện thoại", "phone"),
    ("bảo mật", "lock"), ("dữ liệu", "database"), ("chip", "chip"), ("gpu", "chip"),
    ("mây", "cloud"), ("thời gian", "clock"), ("năm", "clock"), ("tài liệu", "document"),
    ("video", "play"), ("thế giới", "globe"), ("hội thoại", "chat"), ("tăng", "graph"),
)  # fmt: skip
_FIGURE = re.compile(r"\d[\d.,]*\d|\d")
_FALLBACK_ORDER = ("heroCard", "definitionCard", "bulletIcons", "promptWorld")
_ENDING_ONLY = ("ctaCard", "quizCards")  # a call to action in the middle of the video reads as a mistake


def clip(text: str, limit: int) -> str:
    """Cut at a word boundary, never mid-word, without an ellipsis (it would be read aloud as a cut)."""
    text = re.sub(r"\s+", " ", text).strip().rstrip(",;:—-")
    if len(text) <= limit:
        return text.rstrip(".")
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:—-. ")
    return cut or text[:limit]


def icon_for(text: str, default: str = "spark") -> str:
    low = text.lower()
    return next((icon for word, icon in _ICONS if word in low), default)


def figures(text: str) -> list[str]:
    return [m.group(0).strip(".,") for m in _FIGURE.finditer(text)]


_CLAUSE_SPLIT = re.compile(r"\s*[,;:—]\s*|\s+(?:và|nhưng|nên|vì|để)\s+")


def clauses(sentences: list[str]) -> list[str]:
    """Whole sentences first, then the clauses inside them: pieces that still read as a thought."""
    out: list[str] = []
    for s in sentences:
        s = s.strip().rstrip(".!?")
        out.append(s)
        out += [c.strip() for c in _CLAUSE_SPLIT.split(s) if len(c.split()) >= 3]
    return list(dict.fromkeys(out))


def fit(sentences: list[str], limit: int) -> str | None:
    """The longest sentence or clause that fits ``limit`` whole (never a cut-off one), or None."""
    fitting = [c for c in clauses(sentences) if len(c) <= limit]
    return max(fitting, key=len) if fitting else None


def _title_for(chapter: ChapterOutline, text: str, limit: int) -> str:
    """A card title that comes from what is SAID (a key phrase), not from the structural beat name."""
    for phrase in default_highlights(text):
        if 3 <= len(phrase) <= limit:
            return phrase[:1].upper() + phrase[1:]
    return clip(chapter.label, limit)


def build_scene(layout: str, chapter: ChapterOutline, variant: PlanVariant, profile: FormatProfile) -> dict | None:
    """Props for ``layout`` from the chapter's own words; None when the chapter has nothing to put there."""
    sentences = split_sentences(clean_narration(chapter.narration))
    text = " ".join(sentences)
    if not sentences:
        return None
    key = default_highlights(text)[0]
    if layout == "heroCard":
        sub = fit(sentences, 78)
        return {"layout": "heroCard", "title": _title_for(chapter, text, 44), "subtitle": sub or key,
                "illustration": icon_for(text, "cube")}  # fmt: skip
    if layout == "hookAnalogy":
        return {"layout": "hookAnalogy", "payoff": clip(key, 24), "illustration": icon_for(text, "ball-fall"),
                "supportingText": fit(sentences, 60)}  # fmt: skip
    if layout == "definitionCard":
        return {"layout": "definitionCard", "icon": icon_for(text, "globe"), "term": clip(key, 30).upper(),
                "subtitle": fit(sentences, 76) or key}  # fmt: skip
    if layout == "promptWorld":
        return {"layout": "promptWorld", "prompt": clip(key, 64), "illustration": icon_for(text, "globe"),
                "note": fit(sentences, 48)}  # fmt: skip
    if layout == "ctaCard":
        brand = profile.brand
        return {"layout": "ctaCard", "title": clip(brand.cta_title, 30),
                "action": clip(brand.cta_action.replace("{wordmark}", brand.wordmark), 30),
                "subtitle": fit(sentences[-1:], 48) or key, "illustration": "comment"}  # fmt: skip
    if layout == "bulletIcons":
        items = [{"icon": icon_for(c, "spark"), "title": c} for c in clauses(sentences) if 6 <= len(c) <= 28][:3]
        if len(items) >= 2:
            return {"layout": "bulletIcons", "title": clip(chapter.label, 44), "items": items}
    if layout == "statHero":
        for s in sentences:
            nums = [n for n in figures(s) if len(n) <= 10]
            label = fit([s], 64)
            if nums and label:
                return {"layout": "statHero", "value": nums[0], "unit": "con số", "label": label}
    return None


def _viable(layout: str, i: int, n: int, picked: list[str], policy: LayoutPolicy) -> bool:
    if layout not in policy.allowed:
        return False
    if i == 0 and layout not in policy.first:
        return False
    if i == n - 1 and layout not in policy.last:
        return False
    if policy.no_adjacent_repeat and picked and picked[-1] == layout:
        return False
    return picked.count(layout) < policy.max_repeat


def _candidates(chapter: ChapterOutline, i: int, n: int, picked: list[str], policy: LayoutPolicy) -> list[str]:
    wanted = list(KIND_LAYOUTS.get(chapter.visual_kind or "", ()))
    if i == 0:
        wanted += ["hookAnalogy", "heroCard"]
    if i == n - 1:
        wanted += ["ctaCard"]
    pool = [*wanted, *_FALLBACK_ORDER, "statHero", "hookAnalogy"]
    pool = [x for x in dict.fromkeys(pool) if x not in _ENDING_ONLY or i == n - 1]
    # a layout we have not used yet keeps the video varied; the planner's own pick still goes first
    return sorted(pool, key=lambda x: (x not in wanted, x in picked))


_OPTIONAL_TEXT = ("note", "sideNote", "supportingText", "subtitle", "caption", "chips", "arrowLabel", "text")


def fit_words(scene: dict, limit: int) -> dict:
    """Bring a scene under the format's words-on-screen limit: optional text goes first, then the longest
    line is shortened at a word boundary. A card with a lot to say is worse than one with a lot to show."""
    scene = dict(scene)

    def words() -> int:
        return scene_words(_SCENE.validate_python({k: v for k, v in scene.items() if v is not None}))

    for key in _OPTIONAL_TEXT:
        if words() <= limit:
            return scene
        if scene.get(key) is not None:
            candidate = {**scene, key: None}
            try:
                _SCENE.validate_python({k: v for k, v in candidate.items() if v is not None})
            except ValueError:
                continue  # that one is required by this layout
            scene = candidate
    for _ in range(40):
        if words() <= limit:
            break
        texts = {k: v for k, v in scene.items() if isinstance(v, str) and k not in NOT_WORDS and len(v.split()) > 2}
        if not texts:
            break
        longest = max(texts, key=lambda k: len(texts[k]))
        scene[longest] = clip(texts[longest], max(8, len(texts[longest]) - 8))
    return scene


def _part(chapter: ChapterOutline, narration: str) -> ChapterOutline:
    """The chapter as far as one shot is concerned. A shot's words may be shorter than a whole chapter's
    minimum, so this is a working copy for the scene builders, never validated or stored."""
    return chapter.model_copy(update={"narration": narration})


def _timeline(
    chapter: ChapterOutline, profile: FormatProfile, script: ChapterScript | None, clips: list[SceneAudio] | None
) -> tuple[list[SentenceTime], float]:
    """When each sentence is spoken: from the real voice when the director has it, else estimated."""
    script = script or build_chapter_script(clean_narration(chapter.narration), profile)
    times = sentence_times(script, clips, profile.timing.words_per_second)
    end = times[-1].start + times[-1].duration if times else 0.0
    return times, end + profile.timing.tail_sec


@dataclass(frozen=True)
class Cut:
    """A moment at which the picture may change: the start of a sentence, or of a clause inside one."""

    char: int  # where the shot's words start in the caption
    sec: float
    sentence: int | None  # set for a cut at the start of a sentence
    phrase: str | None  # else: the first words spoken after the cut


def moments(caption: str, times: list[SentenceTime], loose: bool = False) -> list[Cut]:
    """Where a picture may change. Sentence starts and clause starts first; ``loose`` adds almost any word
    boundary, for a chapter whose sentences are too long to be cut at the natural places."""
    cuts: list[Cut] = []
    for i, t in enumerate(times):
        cuts.append(Cut(t.char_start, t.start, i, None))
        pattern = r"(?:[,;:—]|\s)\s*" if loose else r"[,;:—]\s+"
        for m in re.finditer(pattern, t.text):
            if not t.text[: m.end()].strip() or m.end() == 0:
                continue
            words = t.text[m.end() :].split()
            if len(words) < 3:
                continue
            phrase = " ".join(words[:4])[:60]
            char = t.char_start + m.end()
            if caption.lower().find(phrase.lower()) != char:  # said earlier too: the timing would land elsewhere
                continue
            cuts.append(Cut(char, t.start + m.end() / max(1, len(t.text)) * t.duration, None, phrase))
    return cuts


def shot_cuts(
    caption: str, times: list[SentenceTime], duration: float, rules: MotionRules, cap: int = 6, extra: int = 0
) -> list[Cut]:
    """Where the chapter changes picture: about once per ``shot_every_sec``, never closer than a shot can be."""
    options = moments(caption, times, loose=extra > 0)
    if not options:
        return []
    chosen = [options[0]]
    want = min(cap, max(1, round(duration / rules.shot_every_sec)) + extra)
    for k in range(1, want):
        target = duration * k / want
        fits = [c for c in options if c.sec >= chosen[-1].sec + MIN_SHOT_SEC and c.sec <= duration - MIN_SHOT_SEC]
        if fits:
            chosen.append(min(fits, key=lambda c: abs(c.sec - target)))
    return chosen


def phrase_at(caption: str, lo: int, hi: int, frac: float, words: int = 3) -> str | None:
    """A few words of ``caption[lo:hi]`` about ``frac`` of the way through it, whose FIRST occurrence in the
    caption is exactly there (so the renderer times it where it really is said)."""
    text = caption[lo:hi]
    spots = [m.start() for m in re.finditer(r"\S+", text)]
    if not spots:
        return None
    want = min(range(len(spots)), key=lambda i: abs(spots[i] / max(1, len(text)) - frac))
    for i in [*range(want, len(spots)), *range(want - 1, -1, -1)]:
        for count in (words, words + 1, words + 2):
            phrase = " ".join(text[spots[i] :].split()[:count])[:60]
            if len(phrase) >= 2 and caption.lower().find(phrase.lower()) == lo + spots[i]:
                return phrase
    return None


def shot_texts(caption: str, cuts: list[Cut]) -> list[str]:
    bounds = [c.char for c in cuts] + [len(caption)]
    return [caption[a:b].strip().rstrip(",;:—- ") for a, b in zip(bounds, bounds[1:], strict=False)]


def _cycle(allowed: list[str], preferred: tuple[str, ...], k: int) -> str | None:
    """The ``k``-th name the format allows, in the format's own order (so a rule change changes the look)."""
    usable = [n for n in allowed if n in preferred]
    return usable[k % len(usable)] if usable else None


def _kinetic(group: list[str], rules: MotionRules, key: str) -> dict | None:
    if not rules.kinetic_text:
        return None
    words = key.split()
    line = clip(key, 26)
    note = fit(group, 60)
    if note and len(note.split()) + len(words) > rules.on_screen_words_max:
        note = None
    return {"layout": "kineticText", "lines": [line], "accent": 0, "note": note if note and note != line else None}


def _later_scene(group: list[str], chapter: ChapterOutline, variant: PlanVariant, profile: FormatProfile, k: int, key: str) -> dict:
    return fit_words(_later_scene_raw(group, chapter, variant, profile, k, key), profile.motion.on_screen_words_max)


def _later_scene_raw(group: list[str], chapter: ChapterOutline, variant: PlanVariant, profile: FormatProfile, k: int, key: str) -> dict:
    """A shot after the first: big moving words for what matters, a check list or a card for the rest."""
    rules = profile.motion
    sub = _part(chapter, " ".join(group))
    if k % 2 == 1 and (scene := _kinetic(group, rules, key)):
        return scene
    for layout in ("checklist", "heroCard"):
        if layout == "checklist":
            items = [{"text": c} for c in clauses(group) if 6 <= len(c) <= 40][:3]
            if len(items) >= 2 and layout in profile.visual.layout_policy.allowed:
                return {"layout": "checklist", "items": items}
        elif scene := build_scene("heroCard", sub, variant, profile):
            return scene
    return _kinetic(group, rules, key) or build_scene("heroCard", sub, variant, profile) or {}


def _cue_phrases(caption: str, lo: int, hi: int, seconds: float, rules: MotionRules) -> list[str]:
    """Phrases that get a beat of emphasis, spread through the shot so that no stretch is longer than the
    format's ``max_static_sec`` can bear. The first one is not at the very start: the shot change is that beat."""
    count = max(1, min(4, int(seconds / (rules.max_static_sec * 0.55))))
    found = [phrase_at(caption, lo, hi, (j + 0.6) / (count + 0.2)) for j in range(count)]
    return list(dict.fromkeys(p for p in found if p))


def _stage(
    chapter: ChapterOutline, variant: PlanVariant, profile: FormatProfile, first: dict, caption: str,
    cuts: list[Cut], index: int, duration: float,
) -> dict:
    """The chapter's shots, camera moves, cues and transitions: everything the format's motion rules allow."""
    rules = profile.motion
    texts = shot_texts(caption, cuts) if cuts else [caption]
    starts = [c.char for c in cuts] if cuts else [0]
    ends = [*starts[1:], len(caption)]
    secs = [c.sec for c in cuts] if cuts else [0.0]
    lengths = [b - a for a, b in zip(secs, [*secs[1:], duration], strict=False)]

    def motion(k: int, transition: bool = False) -> ShotMotion:
        return _motion(rules, index, _cue_phrases(caption, starts[k], ends[k], lengths[k], rules), k, transition)

    shots = []
    for k, (cut, text) in enumerate(zip(cuts[1:], texts[1:], strict=False), 1):
        group = split_sentences(text) or [text]
        key = default_highlights(text)[0]
        scene = _later_scene(group, chapter, variant, profile, k, key)
        where = {"from_sentence": cut.sentence} if cut.sentence is not None else {"from_phrase": cut.phrase}
        shots.append(Shot(**where, scene=_SCENE.validate_python(scene), **motion(k, transition=True).model_dump()))
    return {"scene": first, "motion": motion(0), "shots": shots}


def _motion(rules: MotionRules, index: int, phrases: list[str], k: int, transition: bool = False) -> ShotMotion:
    n = index + k
    effects = [e for e in rules.emphasis if e in SCENE_CUES]
    return ShotMotion(
        enter=_cycle(rules.enter, SCENE_ENTERS, n),
        camera=_cycle([c for c in rules.camera if c != "none"], tuple(rules.camera), n),
        transition=_cycle(rules.transitions, tuple(rules.transitions), n) if transition else None,
        cues=[Cue(phrase=p, effect=effects[(n + j) % len(effects)]) for j, p in enumerate(phrases)][:4] if effects else [],
    )


def fallback_spec(
    variant: PlanVariant,
    profile: FormatProfile,
    script: list[ChapterScript] | None = None,
    audio: list[SceneAudio] | None = None,
) -> VideoSpec:
    policy = profile.visual.layout_policy
    n = len(variant.outline)
    picked: list[str] = []
    scenes: list[dict] = []
    plans = []
    for i, chapter in enumerate(variant.outline):
        clips = [a for a in (audio or []) if a.index == i]
        times, duration = _timeline(chapter, profile, script[i] if script else None, clips)
        caption = clean_narration(chapter.narration)
        cuts = shot_cuts(caption, times, duration, profile.motion)
        plans.append((caption, cuts, times, duration))
        # the opening shot only has the words of its own part to work with
        opening = _part(chapter, shot_texts(caption, cuts)[0] if cuts else chapter.narration)
        scene, layout = None, ""
        for layout in _candidates(chapter, i, n, picked, policy):  # noqa: B007
            if not _viable(layout, i, n, picked, policy):
                continue
            scene = build_scene(layout, opening, variant, profile)
            if scene:
                break
        if scene is None:  # nothing viable under the policy: keep the video rather than fail it
            layout = "heroCard"
            scene = build_scene(layout, opening, variant, profile) or {}
        picked.append(layout)
        scenes.append(fit_words(scene, profile.motion.on_screen_words_max) if scene else scene)
    chapters = []
    for i, (chapter, scene) in enumerate(zip(variant.outline, scenes, strict=True)):
        narration = clean_narration(chapter.narration)
        caption, cuts, times, duration = plans[i]
        first = _SCENE.validate_python(scene)
        staged = _stage(chapter, variant, profile, first, caption, cuts, i, duration)
        for extra in range(1, 4):  # still too still or too slow? cut once more, up to three more times
            probe = ChapterSpec(label=chapter.label, narration=narration, caption=narration,
                                highlights=default_highlights(narration), **staged)  # fmt: skip
            if not lint_motion(probe, i + 1, profile.motion, times, duration):
                break
            more = shot_cuts(caption, times, duration, profile.motion, extra=extra)
            if len(more) <= len(cuts):
                break
            cuts = more
            staged = _stage(chapter, variant, profile, first, caption, cuts, i, duration)
        chapters.append(
            ChapterSpec(
                label=chapter.label,
                narration=narration,
                caption=narration,
                highlights=default_highlights(narration),
                source=chapter.source,
                **staged,
            )
        )
    return VideoSpec(title=variant.title, chapters=chapters)


def default_highlights(narration: str) -> list[str]:
    """One phrase of 2–4 words inside a single sentence: a figure if there is one, else the words around
    the longest (most specific) word. Never an arbitrary slice."""
    sentences = split_sentences(narration)
    for s in sentences:
        m = re.search(r"\S*\d\S*(?:\s+\S+){0,2}", s)
        if m:
            phrase = m.group(0).strip(" ,.;:!?\"'”’)")
            if 2 <= len(phrase) <= 44:
                return [phrase]
    best: tuple[int, str] | None = None
    for s in sentences:
        words = s.rstrip(".!?").split()
        for k, w in enumerate(words):
            core = w.strip(" ,.;:!?\"'”’()")
            if len(core) >= 4 and (best is None or len(core) > best[0]):
                lo, hi = max(0, k - 1), min(len(words), k + 2)
                phrase = " ".join(words[lo:hi]).strip(" ,.;:!?\"'”’)")
                if 2 <= len(phrase) <= 44:
                    best = (len(core), phrase)
    if best:
        return [best[1]]
    words = (sentences[0] if sentences else narration).rstrip(".!?").split()
    return [" ".join(words[:3])[:44].strip(" ,.;:") or narration[:20]]

"""A spec built without any model: used as the director's starting draft and as the safety net.

It only reads the plan (label, narration, visual kind, figures) and the format's layout rules, so a video
is always produced even when the model is down or keeps failing.
"""

from __future__ import annotations

import re

from pydantic import TypeAdapter
from stensor_contracts.marketing.format import FormatProfile, LayoutPolicy
from stensor_contracts.marketing.video import (
    KIND_LAYOUTS,
    ChapterOutline,
    ChapterSpec,
    PlanVariant,
    VideoSpec,
)

from ..text import clean_narration
from ..voice.script import split_sentences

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


def fallback_spec(variant: PlanVariant, profile: FormatProfile) -> VideoSpec:
    policy = profile.visual.layout_policy
    n = len(variant.outline)
    picked: list[str] = []
    scenes: list[dict] = []
    for i, chapter in enumerate(variant.outline):
        scene, layout = None, ""
        for layout in _candidates(chapter, i, n, picked, policy):  # noqa: B007
            if not _viable(layout, i, n, picked, policy):
                continue
            scene = build_scene(layout, chapter, variant, profile)
            if scene:
                break
        if scene is None:  # nothing viable under the policy: keep the video rather than fail it
            layout = "heroCard"
            scene = build_scene(layout, chapter, variant, profile) or {}
        picked.append(layout)
        scenes.append(scene)
    chapters = []
    for chapter, scene in zip(variant.outline, scenes, strict=True):
        narration = clean_narration(chapter.narration)
        chapters.append(
            ChapterSpec(
                label=chapter.label,
                narration=narration,
                caption=narration,
                highlights=default_highlights(narration),
                source=chapter.source,
                scene=_SCENE.validate_python(scene),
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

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
_FALLBACK_ORDER = ("heroCard", "definitionCard", "bulletIcons")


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


def _first(sentences: list[str], limit: int) -> str:
    return clip(sentences[0] if sentences else "", limit)


def build_scene(layout: str, chapter: ChapterOutline, variant: PlanVariant, brand: str) -> dict | None:
    """Props for ``layout`` from the chapter's own words; None when the chapter has nothing to put there."""
    sentences = split_sentences(clean_narration(chapter.narration))
    text = " ".join(sentences)
    label = clip(chapter.label, 30)
    if layout == "heroCard":
        return {"layout": "heroCard", "title": clip(chapter.label.title() if chapter.label.isupper() else chapter.label, 44),
                "subtitle": _first(sentences, 78), "illustration": icon_for(text, "cube")}  # fmt: skip
    if layout == "hookAnalogy":
        return {"layout": "hookAnalogy", "payoff": clip(chapter.label, 24), "illustration": icon_for(text, "ball-fall"),
                "supportingText": _first(sentences, 60)}  # fmt: skip
    if layout == "definitionCard":
        return {"layout": "definitionCard", "icon": icon_for(text, "globe"), "term": label.upper(),
                "subtitle": _first(sentences, 76)}  # fmt: skip
    if layout == "ctaCard":
        return {"layout": "ctaCard", "title": "Bình luận cho mình biết", "action": clip(f"Theo dõi {brand}", 30),
                "subtitle": _first(sentences[-1:], 48), "illustration": "comment"}  # fmt: skip
    if layout == "bulletIcons" and len(sentences) >= 2:
        items = [
            {"icon": icon_for(s, "spark"), "title": clip(s, 28)} for s in sentences[:3]
        ]
        return {"layout": "bulletIcons", "title": clip(chapter.label, 44), "items": items}
    if layout == "statHero":
        for s in sentences:
            nums = [n for n in figures(s) if len(n) <= 10]
            if nums:
                return {"layout": "statHero", "value": nums[0], "unit": "con số", "label": clip(s, 64)}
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
    pool = [*wanted, *_FALLBACK_ORDER, "statHero", "hookAnalogy", "ctaCard"]
    pool = list(dict.fromkeys(pool))
    # a layout we have not used yet keeps the video varied; the planner's own pick still goes first
    return sorted(pool, key=lambda x: (x not in wanted, x in picked))


def fallback_spec(variant: PlanVariant, profile: FormatProfile) -> VideoSpec:
    policy = profile.visual.layout_policy
    brand = profile.brand.wordmark
    n = len(variant.outline)
    picked: list[str] = []
    scenes: list[dict] = []
    for i, chapter in enumerate(variant.outline):
        scene, layout = None, ""
        for layout in _candidates(chapter, i, n, picked, policy):  # noqa: B007
            if not _viable(layout, i, n, picked, policy):
                continue
            scene = build_scene(layout, chapter, variant, brand)
            if scene:
                break
        if scene is None:  # nothing viable under the policy: keep the video rather than fail it
            layout = "heroCard"
            scene = build_scene(layout, chapter, variant, brand) or {}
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
    """One phrase of 2–5 words inside a single sentence: a figure if there is one, else a middle phrase."""
    sentences = split_sentences(narration)
    for s in sentences:
        m = re.search(r"\S*\d\S*(?:\s+\S+){0,2}", s)
        if m:
            phrase = m.group(0).strip(" ,.;:!?\"'”’)")
            if 2 <= len(phrase) <= 44:
                return [phrase]
    for s in sentences:
        words = s.rstrip(".!?").split()
        if len(words) >= 5:
            mid = len(words) // 2
            phrase = " ".join(words[max(0, mid - 1) : mid + 2]).strip(" ,.;:!?\"'”’)")
            if 2 <= len(phrase) <= 44:
                return [phrase]
    words = (sentences[0] if sentences else narration).rstrip(".!?").split()
    return [" ".join(words[:3])[:44].strip(" ,.;:") or narration[:20]]

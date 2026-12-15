"""Spec rules. The narration belongs to the approved plan; the spec writer only picks visuals."""

from __future__ import annotations

import re

from stensor_contracts.marketing.format import LayoutPolicy
from stensor_contracts.marketing.video import ChapterOutline, ChapterSpec, VideoSpec

from ..text import normalize
from ..voice.script import split_sentences

HIGHLIGHTS_MIN, HIGHLIGHTS_MAX, HIGHLIGHT_CHARS_MAX = 1, 3, 44


def lint_layout_policy(layouts: list[str], policy: LayoutPolicy) -> list[str]:
    """The format's visual rhythm. Messages are written as instructions: they go back to the model."""
    errors: list[str] = []
    for i, name in enumerate(layouts, 1):
        if name not in policy.allowed:
            errors.append(f"Chương {i}: layout {name} không nằm trong danh sách cho phép.")
    if layouts and layouts[0] not in policy.first:
        errors.append(
            f"Chương 1 phải dùng một trong: {', '.join(policy.first)} (hiện {layouts[0]})."
        )
    if layouts and layouts[-1] not in policy.last:
        errors.append(
            f"Chương {len(layouts)} (cuối) phải dùng một trong: {', '.join(policy.last)} "
            f"(hiện {layouts[-1]})."
        )
    if policy.no_adjacent_repeat:
        for i, (a, b) in enumerate(zip(layouts, layouts[1:], strict=False), 1):
            if a == b:
                errors.append(f"Chương {i} và {i + 1} cùng dùng {a}; đổi một trong hai.")
    for name in sorted(set(layouts)):
        count = layouts.count(name)
        if count > policy.max_repeat:
            errors.append(f"Layout {name} dùng {count} lần, tối đa {policy.max_repeat}.")
    need = min(policy.min_distinct, len(layouts))  # a short video cannot show more layouts than it has chapters
    if len(set(layouts)) < need:
        errors.append(f"Chỉ có {len(set(layouts))} layout khác nhau, cần ít nhất {need}.")
    return errors


def lint_spec(
    spec: VideoSpec,
    outline: list[ChapterOutline],
    caption_chars_max: int,
    policy: LayoutPolicy | None = None,
) -> list[str]:
    if len(spec.chapters) != len(outline):
        return [f"Spec có {len(spec.chapters)} chương nhưng plan có {len(outline)} chương."]
    errors: list[str] = []
    for i, (chapter, source) in enumerate(zip(spec.chapters, outline, strict=True), 1):
        caption = normalize(chapter.caption)
        if not caption:
            errors.append(f"Chương {i}: caption rỗng.")
        if len(chapter.caption) > caption_chars_max:
            errors.append(f"Chương {i}: caption vượt {caption_chars_max} ký tự.")
        if normalize(chapter.narration) != normalize(source.narration):
            errors.append(f"Chương {i}: narration khác với plan đã duyệt.")
        if not HIGHLIGHTS_MIN <= len(chapter.highlights) <= HIGHLIGHTS_MAX:
            errors.append(f"Chương {i}: cần {HIGHLIGHTS_MIN}–{HIGHLIGHTS_MAX} highlight.")
        for j, h in enumerate(chapter.highlights, 1):
            if len(h) > HIGHLIGHT_CHARS_MAX:
                errors.append(f"Chương {i} highlight {j}: dài quá {HIGHLIGHT_CHARS_MAX} ký tự.")
            if normalize(h) not in caption:
                errors.append(
                    f'Chương {i} highlight "{h}" không phải chuỗi con của caption '
                    "(phải giống hệt từng chữ)."
                )
            elif not any(normalize(h) in normalize(s) for s in split_sentences(chapter.caption)):
                # subtitles flip sentence by sentence: a phrase spanning two sentences is never fully on screen
                errors.append(f'Chương {i} highlight "{h}" nằm ở hai câu; chọn cụm nằm trọn trong MỘT câu.')
    errors += lint_figures(spec.chapters)
    if policy is not None:
        errors += lint_layout_policy([c.scene.layout for c in spec.chapters], policy)
    return errors


_FIGURE = re.compile(r"\d[\d.,]*\d|\d")
FIGURE_FIELDS: dict[str, tuple[str, ...]] = {
    "statHero": ("value",),
    "countGrid": ("value",),
    "capabilityMeter": ("value",),
}


def _digits(text: str) -> set[str]:
    return {re.sub(r"\D", "", m.group(0)) for m in _FIGURE.finditer(text)}


def lint_figures(chapters: list[ChapterSpec], first_number: int = 1) -> list[str]:
    """A number on a card must be one the narration says: the card never invents a figure (in any shot)."""
    errors: list[str] = []
    for i, chapter in enumerate(chapters, first_number):
        said = _digits(chapter.narration)
        for k, shot_scene in enumerate([chapter.scene, *[s.scene for s in chapter.shots]], 1):
            scene = shot_scene.model_dump()
            shown = [str(scene.get(f, "")) for f in FIGURE_FIELDS.get(scene["layout"], ())]
            if scene["layout"] == "timeline":
                shown += [str(item.get("year", "")) for item in scene.get("items", [])]
            if scene["layout"] == "barChart":
                shown += [str(b.get("display") or f"{b.get('value', 0):g}") for b in scene.get("bars", [])]
            where = f"Chương {i}" + (f" shot {k}" if k > 1 else "")
            for text in shown:
                for digits in _digits(text) - said:
                    errors.append(
                        f"{where}: số {digits} trên card không có trong lời thoại chương này "
                        "(card chỉ được dùng số mà lời thoại nói)."
                    )
    return errors

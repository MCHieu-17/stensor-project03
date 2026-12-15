"""Spec rules. The narration belongs to the approved plan; the spec writer only picks visuals."""

from __future__ import annotations

from stensor_contracts.marketing.format import LayoutPolicy
from stensor_contracts.marketing.video import ChapterOutline, VideoSpec

from ..text import normalize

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
    if len(set(layouts)) < policy.min_distinct:
        errors.append(
            f"Chỉ có {len(set(layouts))} layout khác nhau, cần ít nhất {policy.min_distinct}."
        )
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
    if policy is not None:
        errors += lint_layout_policy([c.scene.layout for c in spec.chapters], policy)
    return errors

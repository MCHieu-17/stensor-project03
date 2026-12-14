"""Spec rules. The narration belongs to the approved plan; the spec writer only picks visuals."""

from __future__ import annotations

from stensor_contracts.marketing.video import ChapterOutline, VideoSpec

from ..text import normalize

HIGHLIGHTS_MIN, HIGHLIGHTS_MAX, HIGHLIGHT_CHARS_MAX = 1, 3, 44


def lint_spec(spec: VideoSpec, outline: list[ChapterOutline], caption_chars_max: int) -> list[str]:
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
    return errors

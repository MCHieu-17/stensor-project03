"""Hard plan rules. A plan failing any of them cannot be approved or rendered."""

from __future__ import annotations

import re

from stensor_contracts.marketing.video import PLATFORM_LABEL, PlanVariant

from ..limits import PlanLimits
from ..text import clean_ws, count_words, ends_complete_sentence, has_ellipsis

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def split_sentences(text: str) -> list[str]:
    return [p for p in _SENTENCE_END.split(clean_ws(text)) if p]


def lint_plan(variant: PlanVariant, limits: PlanLimits) -> list[str]:
    errors: list[str] = []
    chapters = variant.outline
    if not limits.chapters_min <= len(chapters) <= limits.chapters_max:
        errors.append(
            f"Số chương phải từ {limits.chapters_min} đến {limits.chapters_max} (hiện {len(chapters)})."
        )

    total = 0
    for i, c in enumerate(chapters):
        n = i + 1
        words = count_words(c.narration)
        total += words
        if words < limits.chapter_words_hard_min:
            errors.append(f"Chương {n}: quá ngắn ({words} từ, tối thiểu {limits.chapter_words_hard_min}).")
        if words > limits.chapter_words_hard_max:
            errors.append(
                f"Chương {n}: quá dài ({words} từ; một chương đọc tối đa ~{limits.chapter_sec_max} giây "
                f"≈ {limits.chapter_words_hard_max} từ). Tách ý sang chương khác."
            )
        longest = max((count_words(x) for x in split_sentences(c.narration)), default=0)
        longest_chars = max((len(x) for x in split_sentences(c.narration)), default=0)
        if longest_chars > limits.sentence_chars_max:
            errors.append(
                f"Chương {n}: có câu {longest_chars} ký tự, mỗi câu tối đa {limits.sentence_chars_max} ký tự; tách thành hai câu."
            )
        if longest > limits.sentence_words_soft_max:
            errors.append(
                f"Chương {n}: có câu {longest} từ, mỗi câu tối đa {limits.sentence_words_max} từ "
                f"(chấp nhận tới {limits.sentence_words_soft_max}); tách thành hai câu."
            )
        if has_ellipsis(c.narration):
            errors.append(f"Chương {n}: không dùng dấu ba chấm trong lời thoại.")
        if not ends_complete_sentence(c.narration):
            errors.append(f"Chương {n}: lời thoại phải kết thúc bằng dấu câu (., ?, !).")
        if len(c.label) > limits.chapter_label_max:
            errors.append(f"Chương {n}: nhãn dài quá {limits.chapter_label_max} ký tự.")

    if not limits.narration_words_total_min <= total <= limits.narration_words_total_max:
        errors.append(
            f"Tổng narration {total} từ, cần "
            f"{limits.narration_words_total_min}–{limits.narration_words_total_max}."
        )

    # Captions are written after the editor picks a plan; when present (older plans) they are checked.
    for c in variant.captions:
        name = PLATFORM_LABEL[c.platform]
        caption_words = count_words(c.caption)
        if caption_words > limits.post_caption_words_max:
            errors.append(
                f"Caption {name} {caption_words} từ, tối đa {limits.post_caption_words_max}."
            )
        if len(c.caption) > limits.post_caption_chars_max:
            errors.append(
                f"Caption {name} {len(c.caption)} ký tự, tối đa {limits.post_caption_chars_max}."
            )
        if len(c.hashtags) < 3:
            errors.append(f"Caption {name} cần ít nhất 3 hashtag.")
    if not variant.why_it_works:
        errors.append("Thiếu lý do vì sao phương án hiệu quả.")
    return errors


def plan_warnings(variant: PlanVariant, limits: PlanLimits) -> list[str]:
    """Targets the plan missed. They never block a plan or trigger a rewrite (rewrites were the main cost)."""
    out: list[str] = []
    last = len(variant.outline) - 1
    for i, c in enumerate(variant.outline):
        words = count_words(c.narration)
        floor = limits.last_chapter_words_min if i == last else limits.narration_words_min
        if words < floor:
            out.append(f"Chương {i + 1}: {words} từ, thấp hơn đích {floor}.")
        elif words > limits.narration_words_soft_max:
            out.append(f"Chương {i + 1}: {words} từ, cao hơn đích {limits.narration_words_max}.")
    return out


def lint_plan_final(variant: PlanVariant, limits: PlanLimits) -> list[str]:
    """Run after the normalizer has recomputed ``est_duration_sec`` from the word budget."""
    errors = lint_plan(variant, limits)
    if not limits.duration_sec_min <= variant.est_duration_sec <= limits.duration_sec_max:
        errors.append(
            f"Thời lượng ước tính phải {limits.duration_sec_min}–{limits.duration_sec_max} giây."
        )
    return errors

"""Hard plan rules. A plan failing any of them cannot be approved or rendered."""

from __future__ import annotations

from stensor_contracts.marketing.video import PLATFORM_LABEL, PLATFORMS, PlanVariant

from ..limits import PlanLimits
from ..text import count_words, ends_complete_sentence, has_ellipsis


def lint_plan(variant: PlanVariant, limits: PlanLimits) -> list[str]:
    errors: list[str] = []
    chapters = variant.outline
    if len(chapters) != limits.chapters:
        errors.append(f"Số chương phải là {limits.chapters} (hiện {len(chapters)}).")

    total = 0
    for i, c in enumerate(chapters):
        n = i + 1
        words = count_words(c.narration)
        total += words
        minimum = limits.last_chapter_words_min if i == len(chapters) - 1 else limits.narration_words_min
        if words < minimum:
            errors.append(f"Chương {n}: quá ngắn ({words} từ, tối thiểu {minimum}).")
        if words > limits.narration_words_soft_max:
            errors.append(
                f"Chương {n}: quá dài ({words} từ, tối đa {limits.narration_words_max}, "
                f"chấp nhận tới {limits.narration_words_soft_max})."
            )
        if len(c.narration) > limits.caption_chars_max:
            errors.append(
                f"Chương {n}: narration {len(c.narration)} ký tự, caption tối đa {limits.caption_chars_max}."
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

    present = {c.platform for c in variant.captions}
    for platform in PLATFORMS:
        if platform not in present:
            errors.append(f"Thiếu caption cho {PLATFORM_LABEL[platform]}.")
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


def lint_plan_final(variant: PlanVariant, limits: PlanLimits) -> list[str]:
    """Run after the normalizer has recomputed ``est_duration_sec`` from the word budget."""
    errors = lint_plan(variant, limits)
    if not limits.duration_sec_min <= variant.est_duration_sec <= limits.duration_sec_max:
        errors.append(
            f"Thời lượng ước tính phải {limits.duration_sec_min}–{limits.duration_sec_max} giây."
        )
    return errors

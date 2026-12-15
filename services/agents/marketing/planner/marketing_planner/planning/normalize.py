"""Deterministic safety net. It never calls the model and never cuts a spoken sentence."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from stensor_contracts.marketing.video import PLATFORM_LABEL, ChapterOutline, PlanVariant

from ..limits import PlanLimits
from ..text import (
    clean_ws,
    count_words,
    ends_complete_sentence,
    has_ellipsis,
    normalize_hashtags,
    truncate_at_word_boundary,
    truncate_for_display,
)

FALLBACK_TAGS = ("stensor", "congnghe", "ai", "giaithich")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?…])\s+")
_TRAILING_JUNK = re.compile(r"[\s,;:.!?…-]+$")


def estimate_duration_sec(total_words: int, limits: PlanLimits) -> int:
    raw = math.floor(total_words / limits.words_per_second + 0.5)  # JS Math.round semantics
    return max(limits.duration_sec_min, min(limits.duration_sec_max, raw))


def ensure_hashtags(tags: list[str]) -> list[str]:
    out = normalize_hashtags(tags)
    for tag in FALLBACK_TAGS:
        if len(out) >= 3:
            break
        if f"#{tag}" not in out:
            out.append(f"#{tag}")
    return out[:6]


def _fits(text: str, min_words: int, limits: PlanLimits) -> bool:
    return (
        min_words <= count_words(text) <= limits.narration_words_soft_max
        and len(text) <= limits.caption_chars_max
    )


def _sentences(text: str) -> list[str]:
    return [p.strip() for p in _SENTENCE_SPLIT.split(clean_ws(text)) if p.strip()]


def _cut_display_to_budget(text: str, max_words: int, max_chars: int, min_words: int) -> str | None:
    words = text.split()
    end = min(len(words), max_words)
    out = " ".join(words[:end])
    while len(out) + 1 > max_chars and end > min_words:
        end -= 1
        out = " ".join(words[:end])
    if end < min_words:
        return None
    if end < len(words):
        clean = _TRAILING_JUNK.sub("", out).rstrip()
        out = f"{clean}…" if len(clean) + 1 <= max_chars else truncate_for_display(clean, max_chars)
    return out


@dataclass
class TrimOutcome:
    chapter: ChapterOutline
    overflow: bool  # complete but still over budget, or incomplete


def trim_chapter(chapter: ChapterOutline, is_last: bool, limits: PlanLimits) -> TrimOutcome | None:
    """Drop trailing sentences until the chapter fits. Never cuts inside a sentence."""
    minimum = limits.last_chapter_words_min if is_last else limits.narration_words_min
    text = clean_ws(chapter.narration)
    complete = not has_ellipsis(text) and ends_complete_sentence(text)

    if _fits(text, minimum, limits) and complete:
        return TrimOutcome(chapter, False)
    if _fits(text, minimum, limits):
        return TrimOutcome(chapter.model_copy(update={"narration": text}), True)

    parts = _sentences(text)
    while (
        not is_last
        and (count_words(text) > limits.narration_words_soft_max or len(text) > limits.caption_chars_max)
        and len(parts) > 1
    ):
        candidate = " ".join(parts[:-1])
        if count_words(candidate) < minimum:
            break
        parts = parts[:-1]
        text = candidate

    still_over = (
        count_words(text) > limits.narration_words_soft_max or len(text) > limits.caption_chars_max
    )
    if still_over and not is_last:
        # Trailing sentences did not help: drop one whole sentence from anywhere. The closing
        # chapter is left to the model because its last sentence is the call to action.
        sentences = _sentences(clean_ws(chapter.narration))
        for j in range(len(sentences) - 1, -1, -1):
            candidate = " ".join(sentences[:j] + sentences[j + 1 :])
            if candidate and _fits(candidate, minimum, limits) and ends_complete_sentence(candidate):
                text, still_over = candidate, False
                break
    if still_over:
        return TrimOutcome(chapter.model_copy(update={"narration": text}), True)
    if count_words(text) < minimum:
        return None
    return TrimOutcome(
        chapter.model_copy(update={"narration": text}),
        has_ellipsis(text) or not ends_complete_sentence(text),
    )


def trim_caption(caption: str, limits: PlanLimits) -> str:
    text = clean_ws(caption)

    def over(value: str) -> bool:
        return (
            count_words(value) > limits.post_caption_words_max
            or len(value) > limits.post_caption_chars_max
        )

    if not over(text):
        return text
    parts, out = _sentences(text), text
    while over(out) and len(parts) > 1:
        parts = parts[:-1]
        out = " ".join(parts)
    if over(out):
        cut = _cut_display_to_budget(
            out, limits.post_caption_words_max, limits.post_caption_chars_max, 10
        )
        if cut:
            out = cut
    return out


def _merge_chapters(a: ChapterOutline, b: ChapterOutline, limits: PlanLimits) -> ChapterOutline | None:
    merged = a.model_copy(
        update={
            "narration": clean_ws(f"{a.narration} {b.narration}"),
            "visual_idea": f"{a.visual_idea}; {b.visual_idea}"[:180],
            "source": a.source or b.source,
        }
    )
    trimmed = trim_chapter(merged, False, limits)
    return trimmed.chapter if trimmed and not trimmed.overflow else None


def fit_total(
    chapters: list[ChapterOutline], limits: PlanLimits
) -> tuple[list[ChapterOutline], list[str]]:
    """Bring the TOTAL under the duration budget by dropping whole sentences from the longest
    chapters. The total is a hard limit (it decides the video length); the per-chapter count is not.
    """
    notes: list[str] = []
    out = list(chapters)
    last = len(out) - 1
    while sum(count_words(c.narration) for c in out) > limits.narration_words_total_max:
        order = sorted(range(last), key=lambda i: -count_words(out[i].narration))
        for i in order:
            sentences = _sentences(out[i].narration)
            found = next(
                (
                    sentences[:j] + sentences[j + 1 :]
                    for j in range(len(sentences) - 1, -1, -1)
                    if len(sentences) > 1
                    and count_words(" ".join(sentences[:j] + sentences[j + 1 :]))
                    >= limits.narration_words_min
                ),
                None,
            )
            if found:
                before = count_words(out[i].narration)
                out[i] = out[i].model_copy(update={"narration": " ".join(found)})
                notes.append(
                    f"Tổng số từ vượt {limits.narration_words_total_max}: bỏ một câu ở chương {i + 1} "
                    f"({before} → {count_words(out[i].narration)} từ)."
                )
                break
        else:
            break  # nothing left to drop deterministically; the model rewrites the longest chapter
    return out, notes


@dataclass
class Normalized:
    variant: PlanVariant
    notes: list[str] = field(default_factory=list)
    overflow_chapters: list[int] = field(default_factory=list)  # 1-based, need a model rewrite


def normalize_plan_variant(
    variant: PlanVariant, limits: PlanLimits, *, trim_captions: bool = True
) -> Normalized:
    notes: list[str] = []
    overflow: list[int] = []

    def shorten(name: str, value: str, max_len: int) -> str:
        out = truncate_for_display(value, max_len)
        if out != value.strip():
            notes.append(f"Rút {name}: {len(value)} → {len(out)} ký tự.")
        return out

    angle = shorten("angle", variant.angle, limits.angle_chars_max)
    title = shorten("title", variant.title, limits.title_chars_max)
    hook = shorten("hook", variant.hook, limits.hook_chars_max)
    why = shorten("whyItWorks", variant.why_it_works, limits.why_it_works_chars_max)

    chapters = [c.model_copy() for c in variant.outline]
    while len(chapters) > limits.chapters:
        best, best_words = -1, float("inf")
        for i in range(len(chapters) - 1):
            words = count_words(chapters[i].narration) + count_words(chapters[i + 1].narration)
            if words < best_words:
                best, best_words = i, words
        if best < 0:
            break
        merged = _merge_chapters(chapters[best], chapters[best + 1], limits)
        if merged is None:
            break
        chapters[best : best + 2] = [merged]
        notes.append(f"Gộp chương {best + 1}–{best + 2} để còn {limits.chapters} chương.")
    if len(chapters) < limits.chapters:
        notes.append(
            f"Chỉ có {len(chapters)} chương (cần {limits.chapters}); không thể tách tất định "
            f"mà vẫn đủ {limits.narration_words_min} từ mỗi chương."
        )

    result: list[ChapterOutline] = []
    for index, chapter in enumerate(chapters):
        n = index + 1
        label = truncate_at_word_boundary(chapter.label, limits.chapter_label_max)
        visual = truncate_for_display(chapter.visual_idea, limits.visual_idea_chars_max)
        # Sources are canonicalised against the fetched bundle later; never cut them here.
        clean = chapter.model_copy(update={"label": label, "visual_idea": visual})

        trimmed = trim_chapter(clean, index == len(chapters) - 1, limits)
        if trimmed is None:
            overflow.append(n)
            notes.append(
                f"Chương {n}: không thể bỏ câu cuối mà vẫn đủ {limits.last_chapter_words_min} từ — cần viết lại."
            )
            result.append(clean)
            continue
        if trimmed.overflow:
            overflow.append(n)
            notes.append(
                f"Chương {n}: vẫn vượt ngân sách ({count_words(trimmed.chapter.narration)} từ / "
                f"{len(trimmed.chapter.narration)} ký tự) — cần viết lại, không cắt câu."
            )
            result.append(trimmed.chapter)
            continue
        if trimmed.chapter.narration != chapter.narration:
            notes.append(
                f"Rút chương {n}: {count_words(chapter.narration)} từ / {len(chapter.narration)} ký tự → "
                f"{count_words(trimmed.chapter.narration)} từ / {len(trimmed.chapter.narration)} ký tự."
            )
        if label != chapter.label:
            notes.append(f"Rút nhãn chương {n}: {len(chapter.label)} → {len(label)} ký tự.")
        result.append(trimmed.chapter)

    captions = []
    for item in variant.captions:
        name = PLATFORM_LABEL[item.platform]
        caption = trim_caption(item.caption, limits) if trim_captions else item.caption.strip()
        if caption != item.caption.strip():
            notes.append(
                f"Rút caption {name} còn {count_words(caption)} từ / {len(caption)} ký tự."
            )
        hashtags = ensure_hashtags(item.hashtags)
        if hashtags != normalize_hashtags(item.hashtags):
            notes.append(f"Chuẩn hoá hashtag {name}: {' '.join(hashtags)}.")
        captions.append(item.model_copy(update={"caption": caption, "hashtags": hashtags}))

    if not overflow:
        result, total_notes = fit_total(result, limits)
        notes += total_notes
    total = sum(count_words(c.narration) for c in result)
    normalized = variant.model_copy(
        update={
            "angle": angle,
            "title": title,
            "hook": hook,
            "why_it_works": why,
            "captions": captions,
            "outline": result,
            "est_duration_sec": estimate_duration_sec(total, limits),
        }
    )
    return Normalized(normalized, notes, overflow)

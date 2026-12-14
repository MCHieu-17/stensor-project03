"""Expand word timings into per-character timings.

The Next.js pipeline (``lib/video/timing.ts``) expects an alignment whose
``characters`` array matches the caption **exactly**, character for character.
These helpers turn a known caption plus per-word timings into that shape, so
the caption highlight and SRT code stay unchanged.
"""

from __future__ import annotations

import re
from typing import Iterable, List, Sequence, Tuple

TOKEN_RE = re.compile(r"\S+")

WordSpan = Tuple[int, int]
WordTime = Tuple[float, float]


def word_spans(text: str) -> List[WordSpan]:
    return [(match.start(), match.end()) for match in TOKEN_RE.finditer(text)]


def tokenize(text: str) -> List[str]:
    return [match.group(0) for match in TOKEN_RE.finditer(text)]


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(value, high))


def proportional_times(text: str, duration: float) -> List[WordTime]:
    """Fallback: spread the duration across words by character length."""
    spans = word_spans(text)
    if not spans:
        return []
    duration = max(0.2, float(duration))
    total = sum(max(1, end - start) for start, end in spans)
    cursor = 0.0
    times: List[WordTime] = []
    for start, end in spans:
        share = max(1, end - start) / total
        times.append((cursor, cursor + duration * share))
        cursor += duration * share
    return times


def _normalize(times: Sequence[WordTime], duration: float) -> List[WordTime]:
    """Make timings monotonic and inside [0, duration]."""
    out: List[WordTime] = []
    cursor = 0.0
    for start, end in times:
        start = _clamp(float(start), 0.0, duration)
        end = _clamp(float(end), 0.0, duration)
        start = max(start, cursor)
        end = max(end, start + 0.01)
        cursor = start
        out.append((start, min(end, duration)))
    return out


def expand_to_chars(
    text: str,
    word_times: Sequence[WordTime],
    duration: float,
) -> Tuple[List[str], List[float], List[float]]:
    """Return ``(characters, starts, ends)`` with one entry per character."""
    spans = word_spans(text)
    if not spans:
        return [], [], []

    duration = max(0.2, float(duration))
    if len(word_times) != len(spans):
        word_times = proportional_times(text, duration)

    times = _normalize(word_times, duration)
    if len(times) != len(spans):
        times = proportional_times(text, duration)

    starts = [0.0] * len(text)
    ends = [0.0] * len(text)

    for (span_start, span_end), (word_start, word_end) in zip(spans, times):
        length = max(1, span_end - span_start)
        for offset, index in enumerate(range(span_start, span_end)):
            starts[index] = word_start + (word_end - word_start) * (offset / length)
            ends[index] = word_start + (word_end - word_start) * ((offset + 1) / length)

    # Gaps between tokens (spaces and punctuation runs).
    for left, right in zip(spans, spans[1:]):
        gap_start, gap_end = left[1], right[0]
        if gap_start >= gap_end:
            continue
        gap_from = ends[gap_start - 1]
        gap_to = max(gap_from, starts[right[0]])
        for index in range(gap_start, gap_end):
            starts[index] = gap_from
            ends[index] = gap_to

    # Leading whitespace.
    if spans[0][0] > 0:
        lead_end = max(0.0, starts[spans[0][0]])
        for index in range(0, spans[0][0]):
            starts[index] = 0.0
            ends[index] = lead_end

    # Trailing whitespace.
    last = spans[-1][1]
    if last < len(text):
        trail_start = ends[last - 1]
        for index in range(last, len(text)):
            starts[index] = trail_start
            ends[index] = max(trail_start, duration)

    characters = list(text)
    assert len(characters) == len(starts) == len(ends)
    return characters, starts, ends


def coverage(starts: Iterable[float]) -> float:
    values = list(starts)
    if not values:
        return 0.0
    return sum(1 for value in values if value >= 0) / len(values)

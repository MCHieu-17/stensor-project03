"""Character alignment → word timings (seconds relative to the chapter audio)."""

from __future__ import annotations

import re

from stensor_contracts.marketing import Alignment
from stensor_contracts.marketing.video import WordTiming


def _highlight_ranges(caption: str, highlights: list[str]) -> list[tuple[int, int]]:
    lower = caption.lower()
    out = []
    for h in highlights:
        needle = h.lower().strip()
        if needle and (start := lower.find(needle)) >= 0:
            out.append((start, start + len(needle)))
    return out


def build_word_timings(
    caption: str, highlights: list[str], alignment: Alignment | None, duration: float
) -> list[WordTiming]:
    """Falls back to a length-proportional estimate when the alignment is missing or stale."""
    tokens = [(m.group(), m.start(), m.end()) for m in re.finditer(r"\S+", caption)]
    if not tokens:
        return []
    usable = (
        alignment is not None
        and len(alignment.characters) == len(caption)
        and len(alignment.starts) == len(caption)
    )
    total = max(1, len(caption))
    ranges = _highlight_ranges(caption, highlights)
    words = []
    for text, a, b in tokens:
        if usable:
            start = alignment.starts[a]
            end = alignment.ends[b - 1] if b - 1 < len(alignment.ends) else start + 0.12
        else:
            start, end = a / total * duration, b / total * duration
        safe_end = max(end, start + 0.08)
        words.append(
            WordTiming(
                text=text,
                start=max(0.0, min(start, duration)),
                end=max(0.0, min(safe_end, duration + 0.2)),
                char_start=a,
                highlight=any(a < hi and b > lo for lo, hi in ranges),
            )
        )
    return words

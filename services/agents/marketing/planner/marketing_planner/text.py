"""Text rules shared by lint, the normalizer and the (producer's) TTS guard."""

from __future__ import annotations

import re

_ELLIPSIS = re.compile(r"(?:\.\s*){3,}|…")
_COMPLETE_END = re.compile(r"""[.!?]["'”’)\]]?$""")
_TRAILING_JUNK = re.compile(r"[\s,;:.!?…-]+$")
_WS = re.compile(r"\s+")


def clean_ws(text: str) -> str:
    return _WS.sub(" ", text).strip()


def count_words(text: str) -> int:
    return len(text.split())


def has_ellipsis(text: str) -> bool:
    return bool(_ELLIPSIS.search(text))


def ends_complete_sentence(text: str) -> bool:
    clean = text.strip()
    return not has_ellipsis(clean) and bool(_COMPLETE_END.search(clean))


def truncate_at_word_boundary(text: str, max_len: int) -> str:
    """Cut a display-only string at a word boundary. Narration must never use this."""
    clean = clean_ws(text)
    if len(clean) <= max_len:
        return clean
    cut = clean[:max_len]
    space = cut.rfind(" ")
    base = _TRAILING_JUNK.sub("", cut[:space] if space > 0 else cut).rstrip()
    return base[:max_len].rstrip()


def truncate_for_display(text: str, max_len: int) -> str:
    """Shorten a display-only field, keeping the ellipsis inside the budget."""
    clean = clean_ws(text)
    if len(clean) <= max_len:
        return clean
    base = truncate_at_word_boundary(clean, max(1, max_len - 1))
    return f"{base}…"[:max_len]


def normalize_hashtags(tags: list[str]) -> list[str]:
    seen: dict[str, None] = {}
    for tag in tags:
        cleaned = re.sub(r"\s+", "", re.sub(r"^#+", "", tag.strip()))
        if cleaned:
            seen[f"#{cleaned}"] = None
    return list(seen)

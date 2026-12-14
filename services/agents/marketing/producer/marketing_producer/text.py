"""Speakability rules (a cut sentence must never reach the TTS)."""

from __future__ import annotations

import re

from stensor_agent_kit import AgentTaskError

_ELLIPSIS = re.compile(r"(?:\.\s*){3,}|…")
_COMPLETE_END = re.compile(r"""[.!?]["'”’)\]]?$""")


def has_ellipsis(text: str) -> bool:
    return bool(_ELLIPSIS.search(text))


def ends_complete_sentence(text: str) -> bool:
    clean = text.strip()
    return not has_ellipsis(clean) and bool(_COMPLETE_END.search(clean))


def assert_speakable(text: str, label: str) -> None:
    """Narration is read aloud: an ellipsis always means the sentence was cut. Hard failure."""
    if has_ellipsis(text):
        raise AgentTaskError(
            "not_speakable", f"{label}: lời thoại còn dấu ba chấm — câu đã bị cắt, cần viết lại."
        )
    if not ends_complete_sentence(text):
        raise AgentTaskError(
            "not_speakable", f"{label}: lời thoại chưa kết thúc bằng dấu câu — cần viết lại."
        )


def clean_narration(text: str) -> str:
    """Strip markdown-ish noise that sometimes sneaks into narration."""
    return re.sub(r"\s+", " ", re.sub(r"[*_`#>]+", "", text)).strip()


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()

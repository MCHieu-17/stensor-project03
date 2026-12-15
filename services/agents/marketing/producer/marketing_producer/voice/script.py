"""The audio script: each chapter as sentences, each with what is SHOWN, what is READ and the pause.

Built before any speech is synthesised, so the length of the video is known (and a video that cannot
fit is refused) without paying for a single TTS call.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from stensor_contracts.marketing.format import FormatProfile

from .normalize import speak

# a closing quote or bracket after the stop stays with its sentence
_SPLIT = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][\"'”’)\]]))\s+")


@dataclass(frozen=True)
class Sentence:
    display: str  # as on screen
    spoken: str  # as read by the voice
    char_start: int  # index of ``display`` inside the chapter caption
    pause_after_sec: float  # silence before the next sentence (0 for the last one of a chapter)


@dataclass(frozen=True)
class ChapterScript:
    sentences: list[Sentence]

    @property
    def text(self) -> str:
        return " ".join(s.display for s in self.sentences)


def split_sentences(text: str) -> list[str]:
    return [p.strip() for p in _SPLIT.split(text.strip()) if p.strip()]


def build_chapter_script(text: str, profile: FormatProfile) -> ChapterScript:
    audio = profile.audio
    parts = split_sentences(text)
    sentences: list[Sentence] = []
    cursor = 0
    for i, part in enumerate(parts):
        start = text.find(part, cursor)
        start = cursor if start < 0 else start
        cursor = start + len(part)
        last = i == len(parts) - 1
        ms = audio.question_pause_ms if part.rstrip("\"'”’)]").endswith("?") else audio.sentence_pause_ms
        sentences.append(
            Sentence(
                display=part,
                spoken=speak(part, audio.lexicon, numbers=profile.language.numbers_as_words),
                char_start=start,
                pause_after_sec=0.0 if last else ms / 1000,
            )
        )
    return ChapterScript(sentences)


def build_script(narrations: list[str], profile: FormatProfile) -> list[ChapterScript]:
    return [build_chapter_script(n, profile) for n in narrations]


def estimate_seconds(script: list[ChapterScript], profile: FormatProfile) -> float:
    """Length of the finished video before TTS: words at the format's pace plus every pause."""
    t = profile.timing
    total = 0.0
    for chapter in script:
        words = sum(len(s.display.split()) for s in chapter.sentences)
        pauses = sum(s.pause_after_sec for s in chapter.sentences)
        total += t.lead_sec + words / t.words_per_second + pauses + t.tail_sec
    return total

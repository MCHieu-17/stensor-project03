"""SRT from the real TTS word timings, 1–2 lines per cue."""

from __future__ import annotations

from stensor_contracts.marketing.motion import FPS
from stensor_contracts.marketing.video import RenderChapter, WordTiming

MAX_WORDS, MAX_CHARS = 7, 42


def timecode(seconds: float) -> str:
    total = max(0.0, seconds)
    ms = round((total - int(total)) * 1000)
    whole = int(total)
    if ms == 1000:
        whole, ms = whole + 1, 0
    return f"{whole // 3600:02d}:{whole % 3600 // 60:02d}:{whole % 60:02d},{ms:03d}"


def _wrap(text: str) -> str:
    if len(text) <= MAX_CHARS:
        return text
    words = text.split(" ")
    mid = -(-len(words) // 2)
    return f"{' '.join(words[:mid])}\n{' '.join(words[mid:])}"


def _cue(index: int, bucket: list[WordTiming], lead: float) -> str:
    start, end = lead + bucket[0].start, lead + bucket[-1].end
    text = " ".join(w.text for w in bucket)
    return f"{index}\n{timecode(start)} --> {timecode(max(end, start + 0.4))}\n{_wrap(text)}\n"


def build_srt(chapters: list[RenderChapter]) -> str:
    cues: list[str] = []
    for chapter in chapters:
        lead = chapter.lead_frames / FPS
        bucket: list[WordTiming] = []
        starts = [seg.char_start for seg in chapter.segments]

        def sentence_of(word: WordTiming, starts: list[int] = starts) -> int:
            return sum(1 for s in starts if s <= word.char_start)

        for word in chapter.words:
            preview = " ".join(w.text for w in [*bucket, word])
            new_sentence = bool(bucket and starts and sentence_of(word) != sentence_of(bucket[-1]))
            if bucket and (new_sentence or len(bucket) >= MAX_WORDS or len(preview) > MAX_CHARS):
                cues.append(_cue(len(cues) + 1, bucket, lead))
                bucket = []
            bucket.append(word)
        if bucket:
            cues.append(_cue(len(cues) + 1, bucket, lead))
    return "\n".join(cues)

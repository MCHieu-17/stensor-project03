"""Word-level alignment of synthesized audio against a known caption.

We already know the spoken text, so this is a *forced alignment* pass rather
than open-ended ASR: faster-whisper gives word timestamps, then we match them
back onto the caption tokens with a sequence matcher. Anything the ASR missed
is interpolated between the neighbouring anchors. If the aligner is disabled
or unavailable, callers fall back to a length-proportional estimate.
"""

from __future__ import annotations

import difflib
import logging
import os
import re
import threading
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from .chars import proportional_times, tokenize

log = logging.getLogger("tts.align")

WordTime = Tuple[float, float]

_PUNCT = ".,!?;:\"'“”‘’()[]{}<>…-–—/\\|*_`~^&+=@#$%"

_model: Optional[Any] = None
_model_error: Optional[str] = None
_model_lock = threading.Lock()
_transcribe_lock = threading.Lock()


def _normalize_token(token: str) -> str:
    return re.sub(r"\s+", "", token.strip(_PUNCT).lower())


def resample(audio: np.ndarray, sample_rate: int, target: int = 16000) -> np.ndarray:
    data = np.asarray(audio, dtype=np.float32).reshape(-1)
    if sample_rate == target or data.size == 0:
        return data
    count = max(2, int(round(data.size * target / sample_rate)))
    old_axis = np.linspace(0.0, 1.0, data.size, endpoint=False)
    new_axis = np.linspace(0.0, 1.0, count, endpoint=False)
    return np.interp(new_axis, old_axis, data).astype(np.float32)


def aligner_enabled() -> bool:
    return os.getenv("TTS_ALIGN", "1") != "0"


def _load_model() -> Optional[Any]:
    global _model, _model_error
    if not aligner_enabled():
        return None
    if _model is not None:
        return _model
    with _model_lock:
        if _model is not None:
            return _model
        try:
            from faster_whisper import WhisperModel
        except Exception as exc:  # pragma: no cover - depends on install
            _model_error = f"faster-whisper không có sẵn: {exc}"
            log.warning(_model_error)
            return None

        name = os.getenv("WHISPER_MODEL", "small")
        device = os.getenv("WHISPER_DEVICE", "cpu")
        compute = os.getenv("WHISPER_COMPUTE", "int8" if device == "cpu" else "float16")
        try:
            log.info("đang tải aligner %s (%s/%s)…", name, device, compute)
            _model = WhisperModel(name, device=device, compute_type=compute)
            _model_error = None
        except Exception as exc:  # pragma: no cover - depends on weights
            _model_error = f"không tải được aligner {name}: {exc}"
            log.warning(_model_error)
            _model = None
        return _model


def status() -> Dict[str, Any]:
    return {
        "backend": "faster-whisper",
        "model": os.getenv("WHISPER_MODEL", "small"),
        "device": os.getenv("WHISPER_DEVICE", "cpu"),
        "enabled": aligner_enabled(),
        "ready": _model is not None,
        "error": _model_error,
    }


def _transcribe_words(audio: np.ndarray, sample_rate: int, prompt: str) -> List[Tuple[str, float, float]]:
    model = _load_model()
    if model is None:
        return []

    audio16 = resample(audio, sample_rate, 16000)
    language = os.getenv("WHISPER_LANGUAGE", "vi") or None
    try:
        with _transcribe_lock:
            segments, _info = model.transcribe(
                audio16,
                language=language,
                word_timestamps=True,
                condition_on_previous_text=False,
                vad_filter=False,
                initial_prompt=prompt[:800] if prompt else None,
            )
            words: List[Tuple[str, float, float]] = []
            for segment in segments:
                for word in segment.words or []:
                    if word.start is None or word.end is None:
                        continue
                    words.append((word.word, float(word.start), float(word.end)))
        return words
    except Exception as exc:  # pragma: no cover - runtime guard
        log.warning("aligner lỗi: %s", exc)
        return []


def _fill_gaps(times: List[Optional[WordTime]], tokens: Sequence[str], total: float) -> None:
    count = len(tokens)
    index = 0
    while index < count:
        if times[index] is not None:
            index += 1
            continue
        end = index
        while end < count and times[end] is None:
            end += 1
        left = times[index - 1][1] if index > 0 and times[index - 1] else 0.0
        right = times[end][0] if end < count and times[end] else total
        right = max(left, right)
        weights = [max(1, len(tokens[i])) for i in range(index, end)]
        total_weight = sum(weights) or 1
        cursor = left
        span = right - left
        for position, weight in zip(range(index, end), weights):
            share = span * weight / total_weight
            times[position] = (cursor, cursor + share)
            cursor += share
        index = end


def align_words(audio: np.ndarray, sample_rate: int, text: str) -> Tuple[List[WordTime], Dict[str, Any]]:
    tokens = tokenize(text)
    duration = max(0.2, float(len(audio)) / float(sample_rate))
    if not tokens:
        return [], {"backend": "none", "coverage": 0.0, "words": 0}

    asr = _transcribe_words(audio, sample_rate, text)
    if not asr:
        return proportional_times(text, duration), status() | {"coverage": 0.0}

    asr_words: List[Tuple[str, float, float]] = []
    for word, start, end in asr:
        normalized = _normalize_token(word)
        if normalized:
            asr_words.append((normalized, start, end))

    caption_words = [_normalize_token(token) or f"\x00{index}" for index, token in enumerate(tokens)]

    if not asr_words:
        return proportional_times(text, duration), status() | {"coverage": 0.0}

    times: List[Optional[WordTime]] = [None] * len(tokens)
    matched = 0
    matcher = difflib.SequenceMatcher(
        a=[item[0] for item in asr_words],
        b=caption_words,
        autojunk=False,
    )
    for tag, i1, i2, j1, _j2 in matcher.get_opcodes():
        if tag != "equal":
            continue
        for offset in range(i2 - i1):
            start = asr_words[i1 + offset][1]
            end = asr_words[i1 + offset][2]
            times[j1 + offset] = (start, end)
            matched += 1

    _fill_gaps(times, tokens, duration)

    resolved: List[WordTime] = []
    cursor = 0.0
    for item in times:
        start, end = item if item else (cursor, cursor)
        start = max(start, cursor)
        end = max(end, start + 0.01)
        cursor = start
        resolved.append((start, end))

    return resolved, status() | {
        "coverage": round(matched / len(tokens), 4),
        "words": len(tokens),
    }

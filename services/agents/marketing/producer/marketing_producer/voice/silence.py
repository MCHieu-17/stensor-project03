"""Minimal 16-bit mono PCM WAV of silence — used for MOCK_TTS and tests."""

from __future__ import annotations

import math
import struct


def silent_wav(seconds: float, sample_rate: int = 44100) -> bytes:
    samples = max(1, math.ceil(seconds * sample_rate))
    data_size = samples * 2
    header = (
        b"RIFF" + struct.pack("<I", 36 + data_size) + b"WAVEfmt "
        + struct.pack("<IHHIIHH", 16, 1, 1, sample_rate, sample_rate * 2, 2, 16)
        + b"data" + struct.pack("<I", data_size)
    )  # fmt: skip
    return header + bytes(data_size)

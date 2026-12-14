from __future__ import annotations

import io
import wave
from pathlib import Path
from typing import Tuple

import numpy as np


def to_int16(audio: np.ndarray) -> np.ndarray:
    data = np.asarray(audio, dtype=np.float32).reshape(-1)
    data = np.nan_to_num(data, nan=0.0, posinf=0.0, neginf=0.0)
    return (np.clip(data, -1.0, 1.0) * 32767.0).astype("<i2")


def wav_bytes(audio: np.ndarray, sample_rate: int) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(int(sample_rate))
        handle.writeframes(to_int16(audio).tobytes())
    return buffer.getvalue()


def read_wav(path: Path) -> Tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as handle:
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        rate = handle.getframerate()
        frames = handle.readframes(handle.getnframes())
    if width != 2:
        raise ValueError(f"{path} không phải WAV 16-bit")
    data = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def write_wav(path: Path, audio: np.ndarray, sample_rate: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(int(sample_rate))
        handle.writeframes(to_int16(audio).tobytes())

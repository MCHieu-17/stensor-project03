from __future__ import annotations

import inspect
import logging
import os
import threading
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..config import env_str
from .base import Engine, EngineError, Voice

log = logging.getLogger("tts.vieneu")

# Region / sex / character metadata from the VieNeu-TTS v3 Turbo model card.
# ``vieneu.list_preset_voices()`` stays authoritative for which voices exist;
# this table only enriches the picker.
_META: Dict[str, Tuple[str, str, str]] = {
    "Anh Khôi": ("Bắc", "nam", "kể chuyện"),
    "Mai Anh": ("Bắc", "nữ", "tin tức"),
    "Minh Quân": ("Bắc", "nam", "tự nhiên"),
    "Minh Đức": ("Bắc", "nam", "tin tức"),
    "Mạnh Dũng": ("Bắc", "nam", "tự nhiên"),
    "Ngọc Huyền": ("Bắc", "nữ", "tự nhiên"),
    "Ngọc Linh": ("Bắc", "nữ", "kể chuyện"),
    "Phạm Tuyên": ("Bắc", "nam", "tự nhiên"),
    "Quỳnh Anh": ("Bắc", "nữ", "kể chuyện"),
    "Thanh Bình": ("Bắc", "nam", "kể chuyện"),
    "Trúc Ly": ("Bắc", "nữ", "tự nhiên"),
    "Xuân Vĩnh": ("Bắc", "nam", "tự nhiên"),
    "Đoan Trang": ("Bắc", "nữ", "tự nhiên"),
    "Ngọc Trân": ("Trung", "nữ", "tự nhiên"),
    "Quang Sơn": ("Trung", "nam", "tự nhiên"),
    "Adam": ("Nam", "nam", "tự nhiên"),
    "Kim Thanh": ("Nam", "nữ", "kể chuyện"),
    "Minh Triết": ("Nam", "nam", "tin tức"),
    "Mỹ Duyên": ("Nam", "nữ", "kể chuyện"),
    "Thái Sơn": ("Nam", "nam", "kể chuyện"),
    "Thùy Dung": ("Nam", "nữ", "tin tức"),
    "Thục Đoan": ("Nam", "nữ", "kể chuyện"),
    "Đức Trí": ("Nam", "nam", "kể chuyện"),
}


def _to_float32(audio: Any) -> np.ndarray:
    data = np.asarray(audio)
    if data.ndim > 1:
        data = data.reshape(-1)
    if np.issubdtype(data.dtype, np.integer):
        info = np.iinfo(data.dtype)
        return (data.astype(np.float32) / max(1, abs(info.min))).astype(np.float32)
    return data.astype(np.float32)


class VieNeuEngine(Engine):
    id = "vieneu"
    label = "VieNeu"
    requires_gpu = False
    license = "Apache-2.0"
    commercial_use = True
    note = "48 kHz, 23 giọng 3 miền, code-switch Việt–Anh."
    sample_rate = 48000

    def __init__(self) -> None:
        self._tts: Any = None
        self._lock = threading.Lock()
        self._synth_lock = threading.Lock()
        self._voices: Optional[List[Voice]] = None
        self._sdk_ids: Dict[str, str] = {}

    def probe(self) -> Tuple[bool, Optional[str]]:
        try:
            import vieneu  # noqa: F401
        except Exception as exc:  # pragma: no cover - depends on install
            return False, f"Chưa cài gói vieneu: {exc}"
        return True, None

    def _instance(self) -> Any:
        if self._tts is not None:
            return self._tts
        with self._lock:
            if self._tts is not None:
                return self._tts
            try:
                from vieneu import Vieneu
            except Exception as exc:  # pragma: no cover
                raise EngineError(f"Không import được vieneu: {exc}") from exc

            precision = env_str("VIENEU_PRECISION")
            kwargs: Dict[str, Any] = {"backend": "onnx"}
            if precision:
                kwargs["precision"] = precision
            try:
                self._tts = Vieneu(**kwargs)
            except (TypeError, ValueError):
                # Older SDKs may not accept ``backend``/``precision``.
                self._tts = Vieneu()
            except Exception as exc:  # pragma: no cover - model download failures
                raise EngineError(f"Không khởi tạo được VieNeu: {exc}") from exc

            # Remember the SDK's internal ids so a call by display name can fall
            # back to the id (and vice versa) when a voice name is ambiguous.
            try:
                for item in self._tts.list_preset_voices():
                    if isinstance(item, (tuple, list)) and len(item) >= 2:
                        self._sdk_ids[str(item[0])] = str(item[1])
            except Exception:  # pragma: no cover - metadata is optional
                pass
        return self._tts

    def voices(self) -> List[Voice]:
        # Never load the model just to list voices: the SDK download is heavy and
        # the picker must render instantly. The static table below mirrors the
        # v3 Turbo model card; once the engine is warm we re-read the SDK list.
        if self._voices is not None:
            return self._voices

        if self._tts is None:
            return [
                Voice(
                    id=label,
                    label=label,
                    gender=meta[1],
                    region=meta[0],
                    character=meta[2],
                    tags=[tag for tag in meta if tag],
                )
                for label, meta in _META.items()
            ]

        raw = self._tts.list_preset_voices()
        voices: List[Voice] = []
        for item in raw:
            if isinstance(item, (tuple, list)) and len(item) >= 2:
                # (label, voice_id): voice_id is the canonical name `infer()` accepts.
                name = str(item[1])
            elif isinstance(item, dict):
                name = str(item.get("voice_id") or item.get("id") or item.get("name") or "")
            else:
                name = str(item)
            if not name:
                continue
            region, gender, character = _META.get(name, (None, None, None))  # type: ignore[arg-type]
            tags = [tag for tag in (region, gender, character) if tag]
            voices.append(
                Voice(
                    id=name,
                    label=name,
                    gender=gender,
                    region=region,
                    character=character,
                    tags=tags,
                )
            )
        self._voices = voices
        return voices

    def synth(self, text: str, voice: Optional[str], speed: float) -> Tuple[np.ndarray, int]:
        tts = self._instance()
        kwargs: Dict[str, Any] = {}
        if voice:
            kwargs["voice"] = voice
        try:
            signature = inspect.signature(tts.infer)
            if "speed" in signature.parameters and speed and abs(speed - 1.0) > 1e-3:
                kwargs["speed"] = float(speed)
        except (TypeError, ValueError):
            pass
        with self._synth_lock:
            try:
                audio = tts.infer(text, **kwargs)
            except Exception as exc:  # pragma: no cover - runtime guard
                alternate = self._sdk_ids.get(voice or "")
                if alternate and alternate != voice:
                    kwargs["voice"] = alternate
                    try:
                        audio = tts.infer(text, **kwargs)
                    except Exception as retry_exc:
                        raise EngineError(f"VieNeu lỗi khi tổng hợp: {retry_exc}") from retry_exc
                else:
                    raise EngineError(f"VieNeu lỗi khi tổng hợp: {exc}") from exc
        sample_rate = int(getattr(tts, "sample_rate", 0) or self.sample_rate)
        return _to_float32(audio), sample_rate

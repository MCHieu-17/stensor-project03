from __future__ import annotations

import inspect
import logging
import os
import threading
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..config import env_str
from .base import Engine, EngineError, Voice

log = logging.getLogger("tts.zerotts")

# Static mirror of docs/VOICES.md in zero-weigth-ai/ZeroTTS. Used so the voice
# picker renders without downloading the 900 MB checkpoint.
STATIC_VOICES = [
    ("maichi", "Mai Chi", "nữ", ["trẻ", "kể chuyện", "nhẹ nhàng", "thân thiện"]),
    ("baotrang", "Bảo Trang", "nữ", ["trưởng thành", "tin tức", "rõ ràng", "trung tính"]),
    ("kimoanh", "Kim Oanh", "nữ", ["trung niên", "kể chuyện", "ấm áp", "truyền cảm"]),
    ("hamy", "Hà My", "nữ", ["trẻ", "hoạt hình", "cao", "biểu cảm"]),
    ("giahuy", "Gia Huy", "nam", ["trẻ", "kể chuyện", "trầm ấm", "tâm tình"]),
    ("huuduc", "Hữu Đức", "nam", ["lớn tuổi", "kể chuyện", "trầm", "điềm đạm"]),
    ("quangminh", "Quang Minh", "nam", ["trẻ", "tin tức", "rõ ràng", "dứt khoát"]),
    ("tiendat", "Tiến Đạt", "nam", ["trẻ", "bình luận", "sôi nổi", "năng lượng cao"]),
]


def _to_float32(audio: Any) -> np.ndarray:
    data = np.asarray(audio)
    if data.ndim > 1:
        data = data.reshape(-1)
    if np.issubdtype(data.dtype, np.integer):
        info = np.iinfo(data.dtype)
        return (data.astype(np.float32) / max(1, abs(info.min))).astype(np.float32)
    return data.astype(np.float32)


class ZeroTTSEngine(Engine):
    id = "zerotts"
    label = "ZeroTTS"
    requires_gpu = False
    license = "MIT"
    commercial_use = True
    note = "48 kHz, 8 giọng, WER thấp nhất trong benchmark công khai."
    sample_rate = 48000

    def __init__(self) -> None:
        self._tts: Any = None
        self._lock = threading.Lock()
        self._synth_lock = threading.Lock()
        self._voices: Optional[List[Voice]] = None

    def probe(self) -> Tuple[bool, Optional[str]]:
        try:
            import zerotts  # noqa: F401
        except Exception as exc:  # pragma: no cover
            return False, f"Chưa cài gói zerotts: {exc}"
        return True, None

    def _instance(self) -> Any:
        if self._tts is not None:
            return self._tts
        with self._lock:
            if self._tts is not None:
                return self._tts
            try:
                from zerotts import ZeroTTS
            except Exception as exc:  # pragma: no cover
                raise EngineError(f"Không import được zerotts: {exc}") from exc
            repo = env_str("ZEROTTS_MODEL", "zeroweight-ai/ZeroTTS")
            try:
                self._tts = ZeroTTS.from_pretrained(repo)
            except Exception as exc:  # pragma: no cover
                raise EngineError(f"Không tải được ZeroTTS ({repo}): {exc}") from exc
        return self._tts

    def voices(self) -> List[Voice]:
        if self._voices is not None:
            return self._voices

        if self._tts is None:
            return [
                Voice(
                    id=voice_id,
                    label=label,
                    gender=gender,
                    tags=tags,
                )
                for voice_id, label, gender, tags in STATIC_VOICES
            ]

        voices: List[Voice] = []
        for name in self._tts.list_voices():
            label = str(name)
            gender: Optional[str] = None
            tags: List[str] = []
            try:
                meta = self._tts.load_voice(name)
                label = str(getattr(meta, "display_name", None) or name)
                gender = getattr(meta, "gender", None)
                tags = [str(tag) for tag in (getattr(meta, "tags", None) or [])]
            except Exception:  # pragma: no cover - metadata is optional
                pass
            voices.append(Voice(id=str(name), label=label, gender=gender, tags=tags))
        self._voices = voices
        return voices

    def synth(self, text: str, voice: Optional[str], speed: float) -> Tuple[np.ndarray, int]:
        tts = self._instance()
        kwargs: Dict[str, Any] = {}
        if voice:
            kwargs["voice"] = voice
        try:
            signature = inspect.signature(tts.synthesize)
            if "speed" in signature.parameters and speed and abs(speed - 1.0) > 1e-3:
                kwargs["speed"] = float(speed)
        except (TypeError, ValueError):
            pass
        with self._synth_lock:
            try:
                audio = tts.synthesize(text, **kwargs)
            except Exception as exc:  # pragma: no cover
                raise EngineError(f"ZeroTTS lỗi khi tổng hợp: {exc}") from exc
        sample_rate = int(getattr(tts, "sample_rate", 0) or self.sample_rate)
        return _to_float32(audio), sample_rate

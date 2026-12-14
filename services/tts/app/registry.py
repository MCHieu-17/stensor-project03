from __future__ import annotations

import logging
import threading
from typing import Any, Dict, List, Optional

from .config import enabled_engines
from .engines.base import Engine, EngineError
from .engines.omnivoice_engine import OmniVoiceEngine
from .engines.vieneu_engine import VieNeuEngine
from .engines.zerotts_engine import ZeroTTSEngine

log = logging.getLogger("tts.registry")

_ENGINE_TYPES = {
    VieNeuEngine.id: VieNeuEngine,
    ZeroTTSEngine.id: ZeroTTSEngine,
    OmniVoiceEngine.id: OmniVoiceEngine,
}


class Registry:
    def __init__(self) -> None:
        self._engines: Dict[str, Engine] = {}
        for engine_id in enabled_engines():
            engine_type = _ENGINE_TYPES.get(engine_id)
            if engine_type is None:
                log.warning("bỏ qua engine không hỗ trợ: %s", engine_id)
                continue
            self._engines[engine_id] = engine_type()

        self._lock = threading.Lock()
        self._catalog: Optional[Dict[str, Any]] = None

    def get(self, engine_id: str) -> Engine:
        engine = self._engines.get(engine_id)
        if engine is None:
            raise EngineError(
                f"Engine '{engine_id}' không bật. Đang bật: {', '.join(self._engines) or '(không có)'}."
            )
        return engine

    def ids(self) -> List[str]:
        return list(self._engines)

    def describe(self, refresh: bool = False) -> Dict[str, Any]:
        with self._lock:
            if self._catalog is not None and not refresh:
                return self._catalog

            engines: List[Dict[str, Any]] = []
            for engine in self._engines.values():
                available, reason = (True, None)
                try:
                    available, reason = engine.probe()
                except Exception as exc:  # pragma: no cover - defensive
                    available, reason = False, str(exc)

                voices: List[Dict[str, Any]] = []
                if available:
                    try:
                        voices = [voice.as_dict() for voice in engine.voices()]
                    except Exception as exc:  # pragma: no cover - model load failures
                        available = False
                        reason = f"Không đọc được danh sách giọng: {exc}"

                engines.append(
                    {
                        "id": engine.id,
                        "label": engine.label,
                        "requiresGpu": engine.requires_gpu,
                        "license": engine.license,
                        "commercialUse": engine.commercial_use,
                        "note": engine.note,
                        "available": available,
                        "reason": reason,
                        "voices": voices,
                    }
                )

            self._catalog = {"engines": engines}
            return self._catalog

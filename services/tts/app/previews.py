"""Pre-generated voice previews for the /voices picker.

Preview clips are content-addressed by engine + voice + text + speed + package
version, so a warm file can be served straight from disk. ``warm_all`` is called
from the FastAPI lifespan on first container start; every later start only
stats the files and returns immediately.
"""

from __future__ import annotations

import hashlib
import logging
import os
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import __version__
from .audio import wav_bytes
from .config import PREVIEW_DIR, env_str
from .engines.base import Engine

log = logging.getLogger("tts.previews")

# Phải khớp DEFAULT_PREVIEW_TEXT trong lib/tts/catalog.ts.
PREVIEW_TEXT = (
    "Team mình vừa demo tính năng mới, nhớ backup dữ liệu trước khi update lên production nhé."
)

_path_locks: Dict[str, threading.Lock] = {}
_path_locks_guard = threading.Lock()


def resolve_voice(engine: Engine, voice: Optional[str]) -> Optional[str]:
    """Accept a voice id or its display label and return the canonical id.

    ``TTS_VOICE`` in .env is sometimes a display name (e.g. "Quang Minh"), while
    the engines take ids ("quangminh"). The picker always sends ids, so this only
    relaxes env/config values and API callers.
    """

    if not voice:
        return voice
    try:
        voices = engine.voices()
    except Exception:
        return voice
    if any(item.id == voice for item in voices):
        return voice
    for item in voices:
        if item.label == voice:
            return item.id
    return voice


def preview_path(
    engine_id: str,
    voice: Optional[str],
    text: str,
    speed: float = 1.0,
) -> Path:
    digest = hashlib.sha256(
        f"{engine_id}|{voice or ''}|{text}|{speed:.3f}|{__version__}".encode("utf-8")
    ).hexdigest()[:32]
    return PREVIEW_DIR / f"{engine_id}-{digest}.wav"


def _lock_for(path: Path) -> threading.Lock:
    key = str(path)
    with _path_locks_guard:
        lock = _path_locks.get(key)
        if lock is None:
            lock = threading.Lock()
            _path_locks[key] = lock
        return lock


def ensure_preview(
    engine: Engine,
    voice: Optional[str],
    text: str,
    speed: float = 1.0,
    *,
    force: bool = False,
) -> Path:
    path = preview_path(engine.id, voice, text, speed)
    if path.exists() and not force:
        return path

    # Requests and the startup warmup can race for the same voice; only one
    # should load the model / synthesize. Re-check inside the lock.
    with _lock_for(path):
        if path.exists() and not force:
            return path

        audio, sample_rate = engine.synth(text, voice, speed)
        data = wav_bytes(audio, sample_rate)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
        return path


def _ordered_engines(
    catalog: Dict[str, Any],
    default_engine: str,
    default_voice: str,
) -> List[tuple[Dict[str, Any], List[Dict[str, Any]]]]:
    items: List[tuple[Dict[str, Any], List[Dict[str, Any]]]] = []
    for raw in catalog.get("engines") or []:
        if not isinstance(raw, dict) or not raw.get("available"):
            continue
        voices = [voice for voice in (raw.get("voices") or []) if isinstance(voice, dict)]
        if not voices:
            continue
        # Default engine/voice first so the first click after startup is covered
        # even when the full warmup is still running in background mode.
        voices = sorted(
            voices,
            key=lambda voice: 0 if str(voice.get("id") or "") == default_voice else 1,
        )
        items.append((raw, voices))
    items.sort(key=lambda item: 0 if str(item[0].get("id") or "") == default_engine else 1)
    return items


def warm_all(
    registry: Any,
    *,
    force: bool | None = None,
    text: str = PREVIEW_TEXT,
    speed: float = 1.0,
) -> Dict[str, Any]:
    """Generate every missing preview. Never raises for one bad voice."""

    if force is None:
        force = env_str("TTS_PREVIEW_FORCE") in {"1", "true", "yes"}
    catalog = registry.describe()
    default_engine = env_str("TTS_ENGINE")
    default_voice = env_str("TTS_VOICE")

    ordered = _ordered_engines(catalog, default_engine, default_voice)
    total = sum(len(voices) for _engine, voices in ordered)
    done = 0
    failed: List[Dict[str, str]] = []
    log.info("preview warmup: %d giọng · lưu tại %s", total, PREVIEW_DIR)

    for meta, voices in ordered:
        engine_id = str(meta.get("id") or "")
        engine_label = str(meta.get("label") or engine_id)
        try:
            engine = registry.get(engine_id)
        except Exception as exc:  # pragma: no cover - defensive
            log.warning("preview warmup: bỏ qua engine %s: %s", engine_id, exc)
            for voice in voices:
                failed.append(
                    {
                        "engine": engine_id,
                        "voice": str(voice.get("id") or ""),
                        "error": str(exc),
                    }
                )
            continue

        preferred = resolve_voice(engine, default_voice)
        if preferred:
            voices = sorted(
                voices,
                key=lambda voice: 0 if str(voice.get("id") or "") == preferred else 1,
            )

        for voice in voices:
            voice_id = str(voice.get("id") or "")
            if not voice_id:
                continue
            path = preview_path(engine_id, voice_id, text, speed)
            if path.exists() and not force:
                done += 1
                log.debug("preview đã có: %s · %s", engine_label, voice_id)
                continue

            label = f"{engine_label} · {voice.get('label') or voice_id}"
            log.info("preview %d/%d: %s", done + 1, total, label)
            try:
                ensure_preview(engine, voice_id, text, speed, force=force)
                done += 1
            except Exception as exc:
                log.warning("preview lỗi (%s): %s", label, exc)
                failed.append(
                    {"engine": engine_id, "voice": voice_id, "error": str(exc)}
                )

    log.info("preview warmup xong: %d/%d · lỗi %d", done, total, len(failed))
    return {"total": total, "done": done, "failed": failed}


def status(registry: Any, text: str = PREVIEW_TEXT, speed: float = 1.0) -> Dict[str, Any]:
    """Report which previews are on disk without generating anything."""

    catalog = registry.describe()
    engine_rows: List[Dict[str, Any]] = []
    total = 0
    ready = 0

    for raw in catalog.get("engines") or []:
        if not isinstance(raw, dict) or not raw.get("available"):
            continue
        voices: List[Dict[str, Any]] = []
        for voice in raw.get("voices") or []:
            if not isinstance(voice, dict):
                continue
            voice_id = str(voice.get("id") or "")
            if not voice_id:
                continue
            exists = preview_path(str(raw.get("id") or ""), voice_id, text, speed).exists()
            total += 1
            ready += 1 if exists else 0
            voices.append(
                {
                    "id": voice_id,
                    "label": voice.get("label") or voice_id,
                    "ready": exists,
                }
            )
        engine_rows.append(
            {
                "id": raw.get("id"),
                "label": raw.get("label"),
                "total": len(voices),
                "ready": sum(1 for voice in voices if voice["ready"]),
                "voices": voices,
            }
        )

    return {
        "text": text,
        "total": total,
        "ready": ready,
        "missing": total - ready,
        "engines": engine_rows,
    }

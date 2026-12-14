from __future__ import annotations

import base64
import io
import logging
import os
import secrets
import threading
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

import numpy as np
import soundfile as sf
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import __version__, align, previews
from .audio import wav_bytes
from .chars import expand_to_chars
from .config import ensure_dirs
from .engines.base import EngineError
from .registry import Registry

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("tts")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_dirs()
    log.info("engines bật: %s", ", ".join(registry.ids()) or "(không có)")

    mode = (os.getenv("TTS_PREWARM") or "background").strip().lower()
    if mode in {"block", "blocking", "wait"}:
        # Generate every /voices clip before the healthcheck passes. web/worker
        # depend on this service being healthy, so the UI only opens when a
        # click on any voice is guaranteed to hit a file on disk.
        try:
            previews.warm_all(registry)
        except Exception:
            log.exception("preview warmup thất bại; vẫn khởi động sidecar")
    else:
        # Warm the probes/voice lists in the background so the first /engines
        # call (worker startup, /voices page) does not pay the torch import cost.
        threading.Thread(target=registry.describe, name="catalog-warmup", daemon=True).start()
        if mode in {"background", "bg", "1", "true", "yes"}:
            threading.Thread(
                target=previews.warm_all,
                args=(registry,),
                name="preview-warmup",
                daemon=True,
            ).start()
    yield


app = FastAPI(title="stensor TTS sidecar", version=__version__, lifespan=lifespan)
registry = Registry()

# This tool's own service token (TTS_TOKEN in .env, given to the container as INTERNAL_TOKEN).
# Only callers that were handed it (backend, producer) may use the tool.
def _service_token() -> str:
    token = (os.getenv("INTERNAL_TOKEN") or "").strip() or "dev-internal-token"
    weak = token in {"change-me", "dev-internal-token"} or len(token) < 24
    if weak and os.getenv("REQUIRE_SECRETS") == "1":
        raise RuntimeError(
            "INTERNAL_TOKEN của TTS chưa được đặt hoặc còn giá trị mẫu (cần >= 24 ký tự). "
            "Chạy scripts/gen-secrets.sh rồi dán TTS_TOKEN vào .env."
        )
    return token


SERVICE_TOKEN = _service_token()
OPEN_PATHS = {"/health", "/manifest"}


@app.middleware("http")
async def require_service_token(request: Request, call_next):
    if request.url.path not in OPEN_PATHS:
        given = request.headers.get("authorization", "").encode()
        if not secrets.compare_digest(given, f"Bearer {SERVICE_TOKEN}".encode()):
            return JSONResponse({"detail": "invalid service token"}, status_code=401)
    return await call_next(request)


class PreviewRequest(BaseModel):
    engine: str = Field(..., min_length=1, max_length=40)
    voice: Optional[str] = Field(default=None, max_length=120)
    text: Optional[str] = Field(default=None, max_length=600)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)


class SpeechRequest(BaseModel):
    engine: str = Field(..., min_length=1, max_length=40)
    voice: Optional[str] = Field(default=None, max_length=120)
    text: str = Field(..., min_length=1, max_length=4000)
    align_text: Optional[str] = Field(default=None, max_length=4000)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    align: bool = True


class TranscribeRequest(BaseModel):
    audioBase64: str = Field(..., min_length=16, max_length=60_000_000)
    language: str = Field(default="vi", max_length=12)


def wav_to_float(raw: bytes) -> tuple[np.ndarray, int]:
    try:
        data, sample_rate = sf.read(io.BytesIO(raw), dtype="float32", always_2d=True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Không đọc được WAV: {exc}") from exc
    if data.size == 0:
        raise HTTPException(status_code=400, detail="WAV rỗng.")
    audio = data.mean(axis=1)
    return np.asarray(audio, dtype=np.float32), int(sample_rate)


def _gpu_info() -> Dict[str, Any]:
    try:
        import torch

        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            return {
                "available": True,
                "name": props.name,
                "vramGb": round(props.total_memory / (1024**3), 1),
            }
    except Exception:  # pragma: no cover - torch optional at runtime
        pass
    return {"available": False, "name": None, "vramGb": None}


@app.get("/health")
def health() -> Dict[str, Any]:
    return {
        "ok": True,
        "version": __version__,
        "engines": registry.ids(),
        "gpu": _gpu_info(),
        "aligner": align.status(),
    }


@app.get("/capabilities")
def capabilities() -> Dict[str, Any]:
    return {"gpu": _gpu_info(), "aligner": align.status(), "engines": registry.ids()}


@app.get("/engines")
def engines(refresh: bool = False) -> Dict[str, Any]:
    return registry.describe(refresh=refresh)


@app.post("/warmup")
def warmup(payload: PreviewRequest) -> Dict[str, Any]:
    engine = registry.get(payload.engine)
    available, reason = engine.probe()
    if not available:
        raise HTTPException(status_code=409, detail=reason or "engine không khả dụng")
    try:
        engine.voices()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {"ok": True, "engine": engine.id, "voices": len(engine.voices())}


@app.post("/preview")
def preview(payload: PreviewRequest) -> Response:
    engine = registry.get(payload.engine)
    text = (payload.text or previews.PREVIEW_TEXT).strip()
    if not text:
        raise HTTPException(status_code=400, detail="text rỗng")

    available, reason = engine.probe()
    if not available:
        raise HTTPException(status_code=409, detail=reason or "engine không khả dụng")

    voice = previews.resolve_voice(engine, payload.voice)
    try:
        path = previews.ensure_preview(engine, voice, text, payload.speed)
    except EngineError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return Response(content=path.read_bytes(), media_type="audio/wav")


@app.get("/previews")
def previews_status() -> Dict[str, Any]:
    return previews.status(registry)


@app.post("/tts-with-timestamps")
def tts_with_timestamps(payload: SpeechRequest) -> Dict[str, Any]:
    engine = registry.get(payload.engine)
    available, reason = engine.probe()
    if not available:
        raise HTTPException(status_code=409, detail=reason or "engine không khả dụng")

    voice = previews.resolve_voice(engine, payload.voice)
    try:
        audio, sample_rate = engine.synth(payload.text, voice, payload.speed)
    except EngineError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    duration = round(len(audio) / float(sample_rate), 3)
    alignment: Optional[Dict[str, Any]] = None
    aligner_info: Optional[Dict[str, Any]] = None

    if payload.align:
        align_text = payload.align_text or payload.text
        word_times, aligner_info = align.align_words(audio, sample_rate, align_text)
        if word_times:
            characters, starts, ends = expand_to_chars(align_text, word_times, duration)
            duration = max(duration, round(ends[-1] + 0.05, 3)) if ends else duration
            alignment = {
                "characters": characters,
                "character_start_times_seconds": [round(value, 4) for value in starts],
                "character_end_times_seconds": [round(value, 4) for value in ends],
            }

    return {
        "engine": engine.id,
        "voice": voice,
        "sampleRate": sample_rate,
        "durationSec": duration,
        "format": "wav",
        "audio_base64": base64.b64encode(wav_bytes(audio, sample_rate)).decode("ascii"),
        "alignment": alignment,
        "aligner": aligner_info,
    }


@app.post("/transcribe")
def transcribe_audio(payload: TranscribeRequest) -> Dict[str, Any]:
    try:
        raw = base64.b64decode(payload.audioBase64)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="audioBase64 không hợp lệ") from exc
    audio, sample_rate = wav_to_float(raw)
    return align.transcribe(audio, sample_rate, payload.language)


@app.get("/")
def root() -> Dict[str, Any]:
    return {
        "name": "stensor TTS sidecar",
        "version": __version__,
        "engines": registry.ids(),
        "align": align.status(),
    }

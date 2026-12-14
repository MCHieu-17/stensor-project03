"""TTS tool service.

Follows the Agent Contract like every other service (``/manifest``, ``/v1/tasks``):

* ``tools.tts.synthesize`` — speak a text, write the WAV into shared storage, return its timings;
* ``tools.tts.transcribe`` — transcribe a WAV already in storage.

Light, synchronous *queries* (engine catalog, voice previews) stay plain HTTP routes; every route
except ``/health`` and ``/manifest`` needs this service's bearer token.
"""

from __future__ import annotations

import asyncio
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
from stensor_agent_kit import Agent, AgentTaskError, Storage, TaskContext, get_settings
from stensor_contracts.tools import (
    TranscribeInput,
    TranscribeOutput,
    TtsSynthesizeInput,
    TtsSynthesizeOutput,
)

from . import __version__, align, previews
from .audio import wav_bytes
from .chars import expand_to_chars
from .config import ensure_dirs
from .engines.base import Engine, EngineError
from .registry import Registry

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("tts")


@asynccontextmanager
async def lifespan(_app: FastAPI):  # model warmup; runs inside the task runner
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


registry = Registry()
agent = Agent(name="tts", department="tools", version=__version__)


# ---- capabilities (Agent Contract) ------------------------------------------------------------


def _engine(engine_id: str) -> Engine:
    try:
        engine = registry.get(engine_id)
    except EngineError as exc:
        raise AgentTaskError("engine_unavailable", str(exc)) from exc
    available, reason = engine.probe()
    if not available:
        raise AgentTaskError("engine_unavailable", reason or f"engine {engine_id} không khả dụng")
    return engine


def _synthesize(storage: Storage, data: TtsSynthesizeInput) -> TtsSynthesizeOutput:
    engine = _engine(data.engine)
    voice = previews.resolve_voice(engine, data.voice)
    try:
        audio, sample_rate = engine.synth(data.text, voice, data.speed)
    except EngineError as exc:
        raise AgentTaskError("synthesis_failed", str(exc), retryable=True) from exc

    duration = round(len(audio) / float(sample_rate), 3)
    alignment: Optional[Dict[str, Any]] = None
    aligner_info: Optional[Dict[str, Any]] = None
    if data.align:
        align_text = data.align_text or data.text
        word_times, aligner_info = align.align_words(audio, sample_rate, align_text)
        if word_times:
            characters, starts, ends = expand_to_chars(align_text, word_times, duration)
            duration = max(duration, round(ends[-1] + 0.05, 3)) if ends else duration
            alignment = {
                "characters": characters,
                "character_start_times_seconds": [round(value, 4) for value in starts],
                "character_end_times_seconds": [round(value, 4) for value in ends],
            }

    target = storage.path(data.output_file, create_parent=True)
    partial = target.with_name(target.name + ".part")
    partial.write_bytes(wav_bytes(audio, sample_rate))
    partial.replace(target)  # readers never see a half-written file
    return TtsSynthesizeOutput(
        file=data.output_file,
        engine=engine.id,
        voice=voice,
        sample_rate=sample_rate,
        duration_sec=duration,
        alignment=alignment,
        aligner=aligner_info,
    )


@agent.capability(
    "tools.tts.synthesize",
    input_model=TtsSynthesizeInput,
    output_model=TtsSynthesizeOutput,
    description="Speak a text with a local engine, write the WAV to storage, return char timings.",
    max_concurrency=2,  # engines serialise their own synthesis; alignment can overlap
)
async def synthesize(ctx: TaskContext, data: TtsSynthesizeInput) -> TtsSynthesizeOutput:
    return await asyncio.to_thread(_synthesize, ctx.storage, data)


def _transcribe(storage: Storage, data: TranscribeInput) -> TranscribeOutput:
    file = storage.path(data.audio_file)
    if not file.is_file():
        raise AgentTaskError("not_found", f"Không có file audio: {data.audio_file}")
    try:
        audio, sample_rate = wav_to_float(file.read_bytes())
    except ValueError as exc:
        raise AgentTaskError("invalid_audio", str(exc)) from exc
    return TranscribeOutput.model_validate(align.transcribe(audio, sample_rate, data.language))


@agent.capability(
    "tools.tts.transcribe",
    input_model=TranscribeInput,
    output_model=TranscribeOutput,
    description="Transcribe a WAV from storage (words with timings).",
    max_concurrency=1,
)
async def transcribe(ctx: TaskContext, data: TranscribeInput) -> TranscribeOutput:
    return await asyncio.to_thread(_transcribe, ctx.storage, data)


app = agent.build_app(lifespan=lifespan)

# This tool's own token (TTS_TOKEN in .env, given to the container as INTERNAL_TOKEN). agent-kit
# already refuses a placeholder when REQUIRE_SECRETS=1 and guards /v1/tasks; the middleware below
# guards the query routes too.
SERVICE_TOKEN = get_settings().internal_token
OPEN_PATHS = {"/health", "/manifest"}


@app.middleware("http")
async def require_service_token(request: Request, call_next):
    if request.url.path not in OPEN_PATHS:
        given = request.headers.get("authorization", "").encode()
        if not secrets.compare_digest(given, f"Bearer {SERVICE_TOKEN}".encode()):
            return JSONResponse({"detail": "invalid service token"}, status_code=401)
    return await call_next(request)


# ---- synchronous queries ----------------------------------------------------------------------


class PreviewRequest(BaseModel):
    engine: str = Field(..., min_length=1, max_length=40)
    voice: Optional[str] = Field(default=None, max_length=120)
    text: Optional[str] = Field(default=None, max_length=600)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)


def wav_to_float(raw: bytes) -> tuple[np.ndarray, int]:
    try:
        data, sample_rate = sf.read(io.BytesIO(raw), dtype="float32", always_2d=True)
    except Exception as exc:
        raise ValueError(f"Không đọc được WAV: {exc}") from exc
    if data.size == 0:
        raise ValueError("WAV rỗng.")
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


@app.get("/status")
def status() -> Dict[str, Any]:
    """Engines, GPU and aligner state (``/health`` is the plain liveness probe)."""
    return {
        "name": "tts",
        "version": __version__,
        "engines": registry.ids(),
        "gpu": _gpu_info(),
        "aligner": align.status(),
    }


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

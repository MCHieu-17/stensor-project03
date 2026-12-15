"""Per-chapter speech synthesis with a content-addressed cache.

Re-renders and quick fixes never re-synthesise (or re-bill) unchanged chapters. The cache key keeps
the exact recipe of the previous TypeScript implementation, so a cache imported from the old
installation stays valid.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from stensor_agent_kit import AgentTaskError, Storage, ToolClient
from stensor_contracts.marketing import Alignment, SceneAudio, VoiceSnapshot

from ..settings import ProducerSettings
from .silence import silent_wav

log = logging.getLogger("producer.tts")
CACHE_DIR = "cache/tts"


class NonRetryable(Exception):
    pass


def js_json(value: Any) -> str:
    """``JSON.stringify`` look-alike: compact, unescaped unicode, integral floats without ``.0``."""

    def fix(v: Any) -> Any:
        if isinstance(v, float) and math.isfinite(v) and v == int(v):
            return int(v)
        if isinstance(v, dict):
            return {k: fix(x) for k, x in v.items()}
        if isinstance(v, list):
            return [fix(x) for x in v]
        return v

    return json.dumps(fix(value), ensure_ascii=False, separators=(",", ":"))


def parse_overrides(raw: str) -> list[tuple[str, str]]:
    pairs = []
    for chunk in raw.split(";"):
        parts = [p.strip() for p in chunk.split("=")]
        if len(parts) == 2 and parts[0] and parts[1]:
            pairs.append((parts[0], parts[1]))
    return pairs


def apply_overrides(text: str, overrides: list[tuple[str, str]]) -> str:
    out = text
    for source, target in overrides:
        pattern = rf"(?<![\w]){re.escape(source)}(?![\w])"
        out = re.sub(pattern, lambda _m, t=target: t, out, flags=re.IGNORECASE)
    return out


def estimate_duration(text: str) -> float:
    return max(0.8, len(text.split()) / 2.45 + 0.35)


def supports_stitching(model: str) -> bool:
    """eleven_v3 does not accept previous_text/next_text."""
    return not model.strip().lower().startswith("eleven_v3")


@dataclass
class _Request:
    text: str  # spoken text after overrides
    align_text: str  # the caption the alignment must index
    previous: str | None
    next: str | None
    index: int


class Synthesizer:
    def __init__(
        self,
        settings: ProducerSettings,
        storage: Storage,
        client: httpx.AsyncClient | None = None,
        tts: ToolClient | None = None,
    ) -> None:
        self.s, self.storage = settings, storage
        self._client = client or httpx.AsyncClient()  # ElevenLabs
        self._tts = tts or ToolClient(settings.tts_url, settings.tts_token)  # local TTS tool
        self._overrides = parse_overrides(settings.tts_overrides)

    async def aclose(self) -> None:
        await self._client.aclose()
        await self._tts.aclose()

    # ---- cache ------------------------------------------------------------------------------

    def _eleven_settings(self) -> dict[str, Any]:
        s = self.s
        return {
            "stability": s.elevenlabs_stability,
            "similarity_boost": s.elevenlabs_similarity,
            "style": s.elevenlabs_style,
            "speed": s.elevenlabs_speed,
            "use_speaker_boost": True,
        }

    def cache_key(self, text: str, tts_text: str, voice: VoiceSnapshot) -> str:
        s, local = self.s, voice.provider == "local"
        recipe = {
            "text": tts_text,
            "alignText": text,
            "provider": voice.provider,
            "engine": voice.engine if local else None,
            "voice": voice.voice if local else s.elevenlabs_voice_id,
            "speed": voice.speed,
            "model": None if local else s.elevenlabs_model,
            "outputFormat": "wav" if local else s.elevenlabs_output_format,
            "settings": None if local else self._eleven_settings(),
            "mockSeconds": s.mock_tts_seconds if s.mock_tts else "",
            "v": 2,
        }
        return hashlib.sha256(js_json(recipe).encode()).hexdigest()

    def _read_cached(self, key: str) -> SceneAudio | None:
        meta_file = self.storage.path(CACHE_DIR, f"{key}.json")
        try:
            meta = json.loads(meta_file.read_text("utf-8"))
            audio = Path(meta["file"]).name  # the stored folder may be from another machine
            if not self.storage.path(CACHE_DIR, audio).is_file():
                return None
            alignment = meta.get("alignment")
            return SceneAudio(
                index=0,
                cache_key=key,
                file=f"{CACHE_DIR}/{audio}",
                duration_sec=float(meta["durationSec"]),
                alignment=Alignment.model_validate(alignment) if alignment else None,
            )
        except (OSError, ValueError, KeyError):
            return None

    def _store(self, key: str, ext: str, audio: bytes, duration: float, alignment, mocked: bool):
        audio_file = self.storage.path(CACHE_DIR, f"{key}.{ext}", create_parent=True)
        audio_file.write_bytes(audio)
        return self._store_meta(key, audio_file, duration, alignment, mocked)

    def _store_meta(self, key: str, audio_file: Path, duration: float, alignment, mocked: bool):
        meta = {
            "cacheKey": key,
            "file": audio_file.name,
            "durationSec": duration,
            "alignment": alignment.model_dump() if alignment else None,
            "mocked": mocked,
        }
        self.storage.path(CACHE_DIR, f"{key}.json").write_text(json.dumps(meta, ensure_ascii=False), "utf-8")
        return SceneAudio(
            index=0,
            cache_key=key,
            file=f"{CACHE_DIR}/{audio_file.name}",
            duration_sec=duration,
            alignment=alignment,
        )

    # ---- public -----------------------------------------------------------------------------

    async def synthesize(
        self,
        *,
        text: str,
        voice: VoiceSnapshot,
        index: int,
        previous: str | None = None,
        next_: str | None = None,
        spoken: str | None = None,
        sentence: int | None = None,
    ) -> SceneAudio:
        """``text`` is what is shown (and what the alignment indexes); ``spoken`` is what is read."""
        tts_text = apply_overrides(spoken or text, self._overrides)
        key = self.cache_key(text, tts_text, voice)
        cached = await asyncio.to_thread(self._read_cached, key)
        if cached is None:
            request = _Request(tts_text, text, previous, next_, index)
            if self.s.mock_tts:
                cached = await asyncio.to_thread(self._mock, key, request)
            elif voice.provider == "local":
                cached = await self._local(key, request, voice)
            else:
                cached = await self._elevenlabs(key, request)
        return cached.model_copy(update={"index": index, "sentence": sentence})

    # ---- providers --------------------------------------------------------------------------

    def _mock(self, key: str, req: _Request) -> SceneAudio:
        cap = float(self.s.mock_tts_seconds or 0)
        duration = cap if cap > 0 else estimate_duration(req.align_text)
        return self._store(key, "wav", silent_wav(duration), duration, None, True)

    async def _retrying(self, label: str, call) -> Any:
        last: Exception | None = None
        for attempt in range(3):
            try:
                return await call()
            except NonRetryable as exc:
                raise AgentTaskError("tts_failed", str(exc)) from exc
            except (httpx.HTTPError, RuntimeError, ValueError) as exc:
                last = exc
                if attempt < 2:
                    await asyncio.sleep(1.2 * (attempt + 1))
        raise AgentTaskError(
            "tts_unavailable", f"Không gọi được {label}: {last}", retryable=True
        ) from last

    @staticmethod
    def _alignment(raw: Any, align_text: str) -> Alignment | None:
        if not isinstance(raw, dict):
            return None
        chars = raw.get("characters") or []
        starts = raw.get("starts", raw.get("character_start_times_seconds")) or []
        ends = raw.get("ends", raw.get("character_end_times_seconds")) or []
        n = len(align_text)
        if not (len(chars) == len(starts) == len(ends) == n):
            return None
        try:
            return Alignment(
                characters=[str(c) for c in chars],
                starts=[float(x) for x in starts],
                ends=[float(x) for x in ends],
            )
        except (TypeError, ValueError):
            return None

    async def _local(self, key: str, req: _Request, voice: VoiceSnapshot) -> SceneAudio:
        """The TTS tool writes the WAV straight into the cache folder (shared storage)."""
        output_file = f"{CACHE_DIR}/{key}.wav"
        payload = {
            "engine": voice.engine,
            "voice": voice.voice,
            "text": req.text,
            "align_text": req.align_text,
            "speed": voice.speed,
            "align": True,
            "output_file": output_file,
        }
        last: AgentTaskError | None = None
        for attempt in range(3):
            try:
                out = await self._tts.run("tools.tts.synthesize", payload)
                break
            except AgentTaskError as exc:
                if not exc.retryable:
                    raise AgentTaskError("tts_failed", exc.message) from exc
                last = exc
                if attempt < 2:
                    await asyncio.sleep(1.2 * (attempt + 1))
        else:
            raise AgentTaskError(
                "tts_unavailable",
                f"Không gọi được TTS tại {self.s.tts_url}: {last.message if last else ''}",
                retryable=True,
            ) from last

        alignment = self._alignment(out.get("alignment"), req.align_text)
        duration = out.get("duration_sec")
        if not (isinstance(duration, int | float) and duration > 0):
            duration = (
                max(alignment.ends) + 0.05 if alignment and alignment.ends
                else estimate_duration(req.align_text)
            )  # fmt: skip
        audio_file = self.storage.path(output_file)
        if not audio_file.is_file():
            raise AgentTaskError("tts_failed", f"TTS báo xong nhưng không thấy {output_file}.")
        return await asyncio.to_thread(
            self._store_meta, key, audio_file, float(duration), alignment, False
        )

    async def _elevenlabs(self, key: str, req: _Request) -> SceneAudio:
        s = self.s
        if not s.elevenlabs_api_key.strip():
            raise AgentTaskError(
                "tts_not_configured",
                "Thiếu ELEVENLABS_API_KEY (hoặc đặt MOCK_TTS=1 để chạy thử bằng audio im lặng).",
            )
        if not s.elevenlabs_voice_id.strip():
            raise AgentTaskError("tts_not_configured", "Thiếu ELEVENLABS_VOICE_ID.")
        url = (
            f"https://api.elevenlabs.io/v1/text-to-speech/{s.elevenlabs_voice_id}/with-timestamps"
            f"?output_format={s.elevenlabs_output_format}"
        )
        body: dict[str, Any] = {
            "text": req.text,
            "model_id": s.elevenlabs_model,
            "voice_settings": self._eleven_settings(),
        }
        if supports_stitching(s.elevenlabs_model):
            if req.previous:
                body["previous_text"] = req.previous
            if req.next:
                body["next_text"] = req.next
        ext = {"mp3": "mp3", "wav": "wav"}.get(s.elevenlabs_output_format[:3], "audio")

        async def call() -> SceneAudio:
            res = await self._client.post(
                url, json=body, headers={"xi-api-key": s.elevenlabs_api_key.strip()}, timeout=180
            )
            if res.status_code >= 400:
                msg = f"ElevenLabs {res.status_code}: {res.text[:600]}"
                if res.status_code == 429 or res.status_code >= 500:
                    raise RuntimeError(msg)
                raise NonRetryable(msg)
            data = res.json()
            if not data.get("audio_base64"):
                raise RuntimeError("ElevenLabs không trả về audio_base64.")
            raw = data.get("alignment")
            alignment = None
            if raw and req.text == req.align_text:  # alignment indexes the spoken text
                alignment = self._alignment(
                    {
                        "characters": raw.get("characters"),
                        "starts": raw.get("character_start_times_seconds"),
                        "ends": raw.get("character_end_times_seconds"),
                    },
                    req.align_text,
                )
            duration = (
                max(alignment.ends) + 0.05 if alignment and alignment.ends
                else estimate_duration(req.align_text)
            )  # fmt: skip
            return await asyncio.to_thread(
                self._store, key, ext, base64.b64decode(data["audio_base64"]), duration, alignment, False
            )

        return await self._retrying("ElevenLabs", call)

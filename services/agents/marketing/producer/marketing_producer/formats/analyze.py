"""Sample video analysis: probe + frames (renderer) → transcript (TTS sidecar) → vision (LLM)."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import logging
import posixpath

from stensor_agent_kit import AgentTaskError, TaskContext
from stensor_contracts.format import SampleAnalysis
from stensor_contracts.marketing import SampleAnalyzeInput, SampleAnalyzeOutput

from ..deps import Deps
from .vision import Tech, analyze_frames

log = logging.getLogger("producer.analyze")
MAX_AUDIO_BYTES = 45_000_000


def speech_stats(words: list[dict]) -> dict:
    """Rate, pause count and a rough chapter estimate from word timestamps."""
    if not words:
        return {"word_count": 0, "pause_count": 0}
    ordered = sorted(words, key=lambda w: w["start"])
    speech = max(0.1, ordered[-1]["end"] - ordered[0]["start"])
    pauses = [
        gap
        for prev, cur in zip(ordered, ordered[1:], strict=False)
        if (gap := cur["start"] - prev["end"]) >= 0.6
    ]
    chapter_pauses = sum(1 for g in pauses if g >= 0.9)
    return {
        "word_count": len(ordered),
        "speech_rate_wpm": round(len(ordered) / speech * 60),
        "pause_count": len(pauses),
        "estimated_chapters": min(20, max(2, chapter_pauses + 1)),
    }


async def _transcribe(deps: Deps, wav: bytes) -> dict:
    if len(wav) > MAX_AUDIO_BYTES:
        raise RuntimeError("Audio quá lớn để gửi sang sidecar (giới hạn 45MB).")
    res = await deps.http.post(
        f"{deps.settings.tts_url}/transcribe",
        json={"audioBase64": base64.b64encode(wav).decode(), "language": "vi"},
        headers={"Authorization": f"Bearer {deps.settings.tts_token}"},
        timeout=240,
    )
    if res.status_code >= 400:
        raise RuntimeError(f"Sidecar /transcribe trả {res.status_code}: {res.text[:200]}")
    return res.json()


async def analyze_sample(ctx: TaskContext, data: SampleAnalyzeInput, deps: Deps) -> SampleAnalyzeOutput:
    working = posixpath.dirname(data.frames_dir.rstrip("/")) or data.frames_dir
    audio_rel = f"{working}/audio.wav"
    await ctx.progress(0.05, "Đang đọc video mẫu")
    info = await deps.renderer.run(
        "tools.media.inspect",
        {"file": data.file, "frames_dir": data.frames_dir, "audio_file": audio_rel, "frame_count": 6},
        ctx,
        on_progress=lambda p, m: ctx.progress(0.05 + p * 0.45, m or "Đang trích frame"),
    )
    tech = info["tech"]
    warnings: list[str] = list(info.get("warnings") or [])
    frames = [(f["at_sec"], f["file"]) for f in info.get("frames") or []]

    transcript: dict | None = None
    wav_path = deps.storage.path(audio_rel)
    try:
        if info.get("audio_file"):
            await ctx.progress(0.55, "Đang nhận dạng lời thoại")
            wav = await asyncio.to_thread(wav_path.read_bytes)
            transcript = await _transcribe(deps, wav)
            if not transcript.get("words"):
                aligner = (transcript.get("aligner") or {}).get("error")
                warnings.append(
                    f"Không nhận dạng được lời thoại: {aligner}"
                    if aligner
                    else "Không nhận dạng được lời thoại trong video mẫu."
                )
    except Exception as exc:  # noqa: BLE001 - a missing transcript must not fail the analysis
        warnings.append(f"Không trích được transcript: {exc}")
    finally:
        with contextlib.suppress(OSError):
            wav_path.unlink()

    words = (transcript or {}).get("words") or []
    stats = speech_stats(words)
    estimated = stats.get("estimated_chapters")
    estimated = estimated if estimated and estimated >= 4 else None
    if words and not estimated:
        warnings.append(
            "Không ước lượng được số nhịp từ khoảng lặng (video cắt cứng, nói liên tục); "
            "giữ cấu trúc hiện tại."
        )
    excerpt = " ".join(((transcript or {}).get("text") or "").split())[:1800]

    await ctx.progress(0.7, "Đang phân tích hình ảnh")
    try:
        notes, vision_warnings = await analyze_frames(
            deps.llm,
            deps.storage,
            frames=frames,
            tech=Tech(tech["duration_sec"], tech["width"], tech["height"], tech["fps"], tech["bitrate"]),
            transcript_excerpt=excerpt,
            mode=deps.settings.format_vision,
            mock=deps.settings.mock_agents,
        )
    except Exception as exc:  # noqa: BLE001
        raise AgentTaskError("vision_failed", f"Phân tích hình ảnh lỗi: {exc}", retryable=True) from exc
    warnings += vision_warnings

    analysis = SampleAnalysis(
        duration_sec=tech["duration_sec"],
        width=tech["width"],
        height=tech["height"],
        fps=tech["fps"],
        video_codec=tech["video_codec"][:40],
        audio_codec=(tech.get("audio_codec") or None),
        bitrate=tech["bitrate"],
        word_count=stats.get("word_count") or None,
        speech_rate_wpm=stats.get("speech_rate_wpm"),
        pause_count=stats.get("pause_count"),
        estimated_chapters=estimated,
        palette=(info.get("palette") or [])[:8],
        visual_notes=notes,
        transcript_excerpt=excerpt or None,
        warnings=warnings[:12],
    )
    return SampleAnalyzeOutput(analysis=analysis, frame_files=[rel for _, rel in frames])

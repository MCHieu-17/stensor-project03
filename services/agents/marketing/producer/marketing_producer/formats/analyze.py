"""Sample video analysis: probe + frames (renderer) → transcript (TTS sidecar) → vision (LLM)."""

from __future__ import annotations

import contextlib
import logging
import posixpath

from stensor_agent_kit import AgentTaskError, TaskCancelled, TaskContext
from stensor_contracts.marketing import SampleAnalyzeInput, SampleAnalyzeOutput
from stensor_contracts.marketing.format import SampleAnalysis, SampleMotion

from ..deps import Deps
from .vision import Tech, analyze_frames

log = logging.getLogger("producer.analyze")
MAX_AUDIO_BYTES = 45_000_000


def motion_of(info: dict) -> SampleMotion | None:
    raw = info.get("motion")
    if not raw:
        return None
    return SampleMotion(
        moving_share=raw["moving_share"],
        longest_static_sec=raw["longest_static_sec"],
        static_long_sec=raw["static_long_sec"],
        shot_changes=raw["shot_changes"],
        events_rate=raw["events_rate"],
        energy=(raw.get("energy") or [])[:600],
        peaks=(raw.get("peaks") or [])[:12],
    )


def motion_line(motion: SampleMotion | None) -> str:
    """The measured motion as one prompt line, so vision does not guess what a machine already counted."""
    if not motion:
        return "- Chưa đo được chuyển động."
    return (
        f"- Chuyển động ĐÃ ĐO: {motion.moving_share:.0%} thời gian có thứ gì đó chuyển động, "
        f"đứng yên liên tục dài nhất {motion.longest_static_sec:g}s, {motion.shot_changes} lần thay cả hình."
    )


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


async def _transcribe(deps: Deps, audio_file: str, ctx: TaskContext) -> dict:
    return await deps.tts.run(
        "tools.tts.transcribe", {"audio_file": audio_file, "language": "vi"}, ctx
    )


async def analyze_sample(ctx: TaskContext, data: SampleAnalyzeInput, deps: Deps) -> SampleAnalyzeOutput:
    working = posixpath.dirname(data.frames_dir.rstrip("/")) or data.frames_dir
    audio_rel = f"{working}/audio.wav"
    await ctx.progress(0.05, "Đang đọc video mẫu")
    info = await deps.renderer.run(
        "tools.media.inspect",
        {"file": data.file, "frames_dir": data.frames_dir, "audio_file": audio_rel, "frame_count": 8, "motion_strips": 6},
        ctx,
        on_progress=lambda p, m: ctx.progress(0.05 + p * 0.45, m or "Đang trích frame"),
    )
    tech = info["tech"]
    warnings: list[str] = list(info.get("warnings") or [])
    frames = [(f["at_sec"], f["file"]) for f in info.get("frames") or []]
    strips = [(f["at_sec"], f["file"]) for f in info.get("motion_strips") or []]
    motion = motion_of(info)

    transcript: dict | None = None
    wav_path = deps.storage.path(audio_rel)
    try:
        if info.get("audio_file"):
            await ctx.progress(0.55, "Đang nhận dạng lời thoại")
            if wav_path.stat().st_size > MAX_AUDIO_BYTES:
                raise RuntimeError("Audio quá lớn để nhận dạng (giới hạn 45MB).")
            transcript = await _transcribe(deps, audio_rel, ctx)
            if not transcript.get("words"):
                aligner = (transcript.get("aligner") or {}).get("error")
                warnings.append(
                    f"Không nhận dạng được lời thoại: {aligner}"
                    if aligner
                    else "Không nhận dạng được lời thoại trong video mẫu."
                )
    except TaskCancelled:
        raise
    except Exception as exc:  # noqa: BLE001 - a missing transcript must not fail the analysis
        warnings.append(f"Không trích được transcript: {exc}")
    finally:
        with contextlib.suppress(OSError):
            wav_path.unlink()

    words = (transcript or {}).get("words") or []
    stats = speech_stats(words)
    cuts = [float(c) for c in info.get("scene_cuts") or []]
    from_pauses = stats.get("estimated_chapters")
    from_pauses = from_pauses if from_pauses and from_pauses >= 4 else None
    # measured hard cuts beat a guess from pauses in the voice
    estimated = len(cuts) + 1 if 3 <= len(cuts) <= 11 else from_pauses
    if not estimated:
        warnings.append(
            "Không ước lượng được số nhịp (không thấy cắt cảnh rõ, giọng đọc liên tục); "
            "giữ cấu trúc hiện tại."
        )
    elif from_pauses and abs(estimated - from_pauses) > 1:
        warnings.append(
            f"Đo được {len(cuts)} điểm cắt cảnh (~{estimated} nhịp) nhưng khoảng lặng gợi ý "
            f"{from_pauses}; ưu tiên số đo cắt cảnh."
        )
    excerpt = " ".join(((transcript or {}).get("text") or "").split())[:1800]

    await ctx.progress(0.7, "Đang phân tích hình ảnh")
    try:
        vision, vision_warnings = await analyze_frames(
            deps.llm,
            deps.storage,
            frames=frames,
            tech=Tech(tech["duration_sec"], tech["width"], tech["height"], tech["fps"], tech["bitrate"]),
            transcript_excerpt=excerpt,
            mode=deps.settings.format_vision,
            mock=deps.settings.mock_agents,
            cuts=cuts,
            strips=strips,
            motion_line=motion_line(motion),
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
        scene_cuts=cuts[:200],
        motion=motion,
        visual=vision.visual() if vision else None,
        palette=(info.get("palette") or [])[:8],
        visual_notes=vision.notes[:3000] if vision else None,
        transcript_excerpt=excerpt or None,
        warnings=warnings[:12],
    )
    return SampleAnalyzeOutput(analysis=analysis, frame_files=[rel for _, rel in frames])

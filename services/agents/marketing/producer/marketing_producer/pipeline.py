"""Idea-approved plan → finished video: spec → voice → render → stills + subtitles."""

from __future__ import annotations

import asyncio
import logging

from stensor_agent_kit import AgentTaskError, TaskContext
from stensor_contracts.marketing import ProduceInput, ProduceOutput, SceneAudio

from .captions import write_captions
from .deps import Deps
from .spec.writer import write_spec
from .text import assert_speakable
from .video.build import FPS, build_explainer_props, total_seconds
from .video.srt import build_srt

log = logging.getLogger("producer.pipeline")

# progress budget: spec 0–8 %, voice 8–44 %, render 44–95 %, stills/subtitles 95–100 %
VOICE_START, RENDER_START, RENDER_SPAN = 0.08, 0.44, 0.51
STILL_RATIOS = (0.18, 0.55, 0.85)


async def produce_video(ctx: TaskContext, data: ProduceInput, deps: Deps) -> ProduceOutput:
    s, profile, variant = deps.settings, data.format_profile, data.variant
    quick_fix = bool(data.feedback and data.feedback.strip())

    # 0. captions: written now (not at planning time), in parallel with the visuals ---------------
    captions = list(variant.captions)
    caption_task = (
        asyncio.create_task(write_captions(deps.llm, variant, profile, mock=s.mock_agents))
        if not captions
        else None
    )

    # 1. visuals ---------------------------------------------------------------------------------
    spec = data.spec
    if spec is None or quick_fix:
        await ctx.progress(0.03, "Đang thiết kế hình ảnh…", data={"step": "writing_spec"})
        try:
            spec = await write_spec(
                deps.llm,
                variant=variant,
                profile=profile,
                feedback=data.feedback or "",
                mock=s.mock_agents,
            )
        except BaseException:
            if caption_task:
                caption_task.cancel()
            raise
        await ctx.progress(
            VOICE_START, "Đang tạo giọng đọc…", data={"step": "synthesizing", "spec": spec.wire()}
        )
    else:
        await ctx.progress(VOICE_START, "Đang tạo giọng đọc…", data={"step": "synthesizing"})
    if caption_task:
        captions = await caption_task
        await ctx.progress(
            VOICE_START, "Đã viết caption đăng bài.", data={"captions": [c.wire() for c in captions]}
        )
    ctx.check_cancelled()

    # 2. voice -----------------------------------------------------------------------------------
    chapters = spec.chapters
    for i, chapter in enumerate(chapters, 1):
        assert_speakable(chapter.narration, f"Chương {i}")
    audio: list[SceneAudio] = []
    for i, chapter in enumerate(chapters):
        ctx.check_cancelled()
        await ctx.progress(
            VOICE_START + (RENDER_START - VOICE_START) * i / len(chapters),
            f"Giọng đọc {i + 1}/{len(chapters)}",
        )
        audio.append(
            await deps.synthesizer.synthesize(
                text=chapter.narration,
                voice=data.voice,
                index=i,
                previous=chapters[i - 1].narration if i > 0 else None,
                next_=chapters[i + 1].narration if i < len(chapters) - 1 else None,
            )
        )
    await ctx.progress(
        RENDER_START,
        "Đang dựng video…",
        data={"step": "rendering", "audio": [a.wire() for a in audio]},
    )

    # 3. render ----------------------------------------------------------------------------------
    bgm = s.bgm_file.strip().lstrip("/") or None
    if bgm and not deps.storage.path(bgm).is_file():
        log.warning("BGM_FILE %s không tồn tại trong storage, bỏ qua nhạc nền.", bgm)
        bgm = None
    props = build_explainer_props(
        spec, audio, profile, bgm_src=bgm, bgm_volume=s.bgm_volume, brand=s.brand_name.strip() or None
    )
    planned = total_seconds(props)
    if planned >= profile.limits.duration_sec_max:
        raise AgentTaskError(
            "too_long",
            f"Video dự kiến {round(planned)} giây, vượt giới hạn dưới "
            f"{profile.limits.duration_sec_max} giây. Hãy lên kế hoạch lại với ít chữ hơn.",
        )

    base = f"projects/{data.project_id}/renders/{data.post_id}"
    wire_props = props.wire()
    props_payload = {"props": wire_props, "output_file": f"{base}.mp4"}

    async def on_render(fraction: float, _message: str | None) -> None:
        pct = round(fraction * 100)
        await ctx.progress(RENDER_START + RENDER_SPAN * fraction, f"Đang dựng video {pct}%")

    await deps.renderer.run("tools.render.video", props_payload, ctx, on_progress=on_render)

    # 4. stills + subtitles ----------------------------------------------------------------------
    await ctx.progress(0.96, "Đang tạo thumbnail…")
    total_frames = round(planned * FPS)
    thumbs: list[str] = []
    for i, ratio in enumerate(STILL_RATIOS, 1):
        ctx.check_cancelled()
        frame = max(1, min(total_frames - 2, round(total_frames * ratio)))
        try:
            out = await deps.renderer.run(
                "tools.render.still",
                {"props": wire_props, "output_file": f"{base}-{i}.jpg", "frame": frame},
                ctx,
            )
            thumbs.append(out["file"])
        except AgentTaskError as exc:
            if exc.code in ("tool_unavailable",):
                raise
            log.warning("thumbnail %d lỗi: %s", i, exc.message)

    srt_file = f"{base}.srt"
    srt_path = deps.storage.path(srt_file, create_parent=True)
    await asyncio.to_thread(srt_path.write_text, build_srt(props.chapters), "utf-8")

    return ProduceOutput(
        spec=spec,
        audio=audio,
        video_file=f"{base}.mp4",
        poster_file=thumbs[0] if thumbs else None,
        thumb_files=thumbs,
        srt_file=srt_file,
        duration_sec=planned,
        captions=[] if variant.captions else captions,
    )

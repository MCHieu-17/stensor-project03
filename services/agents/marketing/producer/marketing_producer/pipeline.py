"""Idea-approved plan → finished video: spec → voice → render → stills + subtitles."""

from __future__ import annotations

import asyncio
import logging

from stensor_agent_kit import AgentTaskError, TaskContext
from stensor_contracts.marketing import ProduceInput, ProduceOutput, SceneAudio

from .audio.library import Library
from .captions import write_captions
from .deps import Deps
from .spec.writer import write_spec
from .text import assert_speakable
from .video.build import FPS, build_explainer_props, total_seconds
from .video.srt import build_srt
from .voice.script import build_script, estimate_seconds

log = logging.getLogger("producer.pipeline")

# progress budget: spec 0–8 %, voice 8–44 %, render 44–95 %, stills/subtitles 95–100 %
VOICE_START, RENDER_START, RENDER_SPAN = 0.08, 0.44, 0.51
STILL_RATIOS = (0.18, 0.55, 0.85)
# The estimate is rough (words at the format's pace); only refuse before TTS when it is clearly over.
EARLY_REFUSAL = 1.12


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

    # 2. audio script, then voice (one clip per sentence) ---------------------------------------
    chapters = spec.chapters
    for i, chapter in enumerate(chapters, 1):
        assert_speakable(chapter.narration, f"Chương {i}")
    script = build_script([c.caption for c in chapters], profile)
    estimate = estimate_seconds(script, profile)
    if estimate >= profile.limits.duration_sec_max * EARLY_REFUSAL:
        raise AgentTaskError(
            "too_long",
            f"Lời thoại ước tính {round(estimate)} giây, vượt giới hạn dưới "
            f"{profile.limits.duration_sec_max} giây (chưa tốn lượt tạo giọng nào). "
            "Hãy lên kế hoạch lại với ít chữ hơn.",
        )
    audio: list[SceneAudio] = []
    total_sentences = sum(len(c.sentences) for c in script)
    for i, chapter_script in enumerate(script):
        sentences = chapter_script.sentences
        for j, sentence in enumerate(sentences):
            ctx.check_cancelled()
            await ctx.progress(
                VOICE_START + (RENDER_START - VOICE_START) * len(audio) / max(1, total_sentences),
                f"Giọng đọc chương {i + 1}/{len(script)}",
            )
            audio.append(
                await deps.synthesizer.synthesize(
                    text=sentence.display,
                    spoken=sentence.spoken,
                    voice=data.voice,
                    index=i,
                    sentence=j,
                    previous=sentences[j - 1].spoken if j > 0 else None,
                    next_=sentences[j + 1].spoken if j < len(sentences) - 1 else None,
                )
            )
    await ctx.progress(
        RENDER_START,
        "Đang dựng video…",
        data={"step": "rendering", "audio": [a.wire() for a in audio]},
    )

    # 3. render ----------------------------------------------------------------------------------
    library = await asyncio.to_thread(Library.load, deps.storage)
    track = library.pick_bgm(profile.audio, f"{data.project_id}/{data.post_id}")
    bgm, bgm_volume, duck = None, s.bgm_volume, 1.0
    if track:  # a licensed track from the library, mixed by the format's rules
        bgm, bgm_volume, duck = track.file, profile.audio.bgm.volume, profile.audio.bgm.duck_to
    elif profile.audio.bgm.enabled and (legacy := s.bgm_file.strip().lstrip("/")):
        if deps.storage.path(legacy).is_file():
            bgm = legacy
        else:
            log.warning("BGM_FILE %s không tồn tại trong storage, bỏ qua nhạc nền.", legacy)
    props = build_explainer_props(
        spec, audio, profile, script=script, bgm_src=bgm, bgm_volume=bgm_volume, bgm_duck=duck,
        bgm_fade_sec=profile.audio.bgm.fade_sec, brand=s.brand_name.strip() or None,
    )  # fmt: skip
    props = props.model_copy(update={"sfx": library.plan_sfx(profile.audio, props.chapters)})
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

"""Idea-approved plan → finished video: spec → voice → render → stills + subtitles."""

from __future__ import annotations

import asyncio
import logging

from stensor_agent_kit import AgentTaskError, TaskContext
from stensor_contracts.marketing import ProduceInput, ProduceOutput, SceneAudio

from .audio.library import Library
from .captions import write_captions
from .deps import Deps
from .director import direct
from .spec.credit import credit_line
from .spec.writer import write_spec
from .text import assert_speakable, clean_narration, normalize
from .video.build import FPS, build_explainer_props, total_seconds
from .video.srt import build_srt
from .voice.script import build_script, estimate_seconds

log = logging.getLogger("producer.pipeline")

# progress budget: voice 3–30 %, director 30–44 %, render 44–95 %, stills/subtitles 95–100 %
VOICE_START, DIRECT_START, RENDER_START, RENDER_SPAN = 0.03, 0.30, 0.44, 0.51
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

    # 1. audio script from the approved narration (before any model or voice call) ------------
    spec = data.spec
    need_spec = spec is None or quick_fix
    try:
        texts = (
            [clean_narration(c.narration) for c in variant.outline]
            if need_spec
            else [c.caption for c in spec.chapters]  # type: ignore[union-attr]
        )
        for i, text in enumerate(texts, 1):
            assert_speakable(text, f"Chương {i}")
        script = build_script(texts, profile)
        estimate = estimate_seconds(script, profile)
        if estimate >= profile.limits.duration_sec_max * EARLY_REFUSAL:
            raise AgentTaskError(
                "too_long",
                f"Lời thoại ước tính {round(estimate)} giây, vượt giới hạn dưới "
                f"{profile.limits.duration_sec_max} giây (chưa tốn lượt tạo giọng nào). "
                "Hãy lên kế hoạch lại với ít chữ hơn.",
            )
    except BaseException:
        if caption_task:
            caption_task.cancel()
        raise
    await ctx.progress(VOICE_START, "Đang tạo giọng đọc…", data={"step": "synthesizing"})

    # 2. voice, one clip per sentence --------------------------------------------------------
    ctx.check_cancelled()
    audio: list[SceneAudio] = []
    total_sentences = sum(len(c.sentences) for c in script)
    try:
        for i, chapter_script in enumerate(script):
            sentences = chapter_script.sentences
            for j, sentence in enumerate(sentences):
                ctx.check_cancelled()
                await ctx.progress(
                    VOICE_START + (DIRECT_START - VOICE_START) * len(audio) / max(1, total_sentences),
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
    except BaseException:
        if caption_task:
            caption_task.cancel()
        raise

    # 3. visuals: the director knows the real length of every sentence --------------------------
    library = await asyncio.to_thread(Library.load, deps.storage)
    new_spec = False
    if need_spec:
        await ctx.progress(DIRECT_START, "Đang thiết kế hình ảnh…", data={"step": "writing_spec"})

        async def on_step(step: int, cap: int) -> None:
            await ctx.progress(
                DIRECT_START + (RENDER_START - DIRECT_START) * min(1.0, step / cap), f"Đạo diễn dựng hình ({step})"
            )

        try:
            if not s.mock_agents and deps.llm is not None and s.director != "off":
                spec = await direct(
                    ctx, deps, variant=variant, profile=profile, script=script, audio=audio, library=library,
                    project_id=data.project_id, post_id=data.post_id, feedback=data.feedback or "",
                    previous=data.spec, on_step=on_step,
                )  # fmt: skip
            else:
                spec = await write_spec(
                    deps.llm, variant=variant, profile=profile, feedback=data.feedback or "", mock=s.mock_agents
                )
        except BaseException:
            if caption_task:
                caption_task.cancel()
            raise
        new_spec = True
    if caption_task:
        captions = await caption_task
        await ctx.progress(
            DIRECT_START, "Đã viết caption đăng bài.", data={"captions": [c.wire() for c in captions]}
        )
    ctx.check_cancelled()
    assert spec is not None
    chapters = spec.chapters
    # the script was built from the plan's text; a reused spec must say the same thing
    if [normalize(c.caption) for c in chapters] != [normalize(c.text) for c in script]:
        raise AgentTaskError("spec_invalid", "Lời thoại trong spec không khớp kịch bản âm thanh; hãy dựng lại video.")
    await ctx.progress(
        RENDER_START,
        "Đang dựng video…",
        data={
            "step": "rendering",
            "audio": [a.wire() for a in audio],
            **({"spec": spec.wire()} if new_spec else {}),
        },
    )

    # 3. render ----------------------------------------------------------------------------------
    plan = spec.audio
    track = library.pick_bgm(profile.audio, f"{data.project_id}/{data.post_id}", plan.bgm_mood if plan else None)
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
        credit=credit_line(variant, profile),
    )  # fmt: skip
    props = props.model_copy(update={"sfx": library.plan_sfx(profile.audio, props.chapters, plan.sfx_chapters if plan else None)})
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

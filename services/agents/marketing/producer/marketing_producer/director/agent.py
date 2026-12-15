"""Run the director: a draft built by code, improved by a tool-using model, with the draft as the safety net."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

from stensor_agent_kit import AgentTaskError, TaskCancelled, TaskContext, ToolLoop
from stensor_contracts.marketing import SceneAudio
from stensor_contracts.marketing.format import FormatProfile, profile_chapter_chars_cap
from stensor_contracts.marketing.video import PlanVariant, VideoSpec

from ..audio.library import Library
from ..deps import Deps
from ..spec.lint import lint_layout_policy, lint_spec
from ..voice.script import ChapterScript
from .brief import build_brief, build_system, suggested_layouts
from .fallback import fallback_spec
from .session import Session
from .tools import build_tools

log = logging.getLogger("producer.director")

MAX_PREVIEWS = 4


def _durations(script: list[ChapterScript], audio: list[SceneAudio]) -> list[list[float]]:
    by = {(a.index, a.sentence if a.sentence is not None else 0): a.duration_sec for a in audio}
    return [[by.get((i, j), 0.0) for j in range(len(c.sentences))] for i, c in enumerate(script)]


async def direct(
    ctx: TaskContext,
    deps: Deps,
    *,
    variant: PlanVariant,
    profile: FormatProfile,
    script: list[ChapterScript],
    audio: list[SceneAudio],
    library: Library,
    project_id: str,
    post_id: str,
    feedback: str = "",
    previous: VideoSpec | None = None,
    on_step: Callable[[int, int], Awaitable[None]] | None = None,
) -> VideoSpec:
    """Always returns a valid spec: the model's when it finishes cleanly, otherwise the best valid one we have."""
    draft = previous if (previous is not None and feedback.strip()) else fallback_spec(variant, profile, script, audio)
    session = Session(
        deps=deps, ctx=ctx, variant=variant, profile=profile, script=script, audio=audio, library=library,
        draft=draft, project_id=project_id, post_id=post_id, max_previews=MAX_PREVIEWS,
    )  # fmt: skip
    if previous is not None and feedback.strip():
        session.directed = set(range(1, session.n + 1))  # already approved once: only the feedback changes it
    layouts = suggested_layouts(variant, profile, [c.scene.layout for c in draft.chapters])
    brief = build_brief(variant, profile, script, _durations(script, audio), feedback, MAX_PREVIEWS, layouts)
    max_steps = max(24, len(variant.outline) * deps.settings.director_steps_per_chapter + 8)

    async def report(step: int, _action: object, _result: object) -> None:
        if on_step:
            await on_step(step, max_steps)

    loop = ToolLoop(
        deps.llm,
        label="agent02-director",
        system=build_system(profile),
        tools=build_tools(session),
        brief=brief,
        state=session.state_text,
        max_steps=max_steps,
        temperature=0.4,
        check_cancelled=ctx.check_cancelled,
        on_step=report,
    )
    try:
        outcome = await loop.run()
        log.info("đạo diễn: %s sau %d bước (%s)", "xong" if outcome.finished else "dừng", outcome.steps, outcome.reason)
    except (TaskCancelled, AgentTaskError):
        raise
    except Exception:  # noqa: BLE001 - the video must not depend on the director finishing
        log.exception("đạo diễn lỗi, dùng bản dựng tạm")

    spec = session.spec()
    policy = profile.visual.layout_policy
    errors = lint_spec(spec, variant.outline, profile_chapter_chars_cap(profile), policy)
    rhythm = set(lint_layout_policy([c.scene.layout for c in spec.chapters], policy))
    broken = [e for e in errors if e not in rhythm]
    if errors and not broken:
        # only the layout rhythm is off: the chapters are good, so keep the director's work
        log.warning("spec của đạo diễn lệch nhịp layout, giữ nguyên: %s", " ".join(errors))
    elif broken:
        # a chapter itself is broken (or the director never got going): use the code-built draft
        log.warning("spec của đạo diễn còn lỗi, dùng bản tạm: %s", " ".join(errors))
        spec = fallback_spec(variant, profile, script, audio)
        hard = lint_spec(spec, variant.outline, profile_chapter_chars_cap(profile))
        if hard:
            raise AgentTaskError("spec_invalid", f"Không dựng được spec: {' '.join(hard)}")
    return spec

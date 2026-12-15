"""Run the director: a draft built by code, improved by a tool-using model, with the draft as the safety net."""

from __future__ import annotations

import logging
import re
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
from .feedback import chapters_in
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
        session.editable = chapters_in(feedback, session.n)  # "sửa chương 3" locks the others
    layouts = suggested_layouts(variant, profile, [c.scene.layout for c in draft.chapters])
    brief = build_brief(variant, profile, script, _durations(script, audio), feedback, MAX_PREVIEWS, layouts, session.editable)
    max_steps = max(24, len(variant.outline) * deps.settings.director_steps_per_chapter + 10)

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

    return settle(session, variant, profile, script, audio)


def settle(
    session: Session, variant: PlanVariant, profile: FormatProfile, script: list[ChapterScript], audio: list[SceneAudio]
) -> VideoSpec:
    """The director's spec, made valid: a chapter whose staging breaks the format's motion rules is swapped for the
    code-staged one (the rest of the director's work stays); a spec that is still broken becomes the whole draft."""
    spec = session.spec()
    policy = profile.visual.layout_policy
    cap = profile_chapter_chars_cap(profile)
    bad_motion = sorted({int(m.group(1)) for e in session.motion_lint() if (m := re.match(r"Chương (\d+)", e))})
    if bad_motion:
        safe = fallback_spec(variant, profile, script, audio)
        log.warning("chương %s vi phạm luật chuyển động, dùng bản dựng tạm cho các chương đó", bad_motion)
        chapters = list(spec.chapters)
        for n in bad_motion:
            if session.may_edit(n) is not None:
                continue
            mine, theirs = chapters[n - 1], safe.chapters[n - 1]
            # keep the director's picture and words; only the staging around it comes from the code
            restaged = mine.model_copy(update={"motion": theirs.motion, "shots": theirs.shots})
            chapters[n - 1] = restaged if not session.motion_lint([n], restaged) else theirs
        spec = spec.model_copy(update={"chapters": chapters})
    errors = lint_spec(spec, variant.outline, cap, policy)
    rhythm = set(lint_layout_policy([c.scene.layout for c in spec.chapters], policy))
    broken = [e for e in errors if e not in rhythm]
    if errors and not broken:
        # only the layout rhythm is off: the chapters are good, so keep the director's work
        log.warning("spec của đạo diễn lệch nhịp layout, giữ nguyên: %s", " ".join(errors))
    elif broken:
        # a chapter itself is broken (or the director never got going): use the code-built draft
        log.warning("spec của đạo diễn còn lỗi, dùng bản tạm: %s", " ".join(errors))
        spec = fallback_spec(variant, profile, script, audio)
        hard = lint_spec(spec, variant.outline, cap)
        if hard:
            raise AgentTaskError("spec_invalid", f"Không dựng được spec: {' '.join(hard)}")
    return spec

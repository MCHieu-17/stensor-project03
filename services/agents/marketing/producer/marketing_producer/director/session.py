"""The director's working state: one scene per chapter, the sound plan, and what has been measured."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import logging
from dataclasses import dataclass, field
from typing import Any

from stensor_agent_kit import AgentTaskError, TaskContext
from stensor_contracts.marketing import SceneAudio
from stensor_contracts.marketing.format import FormatProfile, profile_chapter_chars_cap
from stensor_contracts.marketing.video import AudioPlan, ChapterSpec, PlanVariant, VideoSpec

from ..audio.library import Library
from ..deps import Deps
from ..spec.credit import credit_line
from ..spec.lint import lint_spec
from ..spec.motion import SentenceTime, lint_motion, longest_static, sentence_times, shot_times
from ..video.build import build_explainer_props
from ..voice.script import ChapterScript

log = logging.getLogger("producer.director")

MEASURE_PARALLEL = 3
NOTEBOOK_MAX = 8
SETTLE_FRAMES = 45  # entry animations are done by then, so the layout is what the viewer sees


@dataclass
class Overflow:
    text: str
    kind: str
    detail: str
    shot: int = 1

    def sentence(self, chapter: int) -> str:
        what = {"clipped-x": "rộng hơn khung", "clipped-y": "cao hơn khung", "off-canvas": "tràn ra ngoài màn hình"}.get(self.kind, self.kind)
        where = f"Chương {chapter}" + (f" shot {self.shot}" if self.shot > 1 else "")
        return f'{where}: chữ "{self.text}" {what} ({self.detail}); rút ngắn hoặc đổi layout.'


@dataclass
class Session:
    deps: Deps
    ctx: TaskContext
    variant: PlanVariant
    profile: FormatProfile
    script: list[ChapterScript]
    audio: list[SceneAudio]
    library: Library
    draft: VideoSpec
    project_id: str
    post_id: str
    max_previews: int = 4
    directed: set[int] = field(default_factory=set)
    audio_plan: AudioPlan = field(default_factory=AudioPlan)
    version: int = 0
    previews_used: int = 0
    last_check: tuple[int, list[str]] | None = None
    editable: set[int] | None = None  # chapters the director may change (None = all); the rest are locked by feedback
    notebook: dict[str, str] = field(default_factory=dict)  # what the model looked up: shown every step so it is not forgotten
    _measured: dict[int, tuple[str, list[Overflow] | None]] = field(default_factory=dict)
    _times: dict[int, tuple[list[SentenceTime], float]] = field(default_factory=dict)
    _chapters: list[ChapterSpec] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._chapters = list(self.draft.chapters)
        if self.draft.audio:
            self.audio_plan = self.draft.audio

    # ---- the spec ------------------------------------------------------------------------

    @property
    def n(self) -> int:
        return len(self._chapters)

    def chapter(self, i: int) -> ChapterSpec:
        return self._chapters[i - 1]

    def replace(self, i: int, chapter: ChapterSpec) -> None:
        self._chapters[i - 1] = chapter
        self.version += 1

    def set_audio_plan(self, plan: AudioPlan) -> None:
        self.audio_plan = plan
        self.version += 1

    def spec(self) -> VideoSpec:
        return VideoSpec(
            title=self.draft.title,
            chapters=list(self._chapters),
            audio=self.audio_plan if (self.audio_plan.bgm_mood or self.audio_plan.sfx_chapters is not None) else None,
        )

    def lint(self) -> list[str]:
        return lint_spec(
            self.spec(), self.variant.outline, profile_chapter_chars_cap(self.profile), self.profile.visual.layout_policy
        )

    # ---- when things happen --------------------------------------------------------------

    def may_edit(self, i: int) -> str | None:
        """None when chapter ``i`` may change; else why not (the feedback named other chapters)."""
        if self.editable is not None and i not in self.editable:
            return f"Chương {i} đã khoá: góp ý của người duyệt chỉ nhắc tới chương {', '.join(map(str, sorted(self.editable)))}. Không sửa chương này."
        return None

    def timeline_of(self, i: int) -> tuple[list[SentenceTime], float]:
        """Sentence times and the chapter's length in seconds, from the real voice clips."""
        if i not in self._times:
            clips = [a for a in self.audio if a.index == i - 1]
            times = sentence_times(self.script[i - 1], clips, self.profile.timing.words_per_second)
            end = times[-1].start + times[-1].duration if times else 0.0
            self._times[i] = (times, end + self.profile.timing.tail_sec)
        return self._times[i]

    def motion_lint(self, only: list[int] | None = None, chapter: ChapterSpec | None = None) -> list[str]:
        """Motion problems of the chapters (or of ``chapter`` standing in for the single chapter in ``only``)."""
        out: list[str] = []
        for i in only or range(1, self.n + 1):
            times, duration = self.timeline_of(i)
            out += lint_motion(chapter or self.chapter(i), i, self.profile.motion, times, duration)
        return out

    def motion_summary(self, i: int) -> str:
        times, duration = self.timeline_of(i)
        shots = shot_times(self.chapter(i), times, duration)
        gap, _ = longest_static(shots, duration)
        return f"{duration:.0f}s, {len(shots)} shot, đứng yên dài nhất {gap:g}s"

    # ---- compact state shown to the model every step -------------------------------------

    def state_text(self) -> str:
        lines = []
        for i, c in enumerate(self._chapters, 1):
            mark = "🔒" if self.may_edit(i) else ("✓" if i in self.directed else "nháp")
            flag = " ⚠tràn" if (m := self._measured.get(i)) and m[1] else ""
            lines.append(f"{i}. [{mark}{flag}] ({self.motion_summary(i)}) | hl: {c.highlights}")
            lines.append(f"   shot 1 {_stage_text(c.scene.wire(), c.motion)}")
            for k, shot in enumerate(c.shots, 2):
                where = f"câu {shot.from_sentence}" if shot.from_sentence is not None else f'"{shot.from_phrase}"'
                lines.append(f"   shot {k} từ {where} {_stage_text(shot.scene.wire(), shot)}")
        plan = self.audio_plan
        lines.append(
            f"Âm thanh: nhạc={plan.bgm_mood or 'theo luật format'}, "
            f"sfx vào chương={plan.sfx_chapters if plan.sfx_chapters is not None else 'theo luật format'}"
        )
        lines.append(f"Preview còn {self.max_previews - self.previews_used}/{self.max_previews}")
        if self.notebook:
            lines.append("SỔ TAY (tài liệu bạn đã tra, không cần tra lại):")
            lines += [f"- {text}" for text in list(self.notebook.values())[-NOTEBOOK_MAX:]]
        return "\n".join(lines)

    # ---- measuring text fit in the real renderer ----------------------------------------

    def _props(self) -> Any:
        return build_explainer_props(
            self.spec(), self.audio, self.profile, script=self.script, credit=credit_line(self.variant, self.profile)
        )

    def _fingerprint(self, i: int) -> str:
        c = self.chapter(i)
        return hashlib.sha1(json.dumps(c.wire(), ensure_ascii=False, sort_keys=True).encode()).hexdigest()

    def _frames(self, props: Any, i: int) -> list[int]:
        """One frame per shot of chapter ``i``, once its entry animation has settled."""
        chapter = props.chapters[i - 1]
        last = chapter.start_frame + chapter.duration_in_frames - 1
        starts = [max(s.start_frame, chapter.lead_frames) for s in chapter.shots] or [chapter.lead_frames]
        ends = [*starts[1:], chapter.duration_in_frames]
        return [min(last, chapter.start_frame + a + min(SETTLE_FRAMES, max(0, b - a - 2))) for a, b in zip(starts, ends, strict=True)]

    async def still(self, i: int, frame: int, *, scale: float = 1.0) -> tuple[list[Overflow] | None, bytes | None]:
        """Render one frame of the real video: the text that does not fit (None when the renderer cannot measure)
        and the picture itself."""
        out_file = f"projects/{self.project_id}/renders/{self.post_id}-probe-{i}-{frame}.jpg"
        try:
            out = await self.deps.renderer.run(
                "tools.render.still",
                {"props": self._props().wire(), "output_file": out_file, "frame": frame, "measure": True, "scale": scale},
                self.ctx,
            )
            found = None if "overflow" not in out else [Overflow(**{k: str(o.get(k, "")) for k in ("text", "kind", "detail")}) for o in out["overflow"]]
            image = None
            if scale < 1:
                with contextlib.suppress(OSError):
                    image = self.deps.storage.path(out_file).read_bytes()
            return found, image
        except AgentTaskError as exc:
            log.warning("không đo được chương %d: %s", i, getattr(exc, "message", exc))
            return None, None
        finally:
            with contextlib.suppress(OSError, ValueError):
                self.deps.storage.path(out_file).unlink(missing_ok=True)

    async def measure(self, i: int, *, force: bool = False) -> list[Overflow] | None:
        """Text that does not fit in any shot of chapter ``i`` (None when the renderer cannot measure)."""
        key = self._fingerprint(i)
        cached = self._measured.get(i)
        if cached and cached[0] == key and not force:
            return cached[1]
        props = self._props()
        found: list[Overflow] | None = []
        for shot, frame in enumerate(self._frames(props, i), 1):
            one, _ = await self.still(i, frame)
            if one is None:
                found = None
                break
            found += [Overflow(o.text, o.kind, o.detail, shot) for o in one]
        self._measured[i] = (key, found)
        return found

    async def measure_all(self) -> dict[int, list[Overflow] | None]:
        gate = asyncio.Semaphore(MEASURE_PARALLEL)

        async def one(i: int) -> tuple[int, list[Overflow] | None]:
            async with gate:
                return i, await self.measure(i)

        return dict(await asyncio.gather(*(one(i) for i in range(1, self.n + 1))))

    # ---- the full check ----------------------------------------------------------------

    async def check(self) -> list[str]:
        errors = self.lint() + self.motion_lint()
        for i in range(1, self.n + 1):
            if i not in self.directed:
                errors.append(f"Chương {i} vẫn là bản nháp: gọi set_scene để duyệt (đổi hoặc xác nhận lại cảnh).")
        for i, found in (await self.measure_all()).items():
            errors += [o.sentence(i) for o in (found or [])]
        self.last_check = (self.version, errors)
        return errors


def _stage_text(scene: dict[str, Any], motion: Any) -> str:
    """One line for a shot: its scene and how it moves (only what is set)."""
    moves = []
    if motion is not None:
        for name in ("enter", "camera", "transition"):
            if getattr(motion, name, None):
                moves.append(f"{name}={getattr(motion, name)}")
        moves += [f'cue "{c.phrase}"={c.effect}' for c in motion.cues]
    return json.dumps(scene, ensure_ascii=False, separators=(",", ":")) + (f" | {', '.join(moves)}" if moves else "")

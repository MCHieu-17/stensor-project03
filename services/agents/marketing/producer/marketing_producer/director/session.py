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

    def sentence(self, chapter: int) -> str:
        what = {"clipped-x": "rộng hơn khung", "clipped-y": "cao hơn khung", "off-canvas": "tràn ra ngoài màn hình"}.get(self.kind, self.kind)
        return f'Chương {chapter}: chữ "{self.text}" {what} ({self.detail}); rút ngắn hoặc đổi layout.'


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
    notebook: dict[str, str] = field(default_factory=dict)  # what the model looked up: shown every step so it is not forgotten
    _measured: dict[int, tuple[str, list[Overflow] | None]] = field(default_factory=dict)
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

    # ---- compact state shown to the model every step -------------------------------------

    def state_text(self) -> str:
        lines = []
        for i, c in enumerate(self._chapters, 1):
            scene = c.scene.wire()
            mark = "✓" if i in self.directed else "nháp"
            flag = ""
            measured = self._measured.get(i)
            if measured and measured[1]:
                flag = " ⚠tràn"
            lines.append(
                f"{i}. [{mark}{flag}] {json.dumps(scene, ensure_ascii=False, separators=(',', ':'))} | hl: {c.highlights}"
            )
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
        return hashlib.sha1(json.dumps([c.scene.wire(), c.caption], ensure_ascii=False, sort_keys=True).encode()).hexdigest()

    async def measure(self, i: int, *, force: bool = False) -> list[Overflow] | None:
        """Text that does not fit in chapter ``i`` (None when the renderer cannot measure)."""
        key = self._fingerprint(i)
        cached = self._measured.get(i)
        if cached and cached[0] == key and not force:
            return cached[1]
        props = self._props()
        chapter = props.chapters[i - 1]
        frame = chapter.start_frame + chapter.lead_frames + min(SETTLE_FRAMES, max(0, chapter.duration_in_frames - chapter.lead_frames - 2))
        out_file = f"projects/{self.project_id}/renders/{self.post_id}-probe-{i}.jpg"
        result: list[Overflow] | None
        try:
            out = await self.deps.renderer.run(
                "tools.render.still",
                {"props": props.wire(), "output_file": out_file, "frame": frame, "measure": True},
                self.ctx,
            )
            result = None if "overflow" not in out else [Overflow(**{k: str(o.get(k, "")) for k in ("text", "kind", "detail")}) for o in out["overflow"]]
        except AgentTaskError as exc:
            log.warning("không đo được chương %d: %s", i, exc.message)
            result = None
        finally:
            with contextlib.suppress(OSError, ValueError):
                self.deps.storage.path(out_file).unlink(missing_ok=True)
        self._measured[i] = (key, result)
        return result

    async def measure_all(self) -> dict[int, list[Overflow] | None]:
        gate = asyncio.Semaphore(MEASURE_PARALLEL)

        async def one(i: int) -> tuple[int, list[Overflow] | None]:
            async with gate:
                return i, await self.measure(i)

        return dict(await asyncio.gather(*(one(i) for i in range(1, self.n + 1))))

    # ---- the full check ----------------------------------------------------------------

    async def check(self) -> list[str]:
        errors = self.lint()
        for i in range(1, self.n + 1):
            if i not in self.directed:
                errors.append(f"Chương {i} vẫn là bản nháp: gọi set_scene để duyệt (đổi hoặc xác nhận lại cảnh).")
        for i, found in (await self.measure_all()).items():
            errors += [o.sentence(i) for o in (found or [])]
        self.last_check = (self.version, errors)
        return errors


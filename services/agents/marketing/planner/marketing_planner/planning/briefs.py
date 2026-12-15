"""The three editorial angles (A/B/C): one independent model call each.

An angle is a hook kind plus a story shape, both taken from the format's ``content`` rules (nothing is
typed here). A cheap first call (``angles.py``) proposes three DIFFERENT angles that fit the real
research; when it fails, ``fallback_briefs`` picks three by rule. Angles are not tied to a platform: the
video is shared by all of them.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from stensor_contracts.marketing.format import FormatProfile, HookKind, StoryShape
from stensor_contracts.marketing.research import ResearchBundle


@dataclass(frozen=True)
class PlannerBrief:
    key: Literal["A", "B", "C"]
    hook_style: str
    hook_kind: str = ""
    angle: str = ""  # one line, shown to the other two writers so the plans do not overlap
    shape_key: str = ""
    shape_text: str = ""  # "label: outline", what the writer must follow

    @property
    def label(self) -> str:
        """Shown to the user in messages."""
        return f"Phương án {self.key}"

    @property
    def tag(self) -> str:
        """ASCII, safe in LLM log file names."""
        return self.key

    @property
    def summary(self) -> str:
        base = self.angle or self.hook_style.splitlines()[0]
        return f"{self.key}: {base}" + (f" [dáng: {self.shape_key}]" if self.shape_key else "")


def has_reliable_number(research: ResearchBundle | None) -> bool:
    return bool(research and any(n.confidence == "high" for n in research.numbers))


def usable_hooks(profile: FormatProfile, research: ResearchBundle | None) -> list[HookKind]:
    """Hook kinds the research can support (a kind that needs a figure is dropped when there is none)."""
    figure = has_reliable_number(research)
    return [h for h in profile.content.hook_kinds if figure or not h.needs_figure]


def shape_text(shape: StoryShape) -> str:
    return f"{shape.label}: {shape.outline}"


def make_brief(
    key: str, hook: HookKind, shape: StoryShape | None, angle: str = "", opening: str = ""
) -> PlannerBrief:
    style = hook.instruction
    if angle:
        style += f"\nHướng đi của video: {angle}"
    if opening:
        style += f"\nCâu mở nên: {opening}"
    return PlannerBrief(
        key,  # type: ignore[arg-type]
        style,
        hook.key,
        angle,
        shape.key if shape else "",
        shape_text(shape) if shape else "",
    )


def fallback_briefs(
    profile: FormatProfile, research: ResearchBundle | None = None
) -> tuple[PlannerBrief, PlannerBrief, PlannerBrief]:
    """Three angles by rule: the first usable hook kinds and the first story shapes, in the order the format lists them."""
    hooks = usable_hooks(profile, research) or list(profile.content.hook_kinds)
    shapes = list(profile.content.story_shapes)
    made = [make_brief(k, hooks[i % len(hooks)], shapes[i % len(shapes)]) for i, k in enumerate("ABC")]
    return made[0], made[1], made[2]

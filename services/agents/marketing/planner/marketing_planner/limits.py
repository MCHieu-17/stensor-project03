"""Content limits used by lint, normalize and prompts, derived from a FormatProfile."""

from __future__ import annotations

from dataclasses import dataclass

from stensor_contracts.marketing.format import FormatProfile


@dataclass(frozen=True)
class PlanLimits:
    chapters: int
    words_per_second: float
    narration_words_min: int
    narration_words_max: int
    narration_words_total_min: int
    narration_words_total_max: int
    last_chapter_words_min: int
    caption_chars_max: int
    post_caption_words_max: int
    post_caption_chars_max: int
    angle_chars_max: int
    title_chars_max: int
    hook_chars_max: int
    why_it_works_chars_max: int
    visual_idea_chars_max: int
    chapter_label_max: int
    source_chars_max: int
    duration_sec_min: int
    duration_sec_max: int
    words_tolerance_pct: int = 15
    sentence_words_max: int = 24

    @property
    def sentence_words_soft_max(self) -> int:
        """Subtitles flip per sentence (two lines): a sentence may run a little past the target."""
        return self.sentence_words_max + max(2, round(self.sentence_words_max * self.words_tolerance_pct / 100))

    @property
    def narration_words_soft_max(self) -> int:
        """Per-chapter tolerance. Models cannot count words exactly: 46-50 words are fine as long as
        the characters fit the caption box and the TOTAL stays inside the duration budget."""
        return self.narration_words_max + max(
            3, round(self.narration_words_max * self.words_tolerance_pct / 100)
        )

    @classmethod
    def from_profile(cls, profile: FormatProfile) -> PlanLimits:
        return cls(
            words_per_second=profile.timing.words_per_second,
            **profile.limits.model_dump(),
        )

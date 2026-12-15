"""The three editorial angles (A/B/C): one independent model call each.

Angles differ only in how the video opens. They are not tied to a platform: the video is shared,
and each plan carries a caption per platform instead.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class PlannerBrief:
    key: Literal["A", "B", "C"]
    hook_style: str

    @property
    def label(self) -> str:
        """Shown to the user in messages."""
        return f"Phương án {self.key}"

    @property
    def tag(self) -> str:
        """ASCII, safe in LLM log file names."""
        return self.key


PLANNER_BRIEFS = (
    PlannerBrief(
        "A",
        'Mở bằng CÂU HỎI hoặc tình huống quen thuộc kiểu "bạn có bao giờ...". '
        "Giữ giọng gần gũi, đời thường.",
    ),
    PlannerBrief(
        "B",
        "Mở bằng MỘT CON SỐ hoặc một sự thật gây bất ngờ. "
        "Nêu con số ngay câu đầu, giải thích ở các chương sau.",
    ),
    PlannerBrief(
        "C",
        'Mở bằng SO SÁNH trước–sau hoặc cấu trúc "không phải X mà là Y". '
        "Tạo khoảng trống thông tin để người xem ở lại.",
    ),
)

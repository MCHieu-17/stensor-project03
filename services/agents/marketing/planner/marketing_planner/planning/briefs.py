"""The three editorial angles (A/B/C): one independent model call each."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class PlannerBrief:
    key: Literal["A", "B", "C"]
    platform: Literal["tiktok", "reels", "shorts"]
    platform_label: str
    hook_style: str


PLANNER_BRIEFS = (
    PlannerBrief(
        "A", "tiktok", "TikTok",
        'Mở bằng CÂU HỎI hoặc tình huống quen thuộc kiểu "bạn có bao giờ...". '
        "Giữ giọng gần gũi, đời thường.",
    ),
    PlannerBrief(
        "B", "reels", "Instagram Reels",
        "Mở bằng MỘT CON SỐ hoặc một sự thật gây bất ngờ. "
        "Nêu con số ngay câu đầu, giải thích ở các chương sau.",
    ),
    PlannerBrief(
        "C", "shorts", "YouTube Shorts",
        'Mở bằng SO SÁNH trước–sau hoặc cấu trúc "không phải X mà là Y". '
        "Tạo khoảng trống thông tin để người xem ở lại.",
    ),
)  # fmt: skip

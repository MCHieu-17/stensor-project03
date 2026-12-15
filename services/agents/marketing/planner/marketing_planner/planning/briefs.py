"""The three editorial angles (A/B/C): one independent model call each.

Angles differ in how the video opens. A cheap first call (``angles.py``) proposes three DIFFERENT
angles that fit the real research; when it fails, the fixed fallback below is used. Angles are not tied
to a platform: the video is shared by all of them.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from stensor_contracts.marketing.research import ResearchBundle

HOOK_KINDS = {
    "question": 'Mở bằng CÂU HỎI hoặc tình huống quen thuộc kiểu "bạn có bao giờ...". Giọng gần gũi, đời thường.',
    "number": "Mở bằng MỘT CON SỐ gây bất ngờ lấy từ dữ liệu tham khảo; nêu con số ngay câu đầu, giải thích ở các chương sau.",
    "contrast": 'Mở bằng SO SÁNH trước–sau hoặc cấu trúc "không phải X mà là Y"; tạo khoảng trống thông tin để người xem ở lại.',
    "story": "Mở bằng MỘT TÌNH HUỐNG hoặc câu chuyện ngắn có nhân vật/sự kiện cụ thể, rồi mới nói ra bài học.",
    "myth": "Mở bằng MỘT HIỂU LẦM phổ biến rồi lật lại nó bằng điều thực sự đúng.",
    "stakes": "Mở bằng ĐIỀU CÓ THỂ XẢY RA hoặc cái giá của việc không hiểu chủ đề này, kể từ góc người xem.",
}  # fmt: skip


@dataclass(frozen=True)
class PlannerBrief:
    key: Literal["A", "B", "C"]
    hook_style: str
    hook_kind: str = ""
    angle: str = ""  # one line, shown to the other two writers so the plans do not overlap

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
        return f"{self.key}: {self.angle or self.hook_style.splitlines()[0]}"


def has_reliable_number(research: ResearchBundle | None) -> bool:
    return bool(research and any(n.confidence == "high" for n in research.numbers))


def fallback_briefs(research: ResearchBundle | None = None) -> tuple[PlannerBrief, PlannerBrief, PlannerBrief]:
    """Fixed angles. B only demands a number when the research actually holds a reliable one."""
    number = has_reliable_number(research)
    b_kind = "number" if number else "myth"
    return (
        PlannerBrief("A", HOOK_KINDS["question"], "question"),
        PlannerBrief("B", HOOK_KINDS[b_kind], b_kind),
        PlannerBrief("C", HOOK_KINDS["contrast"], "contrast"),
    )


PLANNER_BRIEFS = fallback_briefs()

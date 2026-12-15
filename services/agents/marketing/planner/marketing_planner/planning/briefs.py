"""The single editorial brief: one model call writes the one plan the human reviews."""

from __future__ import annotations

from dataclasses import dataclass

# Label used in messages and LLM log names (ASCII so it is safe in file names).
PLAN_LABEL = "Kế hoạch"
PLAN_TAG = "plan"


@dataclass(frozen=True)
class PlannerBrief:
    key: str
    hook_style: str


PLANNER_BRIEFS = (
    PlannerBrief(
        "A",
        "Chọn kiểu mở đầu mạnh nhất cho ý tưởng này: một CÂU HỎI hoặc tình huống quen thuộc, "
        "MỘT CON SỐ gây bất ngờ (nêu ngay câu đầu, giải thích ở các chương sau), hoặc SO SÁNH "
        'trước–sau / cấu trúc "không phải X mà là Y". Giữ giọng gần gũi, tạo khoảng trống thông tin '
        "để người xem ở lại.",
    ),
)

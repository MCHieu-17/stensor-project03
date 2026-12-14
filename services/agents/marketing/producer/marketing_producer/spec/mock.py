"""Deterministic spec for MOCK_AGENTS=1."""

from __future__ import annotations

from stensor_contracts.marketing.video import ChapterSpec, PlanVariant, VideoSpec

SCENES: list[dict] = [
    {"layout": "hookAnalogy", "badge": "CÂU HỎI", "payoff": "thì ra!", "illustration": "ball-fall",
     "sideNote": "ĐƠN GIẢN HƠN BẠN NGHĨ", "supportingText": "Một ví dụ quen thuộc giúp bạn thấy ngay vấn đề."},
    {"layout": "definitionCard", "icon": "cube", "term": "BẢN CHẤT",
     "subtitle": "Máy tính học quy luật từ dữ liệu để đưa ra dự đoán", "chips": ["dự đoán", "quy luật"]},
    {"layout": "timeline", "items": [
        {"year": "2018", "label": "những mô hình đầu tiên"},
        {"year": "2024", "label": "bùng nổ mô hình sinh"},
        {"year": "2026", "label": "đi vào sản phẩm hằng ngày"}]},
    {"layout": "flowDiagram", "badge": "CƠ CHẾ", "leftLabel": "DỮ LIỆU", "rightLabel": "DỰ ĐOÁN",
     "leftIllustration": "database", "rightIllustration": "spark", "arrowLabel": "học"},
    {"layout": "countGrid", "value": "62", "label": "giờ dữ liệu để robot học gắp vật",
     "total": 100, "filled": 62},
    {"layout": "comparisonSplit", "leftTitle": "LÀM ĐƯỢC", "rightTitle": "CHƯA LÀM ĐƯỢC",
     "leftItems": ["dự đoán tình huống quen", "tạo phương án nhanh"],
     "rightItems": ["đảm bảo đúng tuyệt đối", "thay con người quyết định"], "leftTone": "good"},
    {"layout": "capabilityMeter", "value": "80", "unit": "phần trăm",
     "label": "độ chính xác trong thử nghiệm", "percent": 80, "note": "con số thay đổi theo bài toán"},
    {"layout": "ctaCard", "title": "Bình luận cho mình biết", "action": "Theo dõi stensor",
     "subtitle": "để xem thêm video giải thích công nghệ", "illustration": "comment"},
]  # fmt: skip


def _highlights(copy: str) -> list[str]:
    words = copy.split()
    total = len(words)

    def chunk(start: int, size: int) -> str:
        return " ".join(words[start : start + size]).rstrip(",.;:!?").strip()

    picked: list[str] = []
    for cand in (chunk(0, 3), chunk(max(0, total // 2), 4), chunk(max(0, total - 4), 3)):
        if 2 <= len(cand) <= 44 and cand not in picked:
            picked.append(cand)
    return (picked or [copy[: min(30, len(copy))]])[:3]


def mock_spec(variant: PlanVariant) -> VideoSpec:
    return VideoSpec(
        title=variant.title,
        chapters=[
            ChapterSpec.model_validate(
                {
                    "label": c.label,
                    "narration": c.narration,
                    "caption": c.narration,
                    "highlights": _highlights(c.narration),
                    "source": c.source,
                    "scene": SCENES[i % len(SCENES)],
                }
            )
            for i, c in enumerate(variant.outline)
        ],
    )

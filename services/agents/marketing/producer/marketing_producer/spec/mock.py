"""Deterministic spec for MOCK_AGENTS=1."""

from __future__ import annotations

from stensor_contracts.marketing.video import ChapterSpec, PlanVariant, VideoSpec

from ..voice.script import split_sentences

SCENES: list[dict] = [
    {"layout": "hookAnalogy", "badge": "CÂU HỎI", "payoff": "thì ra!", "illustration": "ball-fall",
     "sideNote": "ĐƠN GIẢN HƠN BẠN NGHĨ", "supportingText": "Một ví dụ quen thuộc giúp bạn thấy ngay vấn đề."},
    {"layout": "definitionCard", "icon": "cube", "term": "BẢN CHẤT",
     "subtitle": "Máy tính học quy luật từ dữ liệu để đưa ra dự đoán", "chips": ["dự đoán", "quy luật"]},
    {"layout": "timeline", "items": [
        {"year": "Xưa", "label": "những mô hình đầu tiên"},
        {"year": "Gần đây", "label": "bùng nổ mô hình sinh"},
        {"year": "Nay", "label": "đi vào sản phẩm hằng ngày"}]},
    {"layout": "flowDiagram", "badge": "CƠ CHẾ", "leftLabel": "DỮ LIỆU", "rightLabel": "DỰ ĐOÁN",
     "leftIllustration": "database", "rightIllustration": "spark", "arrowLabel": "học"},
    {"layout": "bulletIcons", "title": "Ba điểm cần nhớ", "items": [
        {"icon": "chip", "title": "Học từ dữ liệu", "text": "càng nhiều ví dụ càng tốt"},
        {"icon": "graph", "title": "Suy luận", "text": "không chỉ tra cứu"}]},
    {"layout": "comparisonSplit", "leftTitle": "LÀM ĐƯỢC", "rightTitle": "CHƯA LÀM ĐƯỢC",
     "leftItems": ["dự đoán tình huống quen", "tạo phương án nhanh"],
     "rightItems": ["đảm bảo đúng tuyệt đối", "thay con người quyết định"], "leftTone": "good"},
    {"layout": "heroCard", "badge": "LƯU Ý", "title": "KẾT QUẢ CÒN TUỲ BÀI TOÁN",
     "subtitle": "Mỗi ứng dụng cần được kiểm chứng riêng", "illustration": "graph"},
    {"layout": "ctaCard", "title": "Bình luận cho mình biết", "action": "Theo dõi stensor",
     "subtitle": "để xem thêm video giải thích công nghệ", "illustration": "comment"},
]  # fmt: skip


def _highlights(copy: str) -> list[str]:
    best = max(split_sentences(copy) or [copy], key=len)  # the phrases come from ONE sentence
    words = best.split()
    copy = best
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

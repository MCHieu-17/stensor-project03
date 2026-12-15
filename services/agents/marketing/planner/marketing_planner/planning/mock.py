"""Deterministic plans for MOCK_AGENTS=1 (no LLM, no network)."""

from __future__ import annotations

from stensor_contracts.marketing.video import PlanVariant


def _chapter_texts(topic: str) -> list[str]:
    return [
        f"Bạn có bao giờ tự hỏi {topic} hoạt động thế nào chưa? Nghe phức tạp, nhưng bản chất chỉ là chuỗi quyết định đơn giản mà ai cũng hiểu.",
        "Hiểu đơn giản, đây là cách máy tính biến dữ liệu thô thành dự đoán. Nó không cần biết mọi thứ, chỉ cần đủ tốt cho câu hỏi bạn đang đặt ra.",
        "Câu chuyện bắt đầu từ rất lâu, khi các nhà nghiên cứu nhận ra rằng học từ ví dụ hiệu quả hơn viết luật thủ công cho từng trường hợp.",
        f"Ngày nay, {topic} xuất hiện trong những sản phẩm quen thuộc: gợi ý nội dung, trợ lý giọng nói, những công cụ tạo hình chỉ từ một câu mô tả.",
        "Điều đáng chú ý là quy mô. Chỉ cần thêm dữ liệu và sức tính toán, chất lượng có thể tăng lên rõ rệt mà không phải viết lại cả hệ thống.",
        "Các ông lớn đều đang chạy đua ở đây, từ những phòng thí nghiệm nhỏ đến các công ty tỷ đô, vì ai làm chủ nền tảng sẽ có lợi thế lớn.",
        "Nhưng vẫn có giới hạn. Kết quả chỉ đáng tin khi dữ liệu đủ tốt và con người kiểm tra lại những quyết định quan trọng trước khi dùng thật.",
        f"Tóm lại, hiểu cơ chế sẽ giúp bạn dùng {topic} thông minh hơn. Bạn muốn mình phân tích phần nào tiếp theo? Bình luận và theo dõi stensor nhé.",
    ]


LABELS = ["GIỚI THIỆU", "ĐỊNH NGHĨA", "GỐC RỄ", "SẢN PHẨM", "BẰNG CHỨNG", "NGƯỜI CHƠI LỚN", "GIỚI HẠN", "KẾT"]
VISUALS = [
    "Một ví dụ đời thường: quả bóng rơi khỏi bàn, người quan sát đoán trước.",
    "Card định nghĩa ngắn với biểu tượng khối 3D.",
    "Dòng thời gian ba mốc: 2018, 2024, 2026.",
    "Sơ đồ hai bước: dữ liệu vào, dự đoán ra.",
    "Lưới ô vuông thể hiện 62 giờ dữ liệu.",
    "So sánh hai cột: làm được và chưa làm được.",
    "Thanh đo tỉ lệ thành công 80 phần trăm.",
    "Card kêu gọi bình luận và theo dõi kênh.",
]  # fmt: skip


# Platform-specific endings so the three captions of one plan are visibly different.
_CAPTION_TAIL = {
    "tiktok": "Xem hết rồi bình luận cho mình biết nhé.",
    "reels": "Lưu lại để xem sau nhé.",
    "shorts": "Theo dõi kênh để xem thêm video giải thích.",
}
_PLATFORM_TAGS = {"tiktok": "tiktok", "reels": "reels", "shorts": "shorts"}


def _captions(base: str, tags: list[str], feedback: str) -> list[dict]:
    base = f"{base} (đã cập nhật theo feedback)" if feedback else base
    return [
        {
            "platform": platform,
            "caption": f"{base} {_CAPTION_TAIL[platform]}",
            "hashtags": [*tags, _PLATFORM_TAGS[platform]],
        }
        for platform in ("tiktok", "reels", "shorts")
    ]


def mock_plans(idea: str, feedback: str = "") -> list[PlanVariant]:
    # Keep the inserted topic short so mock narration stays inside the per-chapter budget.
    topic = " ".join(idea.split()[:3])
    texts = _chapter_texts(topic)
    angles = [
        dict(
            angle="Đi từ câu hỏi quen thuộc để kéo người xem vào cơ chế bên trong.",
            title=f"{idea}: hiểu trong hai phút",
            hook=f"Bạn có bao giờ tự hỏi {idea} thực sự hoạt động thế nào?",
            caption=f"{idea} nghe phức tạp, nhưng cơ chế bên trong lại dễ hiểu hơn bạn tưởng. Xem để biết nó hoạt động ra sao và giới hạn ở đâu.",
            why="Hook bằng câu hỏi trực tiếp, giữ chân người xem bằng lời hứa giải thích rõ ràng.",
            tags=["ai", "congnghe", "giaithich", "stensor"],
            dur=112,
        ),
        dict(
            angle="Mở bằng một con số gây bất ngờ rồi mới giải thích.",
            title=f"{idea} qua những con số",
            hook=f"Chỉ với vài con số, {idea} trở nên dễ hiểu hơn rất nhiều.",
            caption=f"Ba con số đủ để hiểu {idea} đang thay đổi cách máy tính xử lý thế giới.",
            why="Con số tạo cảm giác cụ thể và đáng tin, giữ nhịp xem nhanh.",
            tags=["ai", "congnghe", "sosanh", "stensor"],
            dur=118,
        ),
        dict(
            angle="So sánh hiểu lầm phổ biến với cách nó thực sự vận hành.",
            title=f"{idea}: không phải như bạn nghĩ",
            hook=f"{idea} không phải phép thuật, và cũng không chỉ là tra cứu.",
            caption=f"Nhiều người nghĩ {idea} chỉ là tra cứu thông tin. Thực tế nó học quy luật để dự đoán điều tiếp theo.",
            why="Đánh vào hiểu lầm phổ biến, tạo khoảng trống thông tin khiến người xem muốn xem tiếp.",
            tags=["ai", "giaithich", "congnghe", "stensor"],
            dur=124,
        ),
    ]  # fmt: skip
    plans = []
    for index, a in enumerate(angles):
        outline = []
        for i, narration in enumerate(texts):
            if index == 2 and i == 0:
                narration = (
                    f"Nhiều người nghĩ {topic} chỉ là tra cứu thông tin. Nhưng thực tế nó học quy luật "
                    "từ dữ liệu để dự đoán điều gì xảy ra tiếp theo."
                )
            item = {"label": LABELS[i], "narration": narration, "visualIdea": VISUALS[i]}
            if i == 4:
                item["source"] = "ví dụ minh hoạ, số liệu giả định"
            outline.append(item)
        plans.append(
            PlanVariant.model_validate(
                {
                    "angle": a["angle"],
                    "title": a["title"],
                    "hook": a["hook"],
                    "captions": _captions(a["caption"], a["tags"], feedback),
                    "whyItWorks": a["why"],
                    "estDurationSec": a["dur"],
                    "outline": outline,
                }
            )
        )
    return plans

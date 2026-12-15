"""Layout catalogue: single source for the spec-writer prompt (and the format guide)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class LayoutDoc:
    layout: str
    when: str
    fields: str
    example: dict[str, Any] = field(default_factory=dict)


LAYOUT_CATALOG: tuple[LayoutDoc, ...] = (
    LayoutDoc("hookAnalogy", "Mở bài bằng một ví dụ đời thường để tạo tò mò (chương 1).",
        "badge?≤24, payoff≤24 (từ chốt to, màu coral), illustration, sideNote?≤46, supportingText?≤60",
        {"layout": "hookAnalogy", "badge": "CẢNH THẬT", "payoff": "rơi!", "illustration": "ball-fall",
         "sideNote": "THẾ GIỚI THU NHỎ", "supportingText": "Trong đầu bạn có sẵn một mô hình thế giới."}),
    LayoutDoc("definitionCard", "Định nghĩa một khái niệm bằng một câu duy nhất.",
        "icon, term≤30, subtitle≤76, chips? (tối đa 3, mỗi chip≤18)",
        {"layout": "definitionCard", "icon": "globe", "term": "WORLD MODEL",
         "subtitle": "AI học cách thế giới vận hành", "chips": ["dự đoán", "mô phỏng"]}),
    LayoutDoc("flowDiagram", "Giải thích một cơ chế hai bước: trước → sau, vào → ra.",
        "badge?≤24, leftLabel≤26, rightLabel≤26, leftIllustration, rightIllustration, arrowLabel?≤18",
        {"layout": "flowDiagram", "badge": "CƠ CHẾ", "leftLabel": "TÌNH HUỐNG HIỆN TẠI",
         "rightLabel": "ĐOÁN: TIẾP THEO", "leftIllustration": "world-grid",
         "rightIllustration": "spark", "arrowLabel": "dự đoán"}),
    LayoutDoc("promptWorld", "Minh hoạ câu lệnh văn bản biến thành thế giới/hình ảnh (sản phẩm AI).",
        "badge?≤24, prompt≤64 (hiện như đang gõ), illustration, note?≤48",
        {"layout": "promptWorld", "badge": "GENIE 4 · 11/2026", "prompt": "một ngôi làng trên núi tuyết",
         "illustration": "mountain", "note": "720p, giữ nhất quán vài phút"}),
    LayoutDoc("statHero", "Một con số gây ấn tượng, đọc được trong 1 giây.",
        "value≤10, unit≤20, label≤64, note?≤64",
        {"layout": "statHero", "value": "867", "unit": "tham số",
         "label": "bộ điều khiển chỉ có 867 tham số",
         "note": "ít hơn số ô trong một bức ảnh ba mươi nhân ba mươi"}),
    LayoutDoc("countGrid", "Trực quan hoá số lượng lớn bằng lưới ô vuông.",
        "value≤10, label≤52, total 20–200, filled 1–total",
        {"layout": "countGrid", "value": "867", "label": "tham số của bộ điều khiển",
         "total": 100, "filled": 82}),
    LayoutDoc("capabilityMeter", "Thể hiện tỉ lệ / mức độ thành công / tiến độ bằng thanh đo.",
        "value≤10, unit≤18, label≤52, percent 0–100, note?≤64",
        {"layout": "capabilityMeter", "value": "62", "unit": "giờ dữ liệu",
         "label": "robot học gắp vật lạ", "percent": 72, "note": "thành công 65–80%"}),
    LayoutDoc("timeline", "Kể tiến hoá theo mốc thời gian (2–4 mốc).",
        "items: 2–4 × { year≤10, label≤44 }",
        {"layout": "timeline", "items": [
            {"year": "2018", "label": "bộ điều khiển 867 tham số"},
            {"year": "2024", "label": "Genie ra mắt"},
            {"year": "2026", "label": "Genie 4 thêm âm thanh"}]}),
    LayoutDoc("comparisonSplit", "Đối chiếu có / không, đúng / sai, được / mất.",
        "leftTitle≤26, rightTitle≤26, leftItems 1–2 (≤34), rightItems 1–2 (≤34), leftTone good|bad",
        {"layout": "comparisonSplit", "leftTitle": "CÓ TRONG MÔ TẢ", "rightTitle": "KHÔNG CÓ SẴN",
         "leftItems": ["mở cửa", "ánh sáng"], "rightItems": ["giảm giá", "nhân vật mới"],
         "leftTone": "good"}),
    LayoutDoc("quizCards", "Đặt câu hỏi tương tác, thường ở chương cuối.",
        "question≤54, options 2–3 × { label≤18, illustration, highlight: boolean }",
        {"layout": "quizCards", "question": "THEO BẠN, CÁI NÀO ĐỔI ĐẦU TIÊN?", "options": [
            {"label": "Robot", "illustration": "robot-arm", "highlight": False},
            {"label": "Xe tự lái", "illustration": "car", "highlight": False},
            {"label": "Game", "illustration": "gamepad", "highlight": True}]}),
    LayoutDoc("ctaCard", "Kêu gọi bình luận / theo dõi ở chương cuối.",
        "title≤30, action≤30, subtitle≤48, illustration",
        {"layout": "ctaCard", "title": "Bình luận cho mình biết", "action": "Theo dõi stensor",
         "subtitle": "để biết thêm chủ đề thú vị về AI", "illustration": "comment"}),
    LayoutDoc("bulletIcons", "Liệt kê 2–3 ý quan trọng có biểu tượng.",
        "title?≤44, items 2–3 × { icon, title≤28, text?≤44 }",
        {"layout": "bulletIcons", "title": "Ba điểm cần nhớ", "items": [
            {"icon": "chip", "title": "Học từ dữ liệu", "text": "càng nhiều ví dụ càng tốt"},
            {"icon": "graph", "title": "Suy luận", "text": "không chỉ tra cứu"}]}),
    LayoutDoc("heroCard", "Một ý lớn cần nhấn mạnh, hoặc mở đầu thay hookAnalogy.",
        "badge?≤24, title≤44, subtitle≤78, illustration, footnote?≤50",
        {"layout": "heroCard", "badge": "2026", "title": "MỘT THẾ GIỚI TRONG MÁY",
         "subtitle": "AI tự dựng thế giới để thử nghiệm trước khi làm thật",
         "illustration": "cube", "footnote": "nguồn: deepmind"}),
    LayoutDoc("quoteCard", "Trích NGUYÊN VĂN một câu nói có nguồn (người hoặc tổ chức).",
        "quote≤120, author≤40, role?≤40",
        {"layout": "quoteCard", "quote": "Chúng tôi muốn AI hiểu được thế giới vật lý.",
         "author": "Demis Hassabis", "role": "CEO Google DeepMind"}),
    LayoutDoc("entityGrid", "Điểm danh 2–6 tên: công ty, sản phẩm, nhân vật trong chương.",
        "title?≤44, items 2–6 × { name≤16, note?≤24, icon? }",
        {"layout": "entityGrid", "title": "Ai đang làm", "items": [
            {"name": "DeepMind", "note": "Genie", "icon": "globe"},
            {"name": "OpenAI", "note": "Sora", "icon": "play"},
            {"name": "NVIDIA", "note": "Cosmos", "icon": "chip"}]}),
    LayoutDoc("codeSnippet", "Cho xem đoạn lệnh / mã ngắn (2–6 dòng) khi chương nói về cách dùng.",
        "title?≤36, lines 2–6 × ≤44, caption?≤60",
        {"layout": "codeSnippet", "title": "terminal", "lines": ["pip install stensor", "stensor run video.json"],
         "caption": "hai lệnh là đủ"}),
    LayoutDoc("beforeAfter", "Trước → sau của một thay đổi (cách cũ so với cách mới).",
        "beforeLabel≤22, afterLabel≤22, beforeText≤56, afterText≤56, arrowLabel?≤18",
        {"layout": "beforeAfter", "beforeLabel": "TRƯỚC", "afterLabel": "SAU",
         "beforeText": "viết từng cảnh bằng tay", "afterText": "mô tả một câu, máy dựng cả cảnh",
         "arrowLabel": "nhờ AI"}),
)  # fmt: skip

ILLUSTRATION_DOC: dict[str, str] = {
    "person": "người đứng, thân trên", "person-thinking": "người kèm bong bóng suy nghĩ",
    "robot-arm": "tay robot công nghiệp", "car": "ô tô tự lái", "gamepad": "tay cầm chơi game",
    "phone": "điện thoại", "globe": "quả địa cầu", "chip": "chip AI", "lock": "ổ khóa / bảo mật",
    "chat": "bong bóng hội thoại", "comment": "bình luận", "cloud": "đám mây / đám mây suy nghĩ",
    "clock": "đồng hồ", "mountain": "núi tuyết", "sun": "mặt trời", "tree": "cây",
    "ball-fall": "quả bóng rơi khỏi bàn", "database": "cơ sở dữ liệu", "document": "tài liệu",
    "play": "nút phát video", "spark": "tia sáng / ý tưởng", "world-grid": "lưới thế giới",
    "cube": "khối 3D", "graph": "biểu đồ tăng trưởng",
}  # fmt: skip

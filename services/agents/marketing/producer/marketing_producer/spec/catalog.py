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
    LayoutDoc("kineticText", "Chữ lớn 1–4 cụm hiện lần lượt theo giọng đọc: ý chốt, câu nhấn, con số cần nhớ. Ít chữ, nhiều chuyển động.",
        "lines 1–4 × ≤26 (từng cụm hiện một nhịp), accent? (chỉ số của cụm tô màu nhấn, 0–3), enter? (cách cụm hiện), note?≤60",
        {"layout": "kineticText", "lines": ["SẼ KHÁC", "chỉ sau 2 năm"], "accent": 0, "enter": "pop", "note": "theo dự báo"}),
    LayoutDoc("barChart", "So sánh 2–6 số đo bằng cột tự vẽ. Giá trị PHẢI lấy từ dữ kiện đã tìm; không đoán số.",
        "title?≤40, unit?≤14, bars 2–6 × { label≤18, value≥0, display?≤12 }, note?≤60",
        {"layout": "barChart", "title": "Thời gian huấn luyện", "unit": "giờ",
         "bars": [{"label": "Cũ", "value": 120}, {"label": "Mới", "value": 62}]}),
    LayoutDoc("checklist", "2–5 ý cần nhớ, mỗi ý hiện rồi tự tick. done=false là ô chưa đạt.",
        "title?≤36, items 2–5 × { text≤40, done? (mặc định true) }",
        {"layout": "checklist", "title": "Cần chuẩn bị",
         "items": [{"text": "Dữ liệu sạch"}, {"text": "Một mục tiêu rõ"}, {"text": "Không cần GPU", "done": False}]}),
    LayoutDoc("chatBubbles", "Đoạn hỏi–đáp giữa người dùng và AI; câu trả lời của AI hiện như đang gõ.",
        "messages 2–5 × { who: user|ai, text≤72 }",
        {"layout": "chatBubbles", "messages": [
            {"who": "user", "text": "Vẽ cho tôi một ngôi làng trên núi tuyết"},
            {"who": "ai", "text": "Xong rồi, đây là cảnh làng lúc hoàng hôn."}]}),
    LayoutDoc("processFlow", "Quy trình 3–5 bước nối nhau; một chấm chạy dọc đường, bước sáng lên khi chấm tới.",
        "title?≤36, steps 3–5 × { label≤18, icon? }",
        {"layout": "processFlow", "title": "Từ câu lệnh tới video", "steps": [
            {"label": "Viết lệnh", "icon": "document"}, {"label": "Mô hình đọc", "icon": "chip"},
            {"label": "Dựng cảnh", "icon": "world-grid"}, {"label": "Xuất video", "icon": "play"}]}),
    LayoutDoc("canvas", "TỰ DO: bạn xếp tối đa 8 phần tử lên lưới 12×12 (cột x, hàng y, rộng w, cao h, gốc ở góc trên trái), "
        "mỗi phần tử có hiệu ứng vào, thời điểm xuất hiện theo cụm từ đang đọc, nhấn mạnh và chuyển động lặp. "
        "Dùng khi không layout có sẵn nào hợp. Phần tử KHÔNG được chồng nhau (trừ mũi tên/đường), không vượt lưới.",
        "elements 1–8 × { kind: text|number|icon|shape|arrow|line, x 0–11, y 0–11, w 1–12, h 1–12, "
        "text?≤40 (chữ, hoặc chữ số của number), unit?≤14 (sau number), icon? (kind icon), shape? rect|circle|pill (kind shape), "
        "direction? right|left|up|down (arrow/line), tone? navy|coral|sky|paper|yellow|teal|red, enter?, atPhrase? (cụm trong caption: "
        "xuất hiện khi cụm này được đọc), emphasis?, loop? }",
        {"layout": "canvas", "elements": [
            {"kind": "number", "x": 1, "y": 1, "w": 6, "h": 3, "text": "867", "unit": "tham số", "tone": "coral",
             "enter": "countUp", "atPhrase": "867 tham số", "emphasis": "underline"},
            {"kind": "icon", "x": 8, "y": 1, "w": 3, "h": 3, "icon": "chip", "enter": "pop", "loop": "float"},
            {"kind": "arrow", "x": 2, "y": 5, "w": 8, "h": 1, "direction": "right", "enter": "draw"}]}),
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


# How a chapter is staged: shots, cues, camera. Both the text and the example are checked by tests against the contracts.
STAGING_DOC = """CÁCH DỰNG MỘT CHƯƠNG NHIỀU SHOT
- scene của chương = shot 1 (bắt đầu ngay khi chương bắt đầu). Các shot sau nằm trong "shots", thứ tự theo lời đọc.
- Mỗi shot sau bắt đầu ở "fromSentence" (số câu, đếm từ 0; shot sau shot đầu bắt đầu từ câu 1)
  HOẶC "fromPhrase" (một cụm đúng từng chữ trong caption, khi câu quá dài và muốn đổi hình giữa câu). Đúng MỘT trong hai.
- "motion" của chương = cách shot 1 chuyển động; mỗi shot sau mang enter, camera, transition, cues ngay trong nó.
- Cue chỉ nhận cụm CHÉP ĐÚNG từ caption; hệ thống tự tính thời điểm giọng đọc tới cụm đó.
- Gọi timeline(chương) để xem câu nào bắt đầu ở giây nào, shot nào dài bao nhiêu và đoạn nào còn đứng yên, rồi mới đặt shot.
- Hình sau phải KHÁC hình trước (khác layout hoặc khác nội dung); mỗi hình chỉ một ý."""

STAGING_EXAMPLE: dict[str, Any] = {
    "motion": {"enter": "slideUp", "camera": "push", "cues": [{"phrase": "867 tham số", "effect": "punch"}]},
    "shots": [
        {"fromSentence": 1, "transition": "slide", "camera": "panLeft",
         "scene": {"layout": "kineticText", "lines": ["không cần", "huấn luyện"], "accent": 0},
         "cues": [{"phrase": "không cần", "effect": "shake"}]},
        {"fromPhrase": "xe vượt qua", "transition": "fade",
         "scene": {"layout": "statHero", "value": "867", "unit": "tham số", "label": "đủ để lái xe"}},
    ],
}  # fmt: skip

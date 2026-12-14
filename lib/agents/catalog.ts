/**
 * Single catalogue used by the Agent 02 prompt AND documented in the format guide.
 * The Resolver in `remotion/blocks` implements every layout listed here.
 */
export interface LayoutDoc {
  layout: string;
  when: string;
  fields: string;
  example: Record<string, unknown>;
}

export const LAYOUT_CATALOG: LayoutDoc[] = [
  {
    layout: "hookAnalogy",
    when: "Mở bài bằng một ví dụ đời thường để tạo tò mò (chương 1).",
    fields:
      "badge?≤24, payoff≤24 (từ chốt to, màu coral), illustration, sideNote?≤46, supportingText?≤60",
    example: {
      layout: "hookAnalogy",
      badge: "CẢNH THẬT",
      payoff: "rơi!",
      illustration: "ball-fall",
      sideNote: "THẾ GIỚI THU NHỎ",
      supportingText: "Trong đầu bạn có sẵn một mô hình thế giới.",
    },
  },
  {
    layout: "definitionCard",
    when: "Định nghĩa một khái niệm bằng một câu duy nhất.",
    fields: "icon, term≤30, subtitle≤76, chips? (tối đa 3, mỗi chip≤18)",
    example: {
      layout: "definitionCard",
      icon: "globe",
      term: "WORLD MODEL",
      subtitle: "AI học cách thế giới vận hành",
      chips: ["dự đoán", "mô phỏng"],
    },
  },
  {
    layout: "flowDiagram",
    when: "Giải thích một cơ chế hai bước: trước → sau, vào → ra.",
    fields:
      "badge?≤24, leftLabel≤26, rightLabel≤26, leftIllustration, rightIllustration, arrowLabel?≤18",
    example: {
      layout: "flowDiagram",
      badge: "CƠ CHẾ",
      leftLabel: "TÌNH HUỐNG HIỆN TẠI",
      rightLabel: "ĐOÁN: TIẾP THEO",
      leftIllustration: "world-grid",
      rightIllustration: "spark",
      arrowLabel: "dự đoán",
    },
  },
  {
    layout: "promptWorld",
    when: "Minh hoạ câu lệnh văn bản biến thành thế giới/hình ảnh (sản phẩm AI).",
    fields: "badge?≤24, prompt≤64 (hiện như đang gõ), illustration, note?≤48",
    example: {
      layout: "promptWorld",
      badge: "GENIE 4 · 11/2026",
      prompt: "một ngôi làng trên núi tuyết",
      illustration: "mountain",
      note: "720p, giữ nhất quán vài phút",
    },
  },
  {
    layout: "statHero",
    when: "Một con số gây ấn tượng, đọc được trong 1 giây.",
    fields: "value≤10, unit≤20, label≤64, note?≤64",
    example: {
      layout: "statHero",
      value: "867",
      unit: "tham số",
      label: "bộ điều khiển chỉ có 867 tham số",
      note: "ít hơn số ô trong một bức ảnh ba mươi nhân ba mươi",
    },
  },
  {
    layout: "countGrid",
    when: "Trực quan hoá số lượng lớn bằng lưới ô vuông.",
    fields: "value≤10, label≤52, total 20–200, filled 1–total",
    example: {
      layout: "countGrid",
      value: "867",
      label: "tham số của bộ điều khiển",
      total: 100,
      filled: 82,
    },
  },
  {
    layout: "capabilityMeter",
    when: "Thể hiện tỉ lệ / mức độ thành công / tiến độ bằng thanh đo.",
    fields: "value≤10, unit≤18, label≤52, percent 0–100, note?≤64",
    example: {
      layout: "capabilityMeter",
      value: "62",
      unit: "giờ dữ liệu",
      label: "robot học gắp vật lạ",
      percent: 72,
      note: "thành công 65–80%",
    },
  },
  {
    layout: "timeline",
    when: "Kể tiến hoá theo mốc thời gian (2–4 mốc).",
    fields: "items: 2–4 × { year≤10, label≤44 }",
    example: {
      layout: "timeline",
      items: [
        { year: "2018", label: "bộ điều khiển 867 tham số" },
        { year: "2024", label: "Genie ra mắt" },
        { year: "2026", label: "Genie 4 thêm âm thanh" },
      ],
    },
  },
  {
    layout: "comparisonSplit",
    when: "Đối chiếu có / không, đúng / sai, được / mất.",
    fields:
      "leftTitle≤26, rightTitle≤26, leftItems 1–2 (≤34), rightItems 1–2 (≤34), leftTone good|bad",
    example: {
      layout: "comparisonSplit",
      leftTitle: "CÓ TRONG MÔ TẢ",
      rightTitle: "KHÔNG CÓ SẴN",
      leftItems: ["mở cửa", "ánh sáng"],
      rightItems: ["giảm giá", "nhân vật mới"],
      leftTone: "good",
    },
  },
  {
    layout: "quizCards",
    when: "Đặt câu hỏi tương tác, thường ở chương cuối.",
    fields: "question≤54, options 2–3 × { label≤18, illustration, highlight: boolean }",
    example: {
      layout: "quizCards",
      question: "THEO BẠN, CÁI NÀO ĐỔI ĐẦU TIÊN?",
      options: [
        { label: "Robot", illustration: "robot-arm", highlight: false },
        { label: "Xe tự lái", illustration: "car", highlight: false },
        { label: "Game", illustration: "gamepad", highlight: true },
      ],
    },
  },
  {
    layout: "ctaCard",
    when: "Kêu gọi bình luận / theo dõi ở chương cuối.",
    fields: "title≤30, action≤30, subtitle≤48, illustration",
    example: {
      layout: "ctaCard",
      title: "Bình luận cho mình biết",
      action: "Theo dõi stensor",
      subtitle: "để biết thêm chủ đề thú vị về AI",
      illustration: "comment",
    },
  },
  {
    layout: "bulletIcons",
    when: "Liệt kê 2–3 ý quan trọng có biểu tượng.",
    fields: "title?≤44, items 2–3 × { icon, title≤28, text?≤44 }",
    example: {
      layout: "bulletIcons",
      title: "Ba điểm cần nhớ",
      items: [
        { icon: "chip", title: "Học từ dữ liệu", text: "càng nhiều ví dụ càng tốt" },
        { icon: "graph", title: "Suy luận", text: "không chỉ tra cứu" },
      ],
    },
  },
  {
    layout: "heroCard",
    when: "Một ý lớn cần nhấn mạnh, hoặc mở đầu thay hookAnalogy.",
    fields: "badge?≤24, title≤44, subtitle≤78, illustration, footnote?≤50",
    example: {
      layout: "heroCard",
      badge: "2026",
      title: "MỘT THẾ GIỚI TRONG MÁY",
      subtitle: "AI tự dựng thế giới để thử nghiệm trước khi làm thật",
      illustration: "cube",
      footnote: "nguồn: deepmind",
    },
  },
];

export const ILLUSTRATION_DOC: Record<string, string> = {
  person: "người đứng, thân trên",
  "person-thinking": "người kèm bong bóng suy nghĩ",
  "robot-arm": "tay robot công nghiệp",
  car: "ô tô tự lái",
  gamepad: "tay cầm chơi game",
  phone: "điện thoại",
  globe: "quả địa cầu",
  chip: "chip AI",
  lock: "ổ khóa / bảo mật",
  chat: "bong bóng hội thoại",
  comment: "bình luận",
  cloud: "đám mây / đám mây suy nghĩ",
  clock: "đồng hồ",
  mountain: "núi tuyết",
  sun: "mặt trời",
  tree: "cây",
  "ball-fall": "quả bóng rơi khỏi bàn",
  database: "cơ sở dữ liệu",
  document: "tài liệu",
  play: "nút phát video",
  spark: "tia sáng / ý tưởng",
  "world-grid": "lưới thế giới",
  cube: "khối 3D",
  graph: "biểu đồ tăng trưởng",
};
